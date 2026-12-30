"""Pencairan pengembalian dana. Uangnya dikirim orang di bank; di sini hanya dicatat, dilunasi ke sumbernya, dan dibandingkan dengan mutasi bank.

Setiap percobaan bayar satu baris. Database hanya mengizinkan satu percobaan aktif per pengajuan, jadi dua pelaksana tidak bisa membayar uang yang sama."""
import re
import secrets
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_smartfill.lib.identifiers import compact

from .crypt import box, prints
from .refund_approval import TODO

PAYER, MANAGER = 'clickerp_money_control.group_money_payer', 'account.group_account_manager'
OUTCOMES = [('waiting', 'Menunggu Mutasi Bank'), ('mismatch', 'Selisih'), ('done', 'Selesai, Cocok dengan Bank')]


class RefundDisbursement(models.Model):
    _name = 'clickerp.refund.disbursement'
    _description = 'Percobaan Pembayaran Pengembalian'
    _order = 'id desc'
    _rec_name = 'key'

    request_id = fields.Many2one('clickerp.refund.request', 'Pengajuan', required=True, readonly=True, ondelete='restrict', index=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True, index=True)
    key = fields.Char('Kunci Percobaan', required=True, readonly=True, copy=False, default=lambda self: secrets.token_hex(8))
    phase = fields.Selection([('process', 'Diproses'), ('paid', 'Dibayar'), ('failed', 'Gagal')], 'Keadaan', required=True, readonly=True, default='process')
    payer_id = fields.Many2one('res.users', 'Pelaksana', required=True, readonly=True, ondelete='restrict')
    started_at = fields.Datetime('Dimulai Pada', readonly=True, default=fields.Datetime.now)
    journal_id = fields.Many2one('account.journal', 'Dari Rekening', required=True, readonly=True, ondelete='restrict')
    payment_id = fields.Many2one('account.payment', 'Pembayaran', readonly=True, ondelete='restrict', index='btree_not_null')
    bank_date = fields.Date('Tanggal Transfer', readonly=True)
    bank_reference = fields.Char('Referensi Bank', readonly=True)
    reference_key = fields.Char(readonly=True)
    shared = fields.Boolean(readonly=True, help='Dibayar lewat berkas bank bersama pembayaran lain, jadi referensi dan buktinya sama.')
    failure = fields.Char('Sebab Gagal', readonly=True)

    _key = models.Constraint('unique(key)', 'Kunci percobaan harus unik.')
    _one_active = models.UniqueIndex("(request_id) WHERE phase <> 'failed'", 'Pengajuan ini sedang atau sudah dibayar.')
    _payment = models.UniqueIndex('(payment_id) WHERE payment_id IS NOT NULL', 'Satu pembayaran untuk satu percobaan.')
    _reference = models.UniqueIndex("(journal_id, reference_key) WHERE phase = 'paid' AND NOT shared", 'Referensi bank ini sudah dipakai pembayaran lain.')

    def _money(self):
        return self.request_id._money(self.request_id.approved_amount)

    # ------------------------------------------------------------------ pembukuan
    def _book(self, date, account=None):
        """Buat dan posting pembayarannya, lalu lunasi kredit atau titipan yang dikembalikan. Tanpa nota kredit baru dan tanpa menyentuh pajak."""
        self.ensure_one()
        disbursement, request = self.sudo(), self.sudo().request_id
        source, journal = request.payout_move_id, disbursement.journal_id
        credit = request._credit_lines(source, request.partner_id)
        method = journal._get_available_payment_method_lines('outbound').sorted(lambda line: line.code != 'manual')[:1]
        if not method:
            raise guide_error(self.env, self.env._('Rekening %s belum punya metode pembayaran keluar. Isi di jurnalnya, tab Pembayaran Keluar.', journal.name),
                              'account.action_account_journal_form', self.env._('Buka Jurnalnya'), res_id=journal.id)
        payment = self.env['account.payment'].create({
            'payment_type': 'outbound', 'partner_type': 'customer', 'partner_id': request.partner_id.id, 'amount': request.approved_amount, 'currency_id': request.currency_id.id, 'date': date,
            'journal_id': journal.id, 'payment_method_line_id': method.id, 'memo': request.name, 'partner_bank_id': account.id if account else False,
            **({'destination_account_id': credit.account_id.id} if len(credit.account_id) == 1 else {})})
        disbursement.payment_id = payment
        payment.action_post()
        if not payment.move_id or payment.outstanding_account_id == journal.default_account_id:
            raise guide_error(self.env, self.env._('Pembayaran keluar dari %s belum memakai akun perantara, jadi tidak bisa dibandingkan dengan mutasi bank. Isi di jurnalnya, tab Pembayaran Keluar.', journal.name),
                              'account.action_account_journal_form', self.env._('Buka Jurnalnya'), res_id=journal.id)
        counterpart = payment.move_id.line_ids.filtered(lambda line: line.account_id == payment.destination_account_id)
        if credit:
            (counterpart | credit).sudo().reconcile()
        request._release(keep=True)
        return payment

    def _bank_account(self):
        """Rekening tujuan di kontak pelanggan, untuk berkas bank. Tidak ditandai tepercaya: itu keputusan orang yang berhak."""
        request = self.sudo().request_id
        number, Bank = request._account_number(), self.env['res.partner.bank'].sudo()
        account = Bank.search([('sanitized_account_number', '=', number), ('partner_id', '=', request.partner_id.id)], limit=1)
        return account or Bank.create({'account_number': number, 'partner_id': request.partner_id.id, 'allow_out_payment': False})

    def _finish(self, date, reference, proof_name, proof, shared):
        """Uangnya sudah dikirim: catat referensi dan buktinya. Satu bukti dan satu referensi hanya untuk satu pembayaran, kecuali dalam satu berkas bank."""
        _, key = self.env._, compact(reference)
        if not key:
            raise UserError(_('Isi nomor referensi dari bank.'))
        for disbursement in self:
            twin = self.sudo().search([('id', 'not in', self.ids), ('journal_id', '=', disbursement.journal_id.id), ('reference_key', '=', key), ('phase', '=', 'paid')], limit=1)
            if twin:
                raise UserError(_('Referensi %(ref)s sudah dipakai untuk %(other)s. Periksa lagi di bank: jangan sampai satu transfer dicatat dua kali.', ref=reference, other=twin.request_id.name))
        for disbursement in self:
            request = disbursement.sudo().request_id
            self.env['clickerp.refund.evidence'].sudo()._store(request, 'payment', proof_name, proof, siblings=self.sudo().request_id, shared=shared)
            if not disbursement.sudo().payment_id:
                disbursement._book(date)
            disbursement.sudo().write({'phase': 'paid', 'bank_date': date, 'bank_reference': reference, 'reference_key': key, 'shared': shared})
            request._mark_paid(_('%(amount)s · %(ref)s', amount=disbursement.sudo()._money(), ref=reference), date=str(date), journal=disbursement.journal_id.code)


class RefundRequest(models.Model):
    _inherit = 'clickerp.refund.request'

    disbursement_ids = fields.One2many('clickerp.refund.disbursement', 'request_id', 'Pembayaran', readonly=True)
    paid_at = fields.Datetime('Dibayar Pada', readonly=True)
    received_at = fields.Datetime('Dikonfirmasi Pelanggan', readonly=True)
    outcome = fields.Selection(OUTCOMES, 'Menurut Bank', compute='_compute_outcome', store=True, compute_sudo=True, index=True)
    outcome_note = fields.Char('Selisihnya', compute='_compute_outcome', store=True, compute_sudo=True)
    outcome_seen = fields.Char(readonly=True)
    payer_id = fields.Many2one('res.users', 'Pelaksana', compute='_compute_payer_id', compute_sudo=True)
    can_pay = fields.Boolean(compute='_compute_can_pay')
    package_html = fields.Html('Paket Bukti', compute='_compute_package_html', sanitize=False, compute_sudo=True)

    # ------------------------------------------------------------------ dihitung dari jurnal
    def _live_payment(self):
        self.ensure_one()
        return self.sudo().disbursement_ids.filtered(lambda d: d.phase != 'failed').payment_id

    @api.depends('disbursement_ids.phase', 'disbursement_ids.payer_id')
    def _compute_payer_id(self):
        for request in self:
            request.payer_id = request.disbursement_ids.filtered(lambda d: d.phase != 'failed')[:1].payer_id

    @api.model
    def _bank_parts(self, payment):
        """Bagian pembayaran ini yang sudah cocok dengan mutasi bank. Penanda `is_matched` bawaan tidak dipakai: ia bisa menyala tanpa mutasi."""
        out = payment.move_id.line_ids.filtered(lambda line: line.account_id == payment.outstanding_account_id)
        return out.matched_debit_ids.filtered(lambda partial: partial.debit_move_id.move_id.statement_line_id)

    @api.depends('state', 'approved_amount', 'dest_print', 'disbursement_ids.phase', 'disbursement_ids.payment_id.move_id.line_ids.amount_residual', 'disbursement_ids.payment_id.move_id.state')
    def _compute_outcome(self):
        for request in self:
            payment, _ = request._live_payment() if request.state == 'paid' else None, self.env._
            if not payment:
                request.outcome, request.outcome_note = False, False
                continue
            parts, notes = self._bank_parts(payment), []
            if not parts:
                request.outcome, request.outcome_note = 'waiting', False
                continue
            amount = sum(parts.mapped('credit_amount_currency'))
            if request.currency_id.compare_amounts(amount, request.approved_amount):
                notes.append(_('bank mencatat %(bank)s, yang disetujui %(approved)s', bank=request._money(amount), approved=request._money(request.approved_amount)))
            for line in parts.debit_move_id.move_id.statement_line_id:
                number = re.sub(r'\D', '', line.account_number or '')
                if number and request.dest_print and box.ready() and request.dest_print not in prints(number, 'account'):
                    notes.append(_('rekening penerima di mutasi berakhiran %(bank)s, yang disetujui %(approved)s', bank=number[-4:], approved=request.dest_last4))
            if any(not line.reconciled for line in payment.move_id.line_ids.filtered(lambda line: line.account_id == payment.destination_account_id)):
                notes.append(_('pelunasan %s dibatalkan setelah dibayar', request.payout_move_id.name or ''))
            request.outcome, request.outcome_note = ('mismatch', '; '.join(notes)) if notes else ('done', False)

    # ------------------------------------------------------------------ pelaksana
    def _not_payer(self):
        """Yang mengajukan, membuatkan, memeriksa rekening, atau menyetujui tidak membayar. Tanpa pengecualian."""
        self.ensure_one()
        approval = self.sudo()._approval_requests()[:1]
        return self.sudo().staff_id | self._account_checkers() | approval.request_owner_id | approval.approver_ids.filtered(lambda line: line.status == 'approved').user_id

    @api.depends_context('uid')
    @api.depends('state', 'disbursement_ids.phase')
    def _compute_can_pay(self):
        """Tombol Bayar hanya tampil bagi yang memang boleh membayar pengajuan ini. Penjagaannya tetap di `action_pay`."""
        appointed = self.env.user.has_group(PAYER)
        for request in self:
            request.can_pay = appointed and (request.state == 'approved' and self.env.user not in request._not_payer() or request.state == 'paying' and request.sudo().payer_id == self.env.user)

    def action_pay(self):
        """Mulai membayar, atau lanjutkan percobaan sendiri. Pengajuannya terkunci atas nama pelaksana ini sampai dikonfirmasi atau dinyatakan gagal."""
        self.ensure_one()
        _, request = self.env._, self.sudo()
        if not self.env.user.has_group(PAYER):
            raise guide_error(self.env, _('Pembayaran dikerjakan Pelaksana Bayar. Orangnya ditunjuk di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                              'base.action_res_users', _('Buka Pengguna & Peran'), record=self[:1], kind=AccessError)
        self.check_access('read')
        if request.state == 'paying' and request.payer_id != self.env.user:
            raise UserError(_('%(who)s sedang membayar pengajuan ini. Jangan mentransfer lagi; tanyakan dulu kepadanya.', who=request.payer_id.name))
        self._lock('approved', 'paying')
        if self.env.user in self._not_payer():
            raise UserError(_('Anda ikut mengajukan, memeriksa, atau menyetujui pengembalian ini, jadi dibayar orang lain. Aturan ini berlaku untuk semua orang, termasuk administrator.'))
        if request.state == 'approved':
            changes = request._approval_changes()
            if changes or request._approval_requests()[:1].state != 'approved':
                raise UserError(_('%(name)s berubah sejak disetujui (%(what)s). Klik “Tarik Kembali”, lalu minta persetujuannya lagi.', name=request.name, what=', '.join(changes) or _('persetujuannya')))
            for hold in request.hold_ids:
                self.env['clickerp.refund.anchor'].sudo()._locked(hold.anchor_id.move_id)
            if not request._covered():
                raise UserError(_('Uangnya sudah terpakai sebagian sejak disetujui, jadi belum bisa dibayar. Klik “Tarik Kembali” supaya Keuangan memeriksanya.'))
            request.write({'state': 'paying', 'reminded_at': False})
            self.env['clickerp.refund.disbursement'].sudo().create({'request_id': request.id, 'payer_id': self.env.uid, 'journal_id': request._pay_journal().id})
            self._event('refund_paying', self.env.user.name)
        self._event('account_opened', f'•••• {request.dest_last4}')
        wizard = self.env['clickerp.refund.confirm'].create({'disbursement_ids': [(6, 0, request.disbursement_ids.filtered(lambda d: d.phase == 'process').ids)]})
        return wizard._open(_('Bayar %s', self.name))

    def _pay_journal(self):
        """Rekening yang dulu menerima uangnya, atau rekening bank pertama dengan mata uang yang sama."""
        request, currency = self.sudo(), self.currency_id
        same = lambda journal: (journal.currency_id or journal.company_id.currency_id) == currency      # noqa: E731
        received = self.env['clickerp.refund.contact']._bank_lines(request.payout_move_id).journal_id
        banks = self.env['account.journal'].sudo().search([('type', '=', 'bank'), ('company_id', '=', request.company_id.id)])
        journal = (received | banks).filtered(lambda j: j.type == 'bank' and same(j))[:1]
        if not journal:
            raise UserError(self.env._('Belum ada rekening bank dengan mata uang %s.', currency.name))
        return journal

    def _mark_paid(self, summary, **details):
        request = self.sudo()
        request.write({'state': 'paid', 'paid_at': fields.Datetime.now(), 'reminded_at': False})
        request.activity_unlink([TODO])
        self._event('refund_paid', summary, amount=request.approved_amount, currency=request.currency_id.name, payment=request._live_payment().name, account=f'•••• {request.dest_last4}', **details)
        request._tell_customer(self.env._('Dana sebesar %(amount)s sudah kami kirim ke rekening Anda yang berakhiran %(last)s. Biasanya tiba pada hari kerja yang sama.',
                                          amount=request._money(request.approved_amount), last=request.dest_last4))
        request._sync_bank()

    # ------------------------------------------------------------------ gagal
    def action_pay_failed(self):
        self._need_finance('paying', 'paid')
        self._may_fail()
        return self._window('clickerp.refund.fail', self.env._('Pembayaran Gagal'))

    def _may_fail(self):
        """Sebelum dibukukan: pelaksananya sendiri. Sesudahnya: Manajer Keuangan, dan hanya selama uangnya belum terlihat keluar di mutasi bank."""
        self.ensure_one()
        _, request, manager = self.env._, self.sudo(), self.env.user.has_group(MANAGER)
        payment = request._live_payment()
        if payment and not manager:
            raise UserError(_('Pembayarannya sudah dibukukan, jadi hanya Manajer Keuangan yang bisa menyatakannya gagal setelah memastikan ke bank.'))
        if not payment and request.payer_id != self.env.user and not manager:
            raise UserError(_('Hanya %s atau Manajer Keuangan yang bisa menyatakan pembayaran ini gagal.', request.payer_id.name))
        if payment and self._bank_parts(payment):
            raise UserError(_('Uangnya sudah keluar menurut mutasi bank, jadi tidak bisa dinyatakan gagal. Bila bank mengembalikannya, catat uang masuknya sebagai kasus baru.'))

    def _fail(self, reason):
        self.ensure_one()
        request, _ = self.sudo(), self.env._
        attempt = request.disbursement_ids.filtered(lambda d: d.phase != 'failed')
        payment = attempt.payment_id
        attempt.write({'phase': 'failed', 'failure': reason})
        request.evidence_ids.filtered(lambda e: e.kind == 'payment' and e.state != 'refused').state = 'refused'
        if payment:
            if payment.batch_payment_id.state == 'draft':
                payment.batch_payment_id = False
            payment.with_env(self.env).action_draft()
            payment.with_env(self.env).action_cancel()
        request.write({'state': 'approved', 'paid_at': False, 'closed_at': False, 'outcome_seen': False})
        self._event('refund_failed', reason, payment=payment.name or '', attempt=attempt.key)
        if payment:         # kreditnya terbuka lagi; pesan ulang supaya tidak diambil pengajuan lain
            try:
                with self.env.cr.savepoint():
                    request._reserve()
            except UserError as error:
                request._back_to_review('approval_withdrawn', str(error))
                return
        request._tell_staff(_('Pembayaran %s gagal, bayar lagi atau tarik kembali', request.name))

    # ------------------------------------------------------------------ mutasi bank
    def _sync_bank(self):
        """Tindak lanjut saat keadaannya menurut bank berubah: dicatat sekali, dan yang selisih menjadi pekerjaan."""
        labels, _ = dict(OUTCOMES), self.env._
        for request in self.sudo():
            attempt = request.disbursement_ids.filtered(lambda d: d.phase == 'process' and d.payment_id)
            if request.state == 'paying' and attempt and self._bank_parts(attempt.payment_id):
                line = self._bank_parts(attempt.payment_id).debit_move_id.move_id.statement_line_id[:1]
                reference = line.clickerp_bank_ref or line.payment_ref or line.move_id.name
                attempt.write({'phase': 'paid', 'bank_date': line.date, 'bank_reference': reference, 'reference_key': f'{compact(reference)}/{line.id}/{attempt.id}', 'shared': True})
                request._mark_paid(_('%s · dari mutasi bank', request._money(request.approved_amount)), date=str(line.date), journal=attempt.journal_id.code)
                continue
            now, before = request.outcome or '', request.outcome_seen or ''
            if now == before:
                continue
            request.write({'outcome_seen': now or False, 'closed_at': fields.Datetime.now() if now == 'done' else False})
            if now == 'done':
                request.activity_unlink([TODO])
                request._event('refund_matched', labels[now])
            elif now == 'mismatch':
                request._event('refund_mismatch', request.outcome_note)
                request._tell_staff(_('Selisih di %s: periksa mutasi banknya', request.name))
            elif before in ('done', 'mismatch'):
                request._event('refund_unmatched', _('Pencocokan dengan mutasi bank dibatalkan'))

    @api.model
    def _cron_watch(self):
        super()._cron_watch()
        now, _ = fields.Datetime.now(), self.env._
        for request in self.sudo().search([('state', 'in', ('paying', 'paid')), ('outcome', '!=', 'done')]):
            request._sync_bank()
            if request.reminded_at:
                continue
            if request.state == 'paying' and request.disbursement_ids[:1].started_at < now - timedelta(days=1):
                request.activity_schedule(TODO, fields.Date.context_today(self), user_id=request.payer_id.id, summary=_('%s belum dikonfirmasi: sudah dibayar atau gagal?', request.name))
                request.reminded_at = now
            elif request.outcome == 'waiting' and request.company_id.money_match_days and request.paid_at < now - timedelta(days=request.company_id.money_match_days):
                request._tell_staff(_('Mutasi keluar untuk %s belum ada', request.name))
                request.reminded_at = now

    # ------------------------------------------------------------------ pelanggan
    def _portal_received(self, received):
        """Pilihan pelanggan, bukan syarat: pengajuannya selesai menurut mutasi bank, dengan atau tanpa jawaban ini."""
        self.ensure_one()
        request = self.sudo()
        request._lock('paid')
        if received:
            request.received_at = fields.Datetime.now()
            request._event('refund_received', self.env._('Pelanggan menyatakan dananya sudah diterima'))
        else:
            request._event('refund_not_received', self.env._('Pelanggan menyatakan dananya belum diterima'))
            request._tell_staff(self.env._('Pelanggan belum menerima dana %s', request.name))

    # ------------------------------------------------------------------ paket bukti
    def _package(self):
        """[(lengkap, uraian)] untuk pemeriksa. Yang kurang tetap disebut."""
        self.ensure_one()
        _, request = self.env._, self.sudo()
        approval, payment = request._approval_requests()[:1], request._live_payment()
        received = self.env['clickerp.refund.contact']._bank_lines(request.payout_move_id) if request.payout_move_id else ()
        proof = request.evidence_ids.filtered(lambda e: e.kind == 'payment' and e.state != 'refused')
        parts = self._bank_parts(payment) if payment else ()
        paid = request.state == 'paid'
        return [
            (bool(request.verified_at), _('Pelanggan dipastikan: %s', _('kode verifikasi') if request.contact_id else request.manual_note or '-')),
            (bool(received), _('Uang masuk di mutasi bank')), (approval.state == 'approved', _('Persetujuan')),
            (paid, _('Pembayaran dibukukan dan melunasi sumbernya')), (paid and bool(proof or parts), _('Bukti bayar')),
            (request.outcome == 'done', _('Cocok dengan mutasi keluar') if request.outcome != 'mismatch' else _('Selisih: %s', request.outcome_note))]

    @api.depends('state', 'outcome', 'verified_at', 'evidence_ids.state')
    def _compute_package_html(self):
        for request in self:
            rows = Markup().join(Markup('<li><span class="%s fw-bold me-2">%s</span>%s</li>') % ('text-success' if done else 'text-warning', '✓' if done else '○', title) for done, title in request._package())
            request.package_html = Markup('<ul class="list-unstyled mb-0">%s</ul>') % rows

    def _report_events(self):
        return self.env['clickerp.money.event'].sudo().search([('res_model', '=', self._name), ('res_id', '=', self.id)], order='sequence')

    def action_print_package(self):
        self.ensure_one()
        self.check_access('read')
        return self.env.ref('clickerp_money_control.action_report_refund').report_action(self)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def button_draft(self):
        self.origin_payment_id._check_refund_locked()
        return super().button_draft()


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    refund_disbursement_ids = fields.One2many('clickerp.refund.disbursement', 'payment_id', 'Pengembalian Dana', readonly=True)

    def _check_refund_locked(self):
        live = self.sudo().refund_disbursement_ids.filtered(lambda d: d.phase != 'failed')
        if live:
            raise UserError(self.env._('Pembayaran ini milik %s. Bila gagal di bank, klik “Pembayaran Gagal” di pengajuannya, supaya uang dan persetujuannya ikut dibereskan.', ', '.join(live.request_id.mapped('name'))))

    def action_reject(self):
        self._check_refund_locked()
        return super().action_reject()

    def action_post(self):
        """Uang keluar ke pelanggan tanpa pengajuan: dibiarkan, dicatat, atau ditolak, menurut Pengaturan."""
        outside = self.filtered(lambda p: p.state in (False, 'draft') and p.payment_type == 'outbound' and p.partner_type == 'customer' and not p.sudo().refund_disbursement_ids)
        policy = {payment: payment.company_id.sudo().money_refund_policy for payment in outside}
        if any(rule == 'required' for rule in policy.values()):
            raise guide_error(self.env, self.env._('Pengembalian dana ke pelanggan dibayar lewat pengajuannya. Buka Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengajuan Pengembalian, lalu klik “Buatkan untuk Pelanggan”.'),
                              'clickerp_money_control.action_refund_request', self.env._('Buka Pengajuan Pengembalian'), operation='read')
        result = super().action_post()
        for payment, rule in policy.items():
            if rule == 'warn':
                payment._refund_outside(f'{payment.partner_id.name or "-"} · {formatLang(self.env, payment.amount, currency_obj=payment.currency_id)}')
        return result

    def _refund_outside(self, summary):
        self.env['clickerp.money.event']._record(self, 'outside_request', summary, amount=self.amount, currency=self.currency_id.name, date=str(self.date))


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def reconcile(self):
        """Kredit yang sedang dibayarkan kembali tidak bisa dipasang ke faktur lain di tengah jalan."""
        moves = self.filtered(lambda line: line.balance < 0).move_id
        if moves:
            busy = self.env['clickerp.refund.request'].sudo().search([('payout_move_id', 'in', moves.ids), ('state', '=', 'paying')])
            busy = busy.filtered(lambda request: request._live_payment().move_id not in self.move_id or not request._live_payment())
            if busy:
                raise UserError(self.env._('Uang ini sedang dibayarkan kembali di %s, jadi tidak bisa dipakai untuk yang lain.', ', '.join(busy.mapped('name'))))
        return super().reconcile()


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    def _refund(self, amount_to_refund=None):
        """Pengembalian langsung lewat gateway juga uang keluar ke pelanggan, jadi mengikuti pengaturan yang sama."""
        rule = self.company_id.sudo().money_refund_policy
        if rule == 'required':
            raise UserError(self.env._('Pengembalian dana wajib lewat pengajuan, jadi tidak bisa dikirim langsung dari transaksi gateway.'))
        refund = super()._refund(amount_to_refund)
        if rule == 'warn':
            self.env['clickerp.money.event']._record(self, 'outside_request', f'{self.partner_id.name or "-"} · {formatLang(self.env, amount_to_refund or self.amount, currency_obj=self.currency_id)}', company=self.company_id)
        return refund


class AccountBatchPayment(models.Model):
    _inherit = 'account.batch.payment'

    refund_waiting = fields.Integer('Pengembalian Belum Dikonfirmasi', compute='_compute_refund_waiting', compute_sudo=True)

    def _refund_attempts(self):
        return self.sudo().payment_ids.refund_disbursement_ids.filtered(lambda d: d.phase == 'process')

    @api.depends('payment_ids.refund_disbursement_ids.phase', 'state')
    def _compute_refund_waiting(self):
        for batch in self:
            batch.refund_waiting = len(batch._refund_attempts()) if batch.state != 'draft' else 0

    def action_refund_confirm(self):
        """Satu referensi dan satu bukti untuk semua pengembalian di berkas bank ini."""
        self.ensure_one()
        if not self.env.user.has_group(PAYER):
            raise AccessError(self.env._('Pembayaran pengembalian dikonfirmasi Pelaksana Bayar.'))
        self.check_access('read')
        attempts = self._refund_attempts()
        if self.state == 'draft' or not attempts:
            raise UserError(self.env._('Belum ada pengembalian yang menunggu konfirmasi. Validasi batch-nya dan unggah berkasnya ke bank dulu.'))
        return self.env['clickerp.refund.confirm'].create({'disbursement_ids': [(6, 0, attempts.ids)]})._open(self.env._('Konfirmasi %s', self.name))
