import csv
import hashlib
import io
import json
from xml.sax.saxutils import escape

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import BinaryBytes
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_smartfill.lib.identifiers import compact

EPS = 0.005
# Hanya berubah lewat tombolnya. Kalau tidak, batch yang filenya sudah di bank bisa dibuka dan dikirim lagi tanpa jejak.
LOCKED = {'state', 'export_file', 'export_filename', 'export_key', 'export_version'}


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    batch_payment_id = fields.Many2one('account.batch.payment', 'Pembayaran Batch', copy=False, index='btree_not_null', ondelete='set null')

    def _can_join_batch(self):
        return self.state in ('paid', 'reconciled') and not self.is_matched

    def action_clickerp_create_batch(self):
        """Dari daftar Pembayaran: Tindakan ‣ Buat pembayaran batch."""
        pays = self.filtered(lambda p: not p.batch_payment_id and p._can_join_batch())
        if not pays:
            raise UserError('Pilih pembayaran yang sudah diposting, belum dicocokkan dengan transaksi bank, dan belum masuk batch.')
        if len(set(pays.mapped('journal_id'))) > 1 or len(set(pays.mapped('payment_type'))) > 1 or len(set(pays.mapped('payment_method_line_id'))) > 1:
            raise UserError('Semua pembayaran dalam satu batch harus memakai bank, jenis, dan metode pembayaran yang sama.')
        pays._check_one_currency()
        batch = self.env['account.batch.payment'].create({
            'batch_type': pays[0].payment_type, 'journal_id': pays[0].journal_id.id,
            'payment_method_line_id': pays[0].payment_method_line_id.id, 'payment_ids': [(6, 0, pays.ids)]})
        return {'type': 'ir.actions.act_window', 'res_model': 'account.batch.payment', 'res_id': batch.id, 'view_mode': 'form'}

    def _check_one_currency(self):
        groups = sorted(self.grouped('currency_id').values(), key=len)
        if len(groups) > 1:
            others = ', '.join(f'{p.name or p.id} ({p.currency_id.name})' for group in groups[:-1] for p in group)
            raise ValidationError(self.env._('Satu batch hanya untuk satu mata uang. Buat batch terpisah untuk: %s.', others))

    @api.constrains('batch_payment_id', 'currency_id')
    def _check_batch_currency(self):
        for batch in self.batch_payment_id:
            batch.payment_ids._check_one_currency()

    def write(self, vals):
        if 'batch_payment_id' in vals and not self.env.su:
            moved = self.filtered(lambda p: p.batch_payment_id.state in ('sent', 'reconciled') and p.batch_payment_id.id != vals['batch_payment_id'])
            if moved:
                raise UserError(self.env._('Pembayaran ini sudah dikirim ke bank lewat batch lain: %s.',
                                           ', '.join(f'{p.name} ({p.batch_payment_id.name})' for p in moved)))
        return super().write(vals)

    def _check_not_at_bank(self):
        """Pembayaran yang sudah ada di file bank tidak boleh dibatalkan lalu dibuat lagi begitu saja. Bila bank hanya menolak satu
        pembayaran, Administrator Akuntansi tetap bisa membatalkannya sendiri."""
        sent = self.filtered(lambda p: p.payment_type == 'outbound' and p.batch_payment_id.state == 'sent')
        if sent and not self.env.su and not self.env.user.has_group('account.group_account_manager'):
            raise UserError(self.env._('Pembayaran ini sudah ada di file bank: %s. Minta Administrator Akuntansi memastikan bank belum memprosesnya, '
                                       'lalu membatalkannya.', ', '.join(f'{p.name} ({p.batch_payment_id.name})' for p in sent)))

    def action_draft(self):
        self._check_not_at_bank()
        return super().action_draft()

    def action_cancel(self):
        self._check_not_at_bank()
        return super().action_cancel()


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
    currency_id = fields.Many2one('res.currency', 'Mata Uang', compute='_compute_currency_id', store=True)
    amount = fields.Monetary('Jumlah', compute='_compute_amount', store=True)
    payment_count = fields.Integer(compute='_compute_amount', store=True)
    export_format = fields.Selection([('pain', 'ISO 20022 (pain.001.001.09)'), ('csv', 'CSV generik')], 'Format File Bank', default='pain')
    expense_bearer = fields.Selection([('SLEV', 'Mengikuti ketentuan layanan'), ('DEBT', 'Pengirim'), ('CRED', 'Penerima'), ('SHAR', 'Dibagi')],
                                      'Penanggung Biaya', default='SLEV', help='Hanya untuk file ISO 20022.')
    export_file = fields.Binary('File Bank', attachment=True, readonly=True, copy=False)
    export_filename = fields.Char(readonly=True, copy=False)
    export_version = fields.Integer('Versi File', readonly=True, copy=False, help='Bertambah setiap kali batch dikembalikan ke draf lalu dikirim lagi.')
    export_key = fields.Char(readonly=True, copy=False)    # sidik isi file yang terakhir dibuat

    @api.depends('payment_ids.currency_id', 'journal_id.currency_id', 'company_id.currency_id')
    def _compute_currency_id(self):
        for b in self:
            currencies = b.payment_ids.currency_id
            b.currency_id = currencies if len(currencies) == 1 else b.journal_id.currency_id or b.company_id.currency_id

    @api.constrains('payment_ids')
    def _check_currency(self):
        for b in self:
            b.payment_ids._check_one_currency()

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
            if not self.env.su:
                for name in LOCKED & set(v):
                    del v[name]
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
            b.payment_ids._check_one_currency()

    def _fill_bank_accounts(self):
        """Rekening yang baru diisi di kontak langsung terpakai. Bila lebih dari satu, orang yang memilih."""
        for p in self.payment_ids.filtered(lambda p: not p.partner_bank_id):
            banks = p.commercial_partner_id.bank_ids.filtered(lambda b: b.company_id in (b.company_id.browse(), p.company_id))
            if len(banks) == 1:
                p.partner_bank_id = banks

    def _check_bank_accounts(self):
        for b in self:
            missing = b.payment_ids.filtered(lambda p: not p.partner_bank_id.account_number)
            if missing:
                raise guide_error(self.env, self.env._('Rekening bank penerima ini belum ada: %s. Isi rekeningnya di kontak penerima, lalu klik Validasi lagi. '
                                           'Bila rekeningnya lebih dari satu, pilih di pembayarannya.',
                                           ', '.join(f'{p.partner_id.display_name or "-"} ({p.name or f"#{p.id}"})' for p in missing)),
                                  'base.action_partner_form', self.env._('Buka Kontaknya'), res_id=missing[0].commercial_partner_id.id, record=b)

    def _check_not_paid_out(self):
        for b in self.filtered(lambda x: x.batch_type == 'outbound'):
            # Bukan `is_matched`: jurnal tanpa akun perantara selalu bertanda cocok walau belum ada mutasinya
            out = b.payment_ids.filtered('reconciled_statement_line_ids')
            if out:
                raise UserError(self.env._('Uangnya sudah keluar menurut mutasi bank, jadi tidak boleh dikirim lagi: %s.', ', '.join(out.mapped('name'))))

    def validate_batch(self):
        for b in self:
            if b.state != 'draft':
                raise UserError('Batch yang sudah divalidasi tidak dapat divalidasi lagi atau ditambah.')
            b._check_payments()
            b._check_not_paid_out()
            if b.batch_type == 'outbound' and b.export_format:
                b._fill_bank_accounts()
            b.sudo().state = 'sent'
            if b.batch_type == 'outbound' and b.export_format:
                b.action_generate_file()
            b.message_post(body=f'Batch divalidasi: {b.payment_count} pembayaran, total {formatLang(self.env, b.amount, currency_obj=b.currency_id)}.')
        return True

    def write(self, vals):
        if 'payment_ids' in vals:
            for b in self.filtered(lambda x: x.state != 'draft'):
                raise UserError(f'Batch {b.name} sudah divalidasi; pembayaran tidak dapat ditambah atau dihapus.')
        if not self.env.su and LOCKED & set(vals):
            raise UserError(self.env._('Status dan file bank hanya berubah lewat tombolnya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never_sent(self):
        for b in self:
            if b.state != 'draft':
                raise UserError(self.env._('Batch %s sudah dikirim, jadi tidak bisa dihapus.', b.name))
            if b.export_version:
                raise UserError(self.env._('Batch %s pernah dikirim ke bank, jadi riwayatnya disimpan. Bila tidak jadi dipakai, keluarkan '
                                           'pembayarannya dari daftar.', b.name))

    # ------------------------------------------------------------------ kembali ke draf
    def _check_reset(self):
        for b in self:
            if b.state != 'sent':
                raise UserError(self.env._('Batch %s tidak bisa dikembalikan ke draf: belum dikirim atau sudah direkonsiliasi.', b.name))
            b._check_not_paid_out()
        if any(b.batch_type == 'outbound' for b in self) and not (self.env.su or self.env.user.has_group('account.group_account_manager')):
            raise UserError(self.env._('File banknya sudah dibuat, jadi hanya Administrator Akuntansi yang bisa mengembalikannya ke draf.'))

    def action_reset_draft(self):
        """Batch keluar menanyakan alasannya dulu, karena file yang lama mungkin sudah diunggah ke bank."""
        self._check_reset()
        outbound = self.filtered(lambda b: b.batch_type == 'outbound')
        (self - outbound)._back_to_draft()
        if not outbound:
            return True
        outbound.ensure_one()
        wizard = self.env['account.batch.payment.reset'].create({'batch_id': outbound.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kembali ke Draf'), 'res_model': wizard._name, 'res_id': wizard.id,
                'view_mode': 'form', 'target': 'new'}

    def _back_to_draft(self, reason=False):
        for b in self:
            if reason:
                b.message_post(body=self.env._('Dikembalikan ke draf. Alasan: %(reason)s. File %(file)s dinyatakan belum diproses bank.',
                                               reason=reason, file=b.export_filename or b.name))
            b.sudo().write({'state': 'draft', 'export_file': False, 'export_filename': False, 'export_key': False,
                            'export_version': max(b.export_version, 1) if b.batch_type == 'outbound' else 0})

    # ------------------------------------------------------------------ file bank
    def action_generate_file(self):
        """Buat / Buat Ulang File Ekspor. Isi yang sama memakai nama dan nomor pesan yang sama, supaya bank bisa menolak kiriman kedua."""
        for b in self:
            if b.batch_type != 'outbound':
                raise UserError('File bank hanya untuk batch pembayaran keluar.')
            if b.state == 'draft':
                raise UserError(self.env._('Klik Validasi untuk membuat file banknya.'))
            b._check_payments()
            b._check_bank_accounts()
            key, again = b._content_key(), bool(b.export_filename)
            if again and b.export_key and b.export_key != key:
                raise UserError(self.env._('Pembayaran, rekening, atau jumlahnya berubah sejak file %s dibuat. Klik “Kembali ke Draf” dulu, supaya '
                                           'jelas file lamanya tidak dipakai.', b.export_filename))
            b.sudo().write({'export_version': max(b.export_version, 1) if again else b.export_version + 1, 'export_key': key})
            content, ext = (b._pain001(), 'xml') if b.export_format == 'pain' else (b._csv(), 'csv')
            fname = f'{b._file_reference().replace("-V", "-v")}.{ext}'
            b.sudo().write({'export_file': BinaryBytes(content.encode('utf-8'), fname), 'export_filename': fname})
            b.message_post(body=self.env._('File bank %(file)s dibuat ulang, isinya sama.', file=fname) if again else
                           self.env._('File bank %(file)s dibuat. Sidik isi: %(key)s.', file=fname, key=key[:12]))
        return True

    def _file_reference(self):
        return self.name.replace('/', '-') + (f'-V{self.export_version}' if self.export_version > 1 else '')

    def _content_key(self):
        self.ensure_one()
        rows = [[p.id, p.partner_bank_id.account_number or '', p.currency_id.name, f'{p.amount:.2f}'] for p in self.payment_ids.sorted('id')]
        return hashlib.sha256(json.dumps([self.journal_id.bank_account_id.account_number or '', str(self.date), rows]).encode()).hexdigest()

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
        total = sum(p.amount for p in self.payment_ids)
        cur = (self.journal_id.currency_id or self.company_id.currency_id).name    # mata uang rekening pengirim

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
      <MsgId>{escape(self._file_reference())}</MsgId>
      <CreDtTm>{fields.Datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}</CreDtTm>
      <NbOfTxs>{len(self.payment_ids)}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <InitgPty><Nm>{escape(self.company_id.name)}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{escape(self._file_reference())}</PmtInfId>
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

    def _batch_same_amount(self, batch):
        """100 rupiah bukan 100 dolar. Batch valuta asing dari rekening rupiah belum bisa dicocokkan, sama seperti mutasinya."""
        return batch.currency_id == self.currency_id and abs(batch.amount - self.amount) < EPS

    def clickerp_batches(self):
        """Batch terkirim yang jumlah bersihnya sama dengan transaksi bank ini."""
        self.ensure_one()
        if self.is_reconciled:
            return []
        batches = self.env['account.batch.payment'].search([('journal_id', '=', self.journal_id.id), ('state', '=', 'sent')])
        batches = batches.filtered(self._batch_same_amount)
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
        if not self._batch_same_amount(batch):
            raise UserError('Jumlah batch tidak sama dengan jumlah transaksi bank.')
        matches = []
        for p in batch.payment_ids:
            lines = p.move_id.line_ids.filtered(lambda l: l.account_id == p.outstanding_account_id and not l.reconciled)
            matches += [{'aml_id': l.id} for l in lines]
        if not matches:
            raise UserError('Pembayaran pada batch tidak memiliki item yang dapat direkonsiliasi.')
        return self.clickerp_reconcile(matches=matches)
