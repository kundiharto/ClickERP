import csv
import io
from xml.sax.saxutils import escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

EPS = 0.005


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    batch_payment_id = fields.Many2one('account.batch.payment', 'Pembayaran Batch', copy=False, index='btree_not_null', ondelete='set null')

    def action_clickerp_create_batch(self):
        """Dari daftar Pembayaran: Tindakan ‣ Buat pembayaran batch."""
        pays = self.filtered(lambda p: p.state in ('paid', 'reconciled') and not p.is_matched and not p.batch_payment_id)
        if not pays:
            raise UserError('Pilih pembayaran yang sudah diposting, belum dicocokkan dengan transaksi bank, dan belum masuk batch.')
        if len(set(pays.mapped('journal_id'))) > 1 or len(set(pays.mapped('payment_type'))) > 1 or len(set(pays.mapped('payment_method_line_id'))) > 1:
            raise UserError('Semua pembayaran dalam satu batch harus memakai bank, jenis, dan metode pembayaran yang sama.')
        batch = self.env['account.batch.payment'].create({
            'batch_type': pays[0].payment_type, 'journal_id': pays[0].journal_id.id,
            'payment_method_line_id': pays[0].payment_method_line_id.id, 'payment_ids': [(6, 0, pays.ids)]})
        return {'type': 'ir.actions.act_window', 'res_model': 'account.batch.payment', 'res_id': batch.id, 'view_mode': 'form'}


class AccountBatchPayment(models.Model):
    _name = 'account.batch.payment'
    _description = 'Pembayaran Batch'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Referensi', copy=False, readonly=True, default='/', help='Dibiarkan kosong = nomor otomatis.')
    batch_type = fields.Selection([('inbound', 'Masuk'), ('outbound', 'Keluar')], 'Jenis Batch', required=True, default='inbound', tracking=True)
    journal_id = fields.Many2one('account.journal', 'Bank', required=True, domain="[('type', '=', 'bank')]", tracking=True)
    payment_method_line_id = fields.Many2one('account.payment.method.line', 'Metode Pembayaran', required=True,
                                             domain="[('journal_id', '=', journal_id), ('payment_type', '=', batch_type)]")
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today, tracking=True)
    payment_ids = fields.One2many('account.payment', 'batch_payment_id', 'Pembayaran')
    state = fields.Selection([('draft', 'Draf'), ('sent', 'Dikirim'), ('reconciled', 'Direkonsiliasi')], 'Status', default='draft',
                             compute='_compute_state', store=True, readonly=False, tracking=True)
    company_id = fields.Many2one(related='journal_id.company_id', store=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    amount = fields.Monetary('Jumlah', compute='_compute_amount', store=True)
    payment_count = fields.Integer(compute='_compute_amount', store=True)
    export_format = fields.Selection([('pain', 'ISO 20022 (pain.001.001.09)'), ('csv', 'CSV generik')], 'Format File Bank', default='pain')
    expense_bearer = fields.Selection([('SLEV', 'Mengikuti ketentuan layanan'), ('DEBT', 'Pengirim'), ('CRED', 'Penerima'), ('SHAR', 'Dibagi')],
                                      'Penanggung Biaya', default='SLEV', help='Hanya untuk file ISO 20022.')
    export_file = fields.Binary('File Bank', attachment=True, readonly=True, copy=False)
    export_filename = fields.Char(readonly=True, copy=False)

    @api.depends('payment_ids.amount', 'payment_ids.payment_type')
    def _compute_amount(self):
        for b in self:
            b.payment_count = len(b.payment_ids)
            b.amount = sum(p.amount if b.batch_type == 'inbound' else -p.amount for p in b.payment_ids)

    @api.depends('payment_ids.is_matched', 'payment_ids.state')
    def _compute_state(self):
        for b in self:
            if b.state in ('sent', 'reconciled') and b.payment_ids:
                b.state = 'reconciled' if all(p.is_matched for p in b.payment_ids) else 'sent'
            else:
                b.state = b.state or 'draft'

    @api.onchange('batch_type', 'journal_id')
    def _onchange_method(self):
        lines = self.journal_id._get_available_payment_method_lines(self.batch_type) if self.journal_id else self.env['account.payment.method.line']
        if self.payment_method_line_id not in lines:
            self.payment_method_line_id = lines[:1]

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if not v.get('name') or v['name'] == '/':
                v['name'] = self.env['ir.sequence'].next_by_code('account.batch.payment') or '/'
        return super().create(vals_list)

    # ------------------------------------------------------------------ validasi
    def _check_payments(self):
        for b in self:
            if not b.payment_ids:
                raise UserError('Tambahkan minimal satu pembayaran ke batch.')
            if len(set(b.payment_ids.mapped('payment_method_line_id'))) > 1 or b.payment_ids.payment_method_line_id != b.payment_method_line_id:
                raise UserError('Semua pembayaran dalam satu batch harus bermetode pembayaran yang sama dengan batch.')
            bad = b.payment_ids.filtered(lambda p: p.journal_id != b.journal_id or p.payment_type != b.batch_type)
            if bad:
                raise UserError('Pembayaran berikut tidak sesuai bank/jenis batch: ' + ', '.join(bad.mapped('name')))
            notpaid = b.payment_ids.filtered(lambda p: p.state not in ('paid', 'reconciled'))
            if notpaid:
                raise UserError('Pembayaran harus diposting (Dibayar) dulu: ' + ', '.join(notpaid.mapped(lambda p: p.name or f'#{p.id}')))

    def validate_batch(self):
        for b in self:
            if b.state != 'draft':
                raise UserError('Batch yang sudah divalidasi tidak dapat divalidasi lagi atau ditambah.')
            b._check_payments()
            if b.batch_type == 'outbound' and b.export_format:
                b.action_generate_file()
            b.state = 'sent'
            b.message_post(body=f'Batch divalidasi: {b.payment_count} pembayaran, total {formatLang(self.env, b.amount, currency_obj=b.currency_id)}.')
        return True

    def write(self, vals):
        if 'payment_ids' in vals:
            for b in self.filtered(lambda x: x.state != 'draft'):
                raise UserError(f'Batch {b.name} sudah divalidasi; pembayaran tidak dapat ditambah atau dihapus.')
        return super().write(vals)

    def action_reset_draft(self):
        for b in self:
            if b.state == 'reconciled':
                raise UserError('Batch yang sudah direkonsiliasi tidak dapat dikembalikan ke draf.')
            b.state = 'draft'

    # ------------------------------------------------------------------ file bank
    def action_generate_file(self):
        """Buat / Buat Ulang File Ekspor."""
        for b in self:
            if b.batch_type != 'outbound':
                raise UserError('File bank hanya untuk batch pembayaran keluar.')
            b._check_payments()
            content, ext = (b._pain001(), 'xml') if b.export_format == 'pain' else (b._csv(), 'csv')
            fname = f'{b.name.replace("/", "-")}.{ext}'
            b.write({'export_file': BinaryBytes(content.encode('utf-8'), fname), 'export_filename': fname})
        return True

    def _csv(self):
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(['Tanggal', 'Referensi', 'Mitra', 'Nomor Rekening', 'Bank', 'Jumlah', 'Mata Uang', 'Memo'])
        for p in self.payment_ids.sorted('date'):
            w.writerow([p.date, p.name, p.partner_id.name or '', p.partner_bank_id.account_number or '', p.partner_bank_id.bank_name or '',
                        f'{p.amount:.2f}', p.currency_id.name, p.memo or ''])
        return out.getvalue()

    def _pain001(self):
        self.ensure_one()
        jb = self.journal_id.bank_account_id
        if not jb:
            raise UserError(f'Jurnal {self.journal_id.name}: isi Nomor Rekening Bank untuk membuat file ISO 20022.')
        missing = self.payment_ids.filtered(lambda p: not p.partner_bank_id)
        if missing:
            raise UserError('Pembayaran tanpa Rekening Bank Penerima: ' + ', '.join(missing.mapped(lambda p: p.name or f'#{p.id}')))
        total = sum(p.amount for p in self.payment_ids)
        cur = self.currency_id.name

        def acct(num):
            return f'<Id><Othr><Id>{escape(num)}</Id></Othr></Id>'
        txs = ''.join(f"""
      <CdtTrfTxInf>
        <PmtId><EndToEndId>{escape((p.name or str(p.id)).replace('/', '-'))}</EndToEndId></PmtId>
        <Amt><InstdAmt Ccy="{p.currency_id.name}">{p.amount:.2f}</InstdAmt></Amt>
        <Cdtr><Nm>{escape(p.partner_id.name or '-')}</Nm></Cdtr>
        <CdtrAcct>{acct(p.partner_bank_id.account_number)}</CdtrAcct>
        <RmtInf><Ustrd>{escape((p.memo or p.name or '')[:140])}</Ustrd></RmtInf>
      </CdtTrfTxInf>""" for p in self.payment_ids)
        bic = f'<FinInstnId><BICFI>{escape(jb.bank_bic)}</BICFI></FinInstnId>' if jb.bank_bic else '<FinInstnId><Nm>' + escape(jb.bank_name or '-') + '</Nm></FinInstnId>'
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{escape(self.name.replace('/', '-'))}</MsgId>
      <CreDtTm>{fields.Datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}</CreDtTm>
      <NbOfTxs>{len(self.payment_ids)}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <InitgPty><Nm>{escape(self.company_id.name)}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{escape(self.name.replace('/', '-'))}</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>{len(self.payment_ids)}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <ReqdExctnDt><Dt>{self.date}</Dt></ReqdExctnDt>
      <Dbtr><Nm>{escape(self.company_id.name)}</Nm></Dbtr>
      <DbtrAcct>{acct(jb.account_number)}<Ccy>{cur}</Ccy></DbtrAcct>
      <DbtrAgt>{bic}</DbtrAgt>
      <ChrgBr>{self.expense_bearer or 'SLEV'}</ChrgBr>{txs}
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
"""

    def action_print(self):
        return self.env.ref('clickerp_payment_batch.action_report_batch').report_action(self)


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    def clickerp_batches(self):
        """Batch terkirim yang jumlah bersihnya sama dengan transaksi bank ini."""
        self.ensure_one()
        if self.is_reconciled:
            return []
        batches = self.env['account.batch.payment'].search([('journal_id', '=', self.journal_id.id), ('state', '=', 'sent')])
        batches = batches.filtered(lambda b: abs(b.amount - self.amount) < EPS)
        ref = compact(self.payment_ref)
        items = []
        for b in batches:
            named = len(compact(b.name)) > 3 and compact(b.name) in ref
            days = abs((b.date - self.date).days)
            confidence = 'high' if named else 'medium' if len(batches) == 1 and days <= 7 else 'low'
            why = self.env._('Nomor batch tertulis di mutasi') if named else self.env._('Jumlah sama, selisih %s hari', days)
            items.append((not named, days, b.id, {'id': b.id, 'name': b.name, 'count': b.payment_count, 'date': str(b.date), 'amount': b.amount,
                                                  'why': why, 'confidence': confidence}))
        return [i[-1] for i in sorted(items, key=lambda i: i[:3])]

    def clickerp_reconcile_batch(self, batch_id):
        self.ensure_one()
        batch = self.env['account.batch.payment'].browse(int(batch_id)).exists()
        if not batch or batch.state != 'sent':
            raise UserError('Batch tidak ditemukan atau belum divalidasi.')
        if abs(batch.amount - self.amount) >= EPS:
            raise UserError('Jumlah batch tidak sama dengan jumlah transaksi bank.')
        matches = []
        for p in batch.payment_ids:
            lines = p.move_id.line_ids.filtered(lambda l: l.account_id == p.outstanding_account_id and not l.reconciled)
            matches += [{'aml_id': l.id} for l in lines]
        if not matches:
            raise UserError('Pembayaran pada batch tidak memiliki item yang dapat direkonsiliasi.')
        return self.clickerp_reconcile(matches=matches)
