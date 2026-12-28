"""Pengajuan pengembalian dana dari portal pelanggan.

Modul ini menerima, memverifikasi, dan memeriksa. Tidak ada satu pun langkah di sini yang mengeluarkan uang atau menulis jurnal."""
import json
import re
import secrets
from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, LockError, UserError
from odoo.fields import NO_ACCESS
from odoo.tools import mute_logger
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_vault.lib.cipher import VaultError

from .crypt import box, prints
from .refund_evidence import KINDS
from .refund_type import SOURCES
from .statement_line import FINANCE

STATES = [('draft', 'Draf Pelanggan'), ('submitted', 'Periksa Berkas'), ('review', 'Ditinjau'), ('revise', 'Menunggu Pelanggan'), ('approval', 'Menunggu Persetujuan'), ('approved', 'Disetujui'), ('paying', 'Sedang Dibayar'), ('paid', 'Dibayar'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan')]
RISKS = [('low', 'Rendah'), ('medium', 'Sedang'), ('high', 'Tinggi')]
FUNDS = [('waiting', 'Menunggu Dana Terbukti'), ('found', 'Ditemukan, Belum Dibukukan'), ('note', 'Menunggu Nota Kredit'), ('short', 'Sisanya Kurang'), ('ready', 'Dana Tersedia')]
FILES_BY_RISK = {'low': (), 'medium': ('account',), 'high': ('account', 'identity')}
LIVE_STATES = ('submitted', 'review', 'revise', 'approval', 'approved', 'paying')      # yang sudah dibayar dijaga oleh jurnalnya
CANCELLABLE = ('draft', 'submitted', 'review', 'revise', 'approval', 'approved')
LIVE = f'state IN {LIVE_STATES}'
DRAFT_DAYS = 7
NEW_CONTACT_DAYS = 30


def parse_amount(text, currency):
    """'Rp 1.500.000,50' → 1500000.5. Bentuk yang meragukan ditolak, bukan ditebak."""
    text = re.sub(r'^rp\.?|\s', '', (text or '').strip().lower())
    if re.fullmatch(r'\d{1,3}(\.\d{3})+(,\d{1,2})?|\d{1,15}(,\d{1,2})?', text):
        return currency.round(float(text.replace('.', '').replace(',', '.')))
    return 0.0


def plain_name(name):
    words = re.sub(r'[^\w\s]', ' ', (name or '').lower()).split()
    return ' '.join(sorted(word for word in words if word not in ('pt', 'cv', 'ud', 'tbk', 'bapak', 'ibu')))


class RefundRequest(models.Model):
    _name = 'clickerp.refund.request'
    _description = 'Pengajuan Pengembalian'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'submitted_at desc, id desc'

    name = fields.Char('Nomor', required=True, readonly=True, default='/', copy=False)
    token = fields.Char(readonly=True, copy=False, index=True, groups=NO_ACCESS)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='restrict', index=True)
    contact_id = fields.Many2one('clickerp.refund.contact', 'Kontak Portal', readonly=True, ondelete='restrict')
    known_name = fields.Char('Nama yang Dikenal', readonly=True, help='Nama pelanggan saat diundang. Dibandingkan dengan nama pemilik rekening tujuan.')
    staff_id = fields.Many2one('res.users', 'Dibuatkan Oleh', readonly=True, help='Petugas yang mengisi pengajuan ini untuk pelanggan.')
    manual_by_id = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True)
    manual_note = fields.Char('Cara Memastikan', readonly=True)
    requester_id = fields.Many2one('res.partner', 'Pengaju', required=True, readonly=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, readonly=True, ondelete='restrict', index=True)
    type_id = fields.Many2one('clickerp.refund.type', 'Jenis', required=True, readonly=True, ondelete='restrict', tracking=True)
    state = fields.Selection(STATES, 'Status', required=True, readonly=True, default='draft', tracking=True, index=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', tracking=True, domain="[('share', '=', False), ('company_ids', 'in', company_id)]")

    source_kind = fields.Selection(SOURCES, 'Asal Uang', required=True, readonly=True)
    source_move_id = fields.Many2one('account.move', 'Dokumen Uangnya', readonly=True, ondelete='restrict', index='btree_not_null')
    fund_case_id = fields.Many2one('clickerp.fund.case', 'Dana Masuk', readonly=True, ondelete='set null')
    fund_state = fields.Selection(FUNDS, 'Dananya', compute='_compute_fund', compute_sudo=True)
    available_amount = fields.Monetary('Bisa Dikembalikan', compute='_compute_fund', compute_sudo=True, help='Sisa uangnya di pembukuan sekarang. Pernyataan pelanggan tidak pernah menaikkan angka ini.')
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, readonly=True)
    requested_amount = fields.Monetary('Diminta', required=True, readonly=True, tracking=True)
    approved_amount = fields.Monetary('Akan Dikembalikan', tracking=True, help='Bisa dikurangi sebelum persetujuannya diminta. Sesudahnya terkunci.')
    reason = fields.Text('Alasan Pelanggan', readonly=True)
    transfer_date = fields.Date('Tanggal Transfer', readonly=True)
    transfer_journal_id = fields.Many2one('account.journal', 'Rekening yang Dituju', readonly=True)

    dest_origin = fields.Boolean('Rekening Asal', readonly=True, help='Uangnya diminta kembali ke rekening yang dulu mengirimnya.')
    dest_bank = fields.Char('Bank Tujuan', readonly=True)
    dest_holder = fields.Char('Atas Nama', readonly=True)
    dest_sealed = fields.Char(readonly=True, groups=NO_ACCESS)
    dest_print = fields.Char(readonly=True, groups=NO_ACCESS, index='btree_not_null')
    dest_last4 = fields.Char('Rekening Berakhiran', readonly=True)
    dest_reason = fields.Char('Alasan Ganti Rekening', readonly=True)

    risk = fields.Selection(RISKS, 'Risiko', readonly=True)
    risk_note = fields.Text('Sebabnya', readonly=True)
    evidence_ids = fields.One2many('clickerp.refund.evidence', 'request_id', 'Berkas', readonly=True)
    missing_text = fields.Char('Masih Kurang', compute='_compute_missing_text', compute_sudo=True)
    challenge_ids = fields.One2many('clickerp.refund.challenge', 'request_id', groups=NO_ACCESS)
    submitted_at = fields.Datetime('Diajukan Pada', readonly=True)
    verified_at = fields.Datetime('Identitas Beres Pada', readonly=True)
    closed_at = fields.Datetime('Ditutup Pada', readonly=True)
    customer_message = fields.Text('Pesan untuk Pelanggan', readonly=True, help='Terbaca pelanggan di portalnya.')
    internal_note = fields.Text('Catatan Internal', readonly=True, help='Tidak pernah terlihat pelanggan.')

    _token = models.UniqueIndex('(token)')
    _amount = models.Constraint('CHECK (requested_amount > 0)', 'Nominalnya harus lebih dari nol.')
    _approved = models.Constraint('CHECK (approved_amount > 0 AND approved_amount <= requested_amount)', 'Yang dikembalikan harus lebih dari nol dan tidak melebihi yang diminta.')
    _identity = models.Constraint('CHECK (contact_id IS NOT NULL OR staff_id IS NOT NULL)', 'Pengajuan harus berasal dari pelanggan atau petugas.')
    _source_once = models.UniqueIndex(f'(source_move_id) WHERE source_move_id IS NOT NULL AND {LIVE}', 'Uang ini sudah punya pengajuan yang berjalan.')
    _transfer_once = models.UniqueIndex(f'(company_id, partner_id, transfer_date, requested_amount) WHERE source_move_id IS NULL AND {LIVE}', 'Transfer ini sudah punya pengajuan yang berjalan.')

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Pengajuan dibuat pelanggan dari portalnya.'))
        for vals in vals_list:
            vals.update(name=self.env['ir.sequence'].next_by_code('clickerp.refund.request') or '/', token=secrets.token_urlsafe(16))
        return super().create(vals_list)

    def write(self, vals):
        own = {name for name in vals if name in self._fields and self._fields[name]._module == 'clickerp_money_control'}
        if not self.env.su and own - {'user_id', 'approved_amount'}:
            raise UserError(self.env._('Isi dan status pengajuan hanya berubah lewat tombolnya.'))
        if not self.env.su and 'approved_amount' in vals:
            self._need_finance('review')
            for request in self:
                request._event('amount_changed', f"{request._money(request.approved_amount)} → {request._money(vals['approved_amount'])}", before=request.approved_amount, after=vals['approved_amount'])
        before = {request.id: request.user_id for request in self} if not self.env.su and 'user_id' in vals else {}
        result = super().write(vals)
        for request in self.filtered(lambda r: r.id in before and r.user_id != before[r.id]):
            request._event('assigned', request.user_id.name or '-', before=before[request.id].id, after=request.user_id.id)
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Pengajuan tidak dihapus, supaya riwayatnya tetap ada.'))

    def _event(self, action, summary, **details):
        self.ensure_one()
        return self.env['clickerp.money.event']._record(self, action, summary, **details)

    def _lock(self, *states):
        try:
            self.sudo().lock_for_update()
        except LockError as error:
            raise UserError(self.env._('Pengajuan ini sedang diproses. Muat ulang halamannya sebentar lagi.')) from error
        self.invalidate_recordset()
        for request in self:
            if request.sudo().state not in states:
                raise UserError(self.env._('Pengajuan ini berstatus %s, jadi langkah itu tidak berlaku lagi. Muat ulang halamannya.', dict(STATES)[request.sudo().state]))

    # ------------------------------------------------------------------ uangnya
    @api.model
    def _open_credit(self, move, partner):
        """Uang pelanggan itu yang masih terbuka di dokumen ini, dalam mata uangnya."""
        lines = self._credit_lines(move, partner)
        return abs(sum(lines.mapped('amount_residual_currency'))) if len(lines.currency_id) == 1 else 0.0

    @api.model
    def _credit_lines(self, move, partner):
        deposit = move.company_id.money_deposit_account_id
        return move.line_ids.filtered(lambda aml: aml.partner_id.commercial_partner_id == partner and aml.parent_state == 'posted' and aml.amount_residual < 0 and (aml.account_id.account_type == 'asset_receivable' or aml.account_id == deposit))

    @api.depends('source_move_id.line_ids.amount_residual', 'source_move_id.reversal_move_ids.line_ids.amount_residual', 'source_move_id.reversal_move_ids.state', 'source_kind', 'approved_amount',
                 'payout_move_id', 'fund_case_id.reclass_move_id.line_ids.amount_residual', 'fund_case_id.state')
    def _compute_fund(self):
        for request in self:
            move, case, payout = request.source_move_id, request.fund_case_id, request.payout_move_id or request._payout_move()
            request.available_amount = self._limit(payout, request.partner_id, request) if payout else 0.0
            if payout and request.currency_id.compare_amounts(request.available_amount, request.approved_amount) >= 0:
                request.fund_state = 'ready'
            elif not move:
                request.fund_state = 'waiting'
            elif request.source_kind == 'invoice' and move.move_type == 'out_invoice' and not payout:
                request.fund_state = 'note'
            else:
                request.fund_state = 'found' if case and not case._booked() else 'short'

    # ------------------------------------------------------------------ isi dari pelanggan
    def _digest(self):
        """Semua yang disetujui pelanggan saat ia memasukkan kodenya."""
        self.ensure_one()
        request = self.sudo()
        return json.dumps([request.token, request.type_id.id, request.source_move_id.id, request.currency_id.id, request.requested_amount, str(request.transfer_date or ''),
                           request.reason, request.dest_print, request.dest_holder, request.dest_bank])

    @api.model
    def _portal_save(self, contact, values, draft=None, staff=None):
        """Buat draf, atau perbarui draf yang sama. Setiap perubahan menggugurkan kode yang sudah dikirim."""
        self, contact = self.sudo(), contact.sudo()
        if draft:
            draft = draft.sudo()
            draft._lock('draft')
        _, company, text = self.env._, contact.company_id, lambda name, size=120: (values.get(name) or '').strip()[:size]
        number = lambda name: int(values[name]) if str(values.get(name) or '').isdecimal() and len(str(values[name])) < 10 else 0      # noqa: E731
        kind_id, source = number('type'), None
        if values.get('source'):
            source = next((item for item in contact._sources() if item['move'].id == number('source')), None)
            if not source:
                raise UserError(_('Uang itu tidak ada di daftar Anda. Pilih lagi dari daftarnya.'))
        kind = source['kind'] if source else 'none'
        refund_type = contact._types(kind).filtered(lambda t: t.id == kind_id)
        if not refund_type:
            raise UserError(_('Pilih jenis pengajuannya.'))
        currency = source['currency'] if source else company.currency_id
        amount = source['amount'] if source and not text('amount') else parse_amount(text('amount'), currency)
        if amount <= 0:
            raise UserError(_('Tulis nominalnya dengan angka, misalnya 250.000.'))
        if source and currency.compare_amounts(amount, source['amount']) > 0:
            raise UserError(_('Nominalnya paling banyak %s.', formatLang(self.env, source['amount'], currency_obj=currency)))
        if not text('reason'):
            raise UserError(_('Tulis alasannya, supaya kami tidak perlu bertanya lagi.'))
        day = False
        if not source:
            try:
                day = fields.Date.to_date(text('date'))
            except ValueError:
                day = False
            if not day or not fields.Date.context_today(self) - timedelta(days=3650) <= day <= fields.Date.context_today(self):
                raise UserError(_('Isi tanggal transfernya. Tanggalnya tidak boleh di masa depan.'))
        journal = contact._bank_journals().filtered(lambda j: j.id == number('journal')) if refund_type.ask_account else self.env['account.journal']
        vals = {
            'company_id': company.id, 'contact_id': contact._origin.id, 'known_name': contact.known_name, 'requester_id': contact.partner_id.id, 'partner_id': contact.commercial_partner_id.id, 'type_id': refund_type.id,
            'source_kind': kind, 'source_move_id': source['move'].id if source else False, 'currency_id': currency.id, 'requested_amount': amount, 'approved_amount': amount, 'reason': text('reason', 2000),
            'transfer_date': day, 'transfer_journal_id': journal.id, 'staff_id': staff.id if staff else False}
        account = self._portal_account(contact, source, values, text)
        if draft:
            draft.write(vals)
            draft.challenge_ids.spent = True
            request = draft
        else:
            request = self.create(vals)
        try:
            request.write({'dest_sealed': box.encrypt(account['number'], request._account_purpose()), 'dest_print': box.fingerprint(account['number'], 'account'), 'dest_last4': account['number'][-4:],
                           'dest_origin': account['origin'], 'dest_bank': account['bank'], 'dest_holder': account['holder'], 'dest_reason': account['reason']})
        except VaultError as error:
            raise UserError(_('Pengajuan belum bisa diterima. Hubungi kami.')) from error
        request._assess()
        return request

    def _portal_account(self, contact, source, values, text):
        _ = self.env._
        origin = source and contact._origin_account(source['move'])
        if origin and values.get('dest', 'origin') != 'new':
            return {**origin, 'origin': True, 'reason': False}
        number = re.sub(r'[\s.\-]', '', text('number', 60))
        if not re.fullmatch(r'\d{6,25}', number):
            raise UserError(_('Isi nomor rekening tujuan dengan angka saja.'))
        for name, label in (('bank', _('nama banknya')), ('holder', _('nama pemilik rekeningnya'))):
            if not text(name):
                raise UserError(_('Isi %s.', label))
        if origin and not text('dest_reason'):
            raise UserError(_('Tulis alasan memakai rekening lain.'))
        return {'number': number, 'bank': text('bank'), 'holder': text('holder'), 'origin': False, 'reason': text('dest_reason', 300) or False}

    def _account_purpose(self):
        return f'account:{self.sudo().token}'

    # ------------------------------------------------------------------ risiko dan berkas
    def _assess(self):
        """Tingkat risiko dari aturan yang tertulis, beserta sebabnya. Hasilnya menentukan berkas apa yang diminta."""
        for request in self.sudo():
            _, contact, high, medium = self.env._, request.contact_id, [], []
            company_amount = request.currency_id._convert(request.requested_amount, request.company_id.currency_id, request.company_id, fields.Date.context_today(self))
            known = {plain_name(name) for name in (request.known_name, request._sender_name()) if name}
            if request.type_id.high_risk:
                high.append(_('Jenis pengajuan ini selalu diperiksa identitasnya'))
            if plain_name(request.dest_holder) not in known and not request.dest_origin:
                high.append(_('Pemilik rekening tujuan (%(holder)s) bukan %(name)s', holder=request.dest_holder, name=request.known_name))
            if contact.replaced and contact.confirmed_at and contact.confirmed_at > fields.Datetime.now() - timedelta(days=NEW_CONTACT_DAYS):
                high.append(_('Alamat penerima kodenya baru diganti'))
            if self.env['clickerp.refund.contact'].sudo().search_count([('partner_id', '=', request.requester_id.id), ('company_id', '=', request.company_id.id), ('state', '=', 'waiting')], limit=1):
                high.append(_('Email pelanggan baru diganti dan belum dibenarkan'))
            others = [('id', '!=', request.id), ('company_id', '=', request.company_id.id), ('partner_id', '!=', request.partner_id.id), ('state', 'not in', ('draft', 'cancelled'))]
            if request.dest_sealed and (same := self.sudo().search([*others, ('dest_print', 'in', prints(request._account_number(), 'account'))], limit=1)):
                high.append(_('Rekening tujuannya juga dipakai pelanggan lain di %s', same.name))
            if request.dest_sealed and (employee := self._employee_of(request._account_number())):
                high.append(_('Rekening tujuannya milik karyawan: %s', employee.name))
            again = [('id', '!=', request.id), ('company_id', '=', request.company_id.id), ('partner_id', '=', request.partner_id.id), ('state', '=', 'paid')]
            if request.source_kind == 'none' and (same := self.sudo().search([*again, ('transfer_date', '=', request.transfer_date), ('requested_amount', '=', request.requested_amount)], limit=1)):
                high.append(_('Transfer dengan tanggal dan nominal ini sudah dikembalikan di %s', same.name))
            if not request.source_move_id and (same := self.sudo().search([*others, ('transfer_date', '=', request.transfer_date), ('requested_amount', '=', request.requested_amount)], limit=1)):
                high.append(_('Transfer dengan tanggal dan nominal yang sama diajukan pelanggan lain di %s', same.name))
            if not request.dest_origin:
                medium.append(_('Rekening tujuannya bukan rekening asal') if request.source_move_id else _('Rekening asalnya belum terbukti'))
            if company_amount > request.company_id.money_refund_limit:
                medium.append(_('Nominalnya di atas %s', formatLang(self.env, request.company_id.money_refund_limit, currency_obj=request.company_id.currency_id)))
            risk, note = 'high' if high else 'medium' if medium else 'low', '\n'.join(high + medium) or False
            if (request.risk, request.risk_note) != (risk, note):
                request.write({'risk': risk, 'risk_note': note})

    @api.model
    def _employee_of(self, number):
        """Karyawan pemilik rekening ini, bila ada. Pengembalian ke rekening karyawan selalu diperiksa sebagai risiko tinggi."""
        accounts = self.env['res.partner.bank'].sudo().search([('sanitized_account_number', '=', number)])
        return self.env['hr.employee'].sudo().search([('bank_account_ids', 'in', accounts.ids)], limit=1) if accounts else self.env['hr.employee']

    def _sender_name(self):
        """Nama pengirim menurut bank, bila uangnya sudah ketemu."""
        return self.env['clickerp.refund.contact']._bank_lines(self.source_move_id)[:1].partner_name if self.source_move_id else False

    def _missing_files(self):
        """Jenis berkas yang masih harus diunggah pelanggan. Yang ditolak dihitung belum ada."""
        self.ensure_one()
        request = self.sudo()
        needed = (('transfer',) if request.type_id.need_proof else ()) + FILES_BY_RISK[request.risk or 'high']
        return [kind for kind in needed if not request.evidence_ids.filtered(lambda e: e.kind == kind and e.state != 'refused')]

    @api.depends('evidence_ids.state', 'risk', 'type_id')
    def _compute_missing_text(self):
        labels = dict(KINDS)
        for request in self:
            request.missing_text = ', '.join(labels[kind] for kind in request._missing_files())

    def _add_file(self, kind, name, content):
        self.ensure_one()
        request = self.sudo()
        if kind == 'payment':
            raise UserError(self.env._('Pilih jenis berkasnya.'))       # bukti bayar hanya dari pelaksananya
        request._lock(*(('submitted', 'review', 'revise') if request.staff_id else ('draft', 'revise')))
        return self.env['clickerp.refund.evidence'].sudo()._store(request, kind, name, content)

    # ------------------------------------------------------------------ kode dan pengiriman
    def _send_code(self, address):
        self.ensure_one()
        self._lock('draft')
        return self.env['clickerp.refund.challenge'].sudo()._issue(self.sudo(), address)

    def _twin(self):
        """Pengajuan lain yang masih berjalan untuk uang yang sama."""
        self.ensure_one()
        live = [('id', '!=', self.id), ('state', 'in', LIVE_STATES)]
        same = [('source_move_id', '=', self.source_move_id.id)] if self.source_move_id else [
            ('source_move_id', '=', False), ('company_id', '=', self.company_id.id), ('partner_id', '=', self.partner_id.id), ('transfer_date', '=', self.transfer_date), ('requested_amount', '=', self.requested_amount)]
        return self.sudo().search(live + same, limit=1)

    def _submit(self, code, address):
        """→ '' bila terkirim, atau penjelasan untuk pelanggan. Satu-satunya jalan dari draf ke Keuangan, dan selalu lewat kode yang sah."""
        self.ensure_one()
        _, request = self.env._, self.sudo()
        try:
            request._lock('draft')
        except UserError as error:
            return str(error)
        request._assess()
        if request._missing_files():
            return _('Masih kurang: %s.', request.missing_text)
        if problem := request._blocked() or self.env['clickerp.refund.challenge'].sudo()._check(request, code):
            return problem
        return request._enter()

    def _blocked(self):
        """→ '' bila uangnya masih bisa diajukan, atau penjelasannya."""
        if twin := self._twin():
            return self.env._('Uang ini sudah diajukan di %s. Lihat pengajuan itu untuk perkembangannya.', twin.name)
        if self.source_move_id and self.currency_id.compare_amounts(self.requested_amount, self._offered()) > 0:
            return self.env._('Sisa uangnya berubah sejak draf ini dibuat. Klik “Ubah” untuk memperbarui nominalnya.')
        return ''

    def _enter(self):
        """Masuk ke antrean Keuangan. → '' atau penjelasan bila uangnya baru saja diajukan di tempat lain."""
        request, _ = self.sudo(), self.env._
        try:
            with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                # Penugasannya diberitahukan lewat Pekerjaan Saya, jadi tidak perlu email kedua.
                request.with_context(mail_auto_subscribe_no_notify=True).write({'state': 'submitted', 'submitted_at': fields.Datetime.now(), 'user_id': request.company_id.money_user_id.id})
                self.env.flush_all()
        except UniqueViolation:
            return _('Uang ini baru saja diajukan dari halaman lain. Buka daftar pengajuan untuk melihatnya.')
        request._event('refund_submitted', f'{request.type_id.name} · {request._amount_text()}', amount=request.requested_amount, currency=request.currency_id.name, risk=request.risk,
                       reasons=request.risk_note or '', account=f'•••• {request.dest_last4}', origin=request.dest_origin, staff=request.staff_id.login or '')
        request._advance()
        request._tell_staff(_('Periksa pengajuan %s', request.name))
        request._tell_customer(_('Pengajuan Anda sudah kami terima.'))
        return ''

    def _offered(self):
        """Batas nominal yang berlaku sekarang untuk uang ini."""
        return next((item['amount'] for item in self._as_contact()._sources() if item['move'] == self.source_move_id), 0.0)

    def _as_contact(self):
        """Kontak pengajunya. Untuk pengajuan yang dibuatkan petugas, kontak sementara yang tidak disimpan."""
        self.ensure_one()
        return self.contact_id or self._guest(self.requester_id, self.company_id)

    @api.model
    def _guest(self, partner, company):
        return self.env['clickerp.refund.contact'].sudo().new({'partner_id': partner.id, 'company_id': company.id, 'known_name': partner.commercial_partner_id.name, 'state': 'active'})

    def _advance(self):
        """Semua berkas wajib sudah diterima petugas, atau memang tidak ada yang diminta: pengajuannya siap ditinjau."""
        for request in self.sudo().filtered(lambda r: r.state in ('submitted', 'review')):
            pending = request.evidence_ids.filtered(lambda e: e.state == 'new')
            ready = not pending and not request._missing_files() and bool(request.contact_id or request.manual_by_id)
            if ready and request.state == 'submitted':
                request.write({'state': 'review', 'verified_at': fields.Datetime.now()})
                request._event('refund_verified', self.env._('Identitas dan berkasnya beres'))
            elif not ready and request.state == 'review':
                request.write({'state': 'submitted', 'verified_at': False})

    def _portal_complete(self):
        """Pelanggan sudah melengkapi yang diminta. → '' atau penjelasan."""
        self.ensure_one()
        request = self.sudo()
        request._lock('revise')
        if request._missing_files():
            return self.env._('Masih kurang: %s.', request.missing_text)
        request.write({'state': 'submitted', 'verified_at': False, 'customer_message': False})
        request._event('refund_completed', self.env._('Dilengkapi pelanggan'))
        request._advance()
        request._tell_staff(self.env._('%s sudah dilengkapi pelanggan', request.name))
        return ''

    def _portal_cancel(self):
        self.ensure_one()
        request = self.sudo()
        request._lock(*CANCELLABLE)
        request._close('cancelled', 'refund_cancelled', self.env._('Dibatalkan pelanggan'))

    def _close(self, state, action, summary):
        self.ensure_one()
        if self.state == 'draft':
            self.evidence_ids.unlink()      # belum pernah diajukan, jadi tidak ada alasan menyimpannya
        self.evidence_ids.filtered(lambda e: e.kind == 'transfer').state = 'refused'     # buktinya boleh dipakai lagi di pengajuan baru
        self.challenge_ids.spent = True
        self.write({'state': state, 'closed_at': fields.Datetime.now()})
        self.activity_unlink(['mail.mail_activity_data_todo'])
        self._event(action, summary)

    # ------------------------------------------------------------------ memberi tahu
    def _amount_text(self):
        return formatLang(self.env, self.requested_amount, currency_obj=self.currency_id)

    def _tell_staff(self, summary):
        self.ensure_one()
        user = self.user_id or self.company_id.money_user_id
        if user:
            self.activity_unlink(['mail.mail_activity_data_todo'])
            self.activity_schedule('mail.mail_activity_data_todo', fields.Date.context_today(self), user_id=user.id, summary=summary)

    def _tell_customer(self, message):
        self.ensure_one()
        if not self.contact_id:
            return      # dibuatkan petugas: belum ada alamat yang dipastikan miliknya
        env = self.env(user=SUPERUSER_ID) if self.env.user.share else self.env      # di obrolan internal, kabar ini bukan tulisan pelanggannya
        env.ref('clickerp_money_control.mail_template_request').clickerp_send(self.with_env(env), self.contact_id.email, email_from=self.company_id.email_formatted or None, message=message, url=f'{self.get_base_url()}/my/pengembalian/{self.token}')

    # ------------------------------------------------------------------ petugas
    def _need_finance(self, *states):
        self.ensure_one()
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Langkah ini dikerjakan Keuangan.'))
        self.check_access('read')
        self._lock(*states)

    def _account_number(self):
        return box.decrypt(self.sudo().dest_sealed, self._account_purpose())

    def action_show_account(self):
        self.ensure_one()
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Nomor rekening pelanggan hanya dibuka Keuangan.'))
        self.check_access('read')
        try:
            number = self._account_number()
        except VaultError as error:
            raise UserError(self.env._('Nomornya tidak bisa dibuka: kunci MONEY_ENCRYPTION_KEY di server hilang atau berubah.')) from error
        self._event('account_opened', f'•••• {self.dest_last4}')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info', 'sticky': True, 'title': self.env._('Rekening tujuan %s', self.name), 'message': f'{self.dest_bank or "-"} {number} · {self.dest_holder or "-"}'}}

    def _reply(self, kind):
        wizard = self.env['clickerp.refund.reply'].create({'request_id': self.id, 'kind': kind})
        titles = {'revise': self.env._('Minta Dilengkapi'), 'reject': self.env._('Tolak Pengajuan'), 'message': self.env._('Kirim Pesan')}
        return {'type': 'ir.actions.act_window', 'name': titles[kind], 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_revise(self):
        self._need_finance('submitted', 'review')
        return self._reply('revise')

    def action_reject(self):
        self._need_finance('submitted', 'review', 'revise')
        return self._reply('reject')

    def action_message(self):
        self._need_finance('submitted', 'review', 'revise')
        return self._reply('message')

    def action_manual_verify(self):
        self._need_finance('submitted', 'revise')
        if not self.staff_id or self.manual_by_id:
            raise UserError(self.env._('Pengajuan ini tidak menunggu verifikasi manual.'))
        if self.staff_id == self.env.user:
            raise UserError(self.env._('Anda yang membuatkan pengajuan ini, jadi pelanggannya dipastikan rekan lain.'))
        return self._window('clickerp.refund.manual', self.env._('Pastikan Pelanggannya'))

    def action_upload(self):
        self._need_finance('submitted', 'review', 'revise')
        if not self.staff_id:
            raise UserError(self.env._('Berkas pengajuan ini diunggah pelanggan dari portalnya. Klik “Minta Dilengkapi”.'))
        return self._window('clickerp.refund.upload', self.env._('Tambah Berkas'), kind=next(iter(self._missing_files()), 'other'))

    def _window(self, model, title, **values):
        wizard = self.env[model].create({'request_id': self.id, **values})
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_link(self):
        """Hubungkan pengajuan salah transfer dengan uangnya di mutasi bank."""
        self._need_finance('submitted', 'review', 'revise')
        if self.source_move_id:
            raise UserError(self.env._('Uangnya sudah terhubung.'))
        wizard = self.env['clickerp.refund.link'].create({'request_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Hubungkan Uangnya'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _match_origin(self):
        """Setelah uangnya ditemukan: nomor yang diketik pelanggan dibandingkan dengan rekening pengirim menurut bank."""
        for request in self.sudo().filtered('source_move_id'):
            origin = self.env['clickerp.refund.contact']._origin_account(request.source_move_id)
            if origin and origin['number'] == request._account_number() and not request.dest_origin:
                request.write({'dest_origin': True, 'dest_reason': False})
            request._assess()

    def _wrong_destination(self):
        """Salah transfer dikembalikan ke rekening yang mengirimnya, selama perusahaan mewajibkannya dan bank menyebut rekeningnya."""
        self.ensure_one()
        request = self.sudo()
        return request.source_kind == 'none' and request.company_id.money_origin_only and not request.dest_origin and bool(self.env['clickerp.refund.contact']._origin_account(request.source_move_id))

    def action_open_case(self):
        self.ensure_one()
        case = self.fund_case_id
        return {'type': 'ir.actions.act_window', 'name': case.name, 'res_model': case._name, 'res_id': case.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_open_source(self):
        self.ensure_one()
        return self.source_move_id.action_open_business_doc()

    # ------------------------------------------------------------------ halaman pelanggan
    def _portal_state(self):
        self.ensure_one()
        _ = self.env._
        return {'draft': (_('Belum dikirim'), 'secondary'), 'submitted': (_('Berkas diperiksa'), 'info'), 'review': (_('Ditinjau'), 'info'), 'revise': (_('Perlu dilengkapi'), 'warning'), 'approval': (_('Ditinjau'), 'info'), 'approved': (_('Disetujui'), 'success'), 'paying': (_('Disetujui'), 'success'), 'paid': (_('Dana dikirim'), 'success'),
                'rejected': (_('Ditolak'), 'danger'), 'cancelled': (_('Dibatalkan'), 'secondary')}[self.state]

    def _timeline(self):
        """[(judul, waktu, keadaan)] dengan bahasa awam. Tidak memuat nama petugas, risiko, atau catatan internal."""
        self.ensure_one()
        _, request = self.env._, self.sudo()
        steps = [(_('Diajukan') if request.submitted_at else _('Lengkapi, lalu kirim'), request.submitted_at, 'done' if request.submitted_at else 'now'),
                 (_('Identitas dan berkas diperiksa'), request.verified_at, 'done' if request.verified_at else 'now' if request.submitted_at else 'next')]
        if request.state in ('rejected', 'cancelled'):
            return [step for step in steps if step[2] == 'done'] + [(_('Ditolak') if request.state == 'rejected' else _('Dibatalkan'), request.closed_at, 'stop')]
        agreed = bool(request.approved_at)
        return steps + [(_('Ditinjau Keuangan'), request.approved_at, 'done' if agreed else 'now' if request.verified_at else 'next'), (_('Dana dikirim'), request.paid_at, 'done' if request.paid_at else 'now' if agreed else 'next')]

    @api.model
    def _cron_purge(self):
        """Tiap malam: draf yang ditinggalkan dibersihkan, isi berkas yang lewat masa simpannya dihapus, begitu juga hitungan dan kode lama."""
        now = fields.Datetime.now()
        for draft in self.sudo().search([('state', '=', 'draft'), ('write_date', '<', now - timedelta(days=DRAFT_DAYS))]):
            draft._close('cancelled', 'refund_cancelled', self.env._('Draf tidak dilanjutkan pelanggan'))
        for company in self.env['res.company'].sudo().search([]):
            self.sudo().search([('company_id', '=', company.id), ('closed_at', '<', now - timedelta(days=company.money_evidence_days))]).evidence_ids._purge()
        self.env['clickerp.refund.challenge'].sudo().search([('create_date', '<', now - timedelta(days=30))]).unlink()
        self.env['clickerp.refund.throttle'].sudo().search([('window_start', '<', now - timedelta(days=2))]).unlink()
