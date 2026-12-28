"""Pembayaran keluar yang mencapai batas disimpan sebagai draf sampai disetujui.

Penjaganya ada di dua tempat yang selalu dilewati uang keluar: status pembayaran dan posting jurnalnya. Jadi pembayaran dari tagihan, daftar,
impor, atau program lain diperiksa dengan aturan yang sama."""
from datetime import datetime, time

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.tools.misc import format_date, formatLang

from .entry import BY_HAND, HAND_METHODS, _called

COVERED = object()      # dikenali dari objeknya, jadi tidak bisa dikirim lewat context dari luar
FREE = object()
TODO = 'mail.mail_activity_data_todo'
PLAN = {'approval_line_ids', 'approval_move_ids', 'approval_open', 'approval_rate', 'approval_seal'}      # hanya diisi sistem
SETTLED = {'amount', 'partner_id', 'partner_bank_id', 'payment_type', 'currency_id', 'journal_id', 'date', 'move_id'}
OWN_JOURNAL = {'line_ids', 'write_off_line_vals', 'force_balance', 'move_id'}


class AccountPayment(models.Model):
    _name = 'account.payment'
    _inherit = ['account.payment', 'clickerp.approval.window']

    approval_line_ids = fields.Many2many('account.move.line', 'clickerp_payment_approval_line_rel', string='Tagihan yang Dibayar', copy=False, readonly=True,
                                         help='Dilunasi sendiri begitu pembayarannya dikonfirmasi.')
    approval_move_ids = fields.Many2many('account.move', 'clickerp_payment_approval_move_rel', copy=False, readonly=True)
    approval_open = fields.Monetary('Sisa Tagihan Saat Diajukan', currency_field='company_currency_id', copy=False, readonly=True)
    approval_rate = fields.Float(copy=False, readonly=True)
    approval_seal = fields.Char(copy=False, readonly=True)      # isi pembayaran gaji saat pay run-nya sudah disetujui
    approval_wait = fields.Char(compute='_compute_approval_status')

    # ------------------------------------------------------------------ kapan perlu persetujuan
    def _approval_applicable(self):
        """Uangnya belum tercatat keluar: status Dibayar baru dianggap sah bila jurnalnya sudah diposting."""
        return self.payment_type == 'outbound' and self.state not in ('canceled', 'rejected') and self.move_id.state != 'posted'

    def _approval_date(self):
        return self.date or super()._approval_date()

    def _approval_items(self):
        """Mengganti rekening tujuan atau tagihannya sesudah disetujui sama berbahayanya dengan menaikkan nilainya."""
        payee = ' '.join(filter(None, [self.partner_id.display_name, self.partner_bank_id.account_number]))
        return {self._payee_key(): payee or self.env._('tanpa penerima'),
                **{f'bill:{move.id}': move.name or '-' for move in self.sudo().approval_move_ids}}

    def _payee_key(self):
        """Nomornya ikut, karena rekening yang sama bisa diganti nomornya di kontak."""
        account = self.partner_bank_id
        return f'{self.partner_id.id}:{account.id or 0}:{account.sanitized_account_number or ""}'

    def _seal(self):
        return f'{self._payee_key()}:{self.currency_id.id}:{self.currency_id.round(self.amount)}'

    def _check_payee(self):
        """Rekening di berkas bank sama dengan yang dilihat penyetuju pembayarannya."""
        for payment in self.sudo():
            request_made = payment._approval_requests().filtered(lambda r: r.state == 'approved' and r.record_snapshot)[:1]
            seen = [key for key in (request_made.record_snapshot or {}).get('items') or {} if not key.startswith('bill:')]
            if seen and seen[0].split(':')[1:2] != ['0'] and payment._payee_key() not in seen:
                raise UserError(self.env._('Rekening tujuan %s berubah sejak disetujui. Kembalikan nomornya, atau batalkan pembayaran ini dan ajukan lagi.', payment.display_name))

    def _approval_required(self):
        return self.payment_type == 'outbound' and not self._approval_covered() and super()._approval_required()

    def _approval_covered(self):
        """Sudah disetujui lewat jalurnya sendiri, atau uangnya sudah telanjur keluar dan ini hanya mencatatnya."""
        self.ensure_one()
        payment = self.sudo()
        same = lambda amount, currency, partner: currency == payment.currency_id and payment.currency_id.compare_amounts(payment.amount, amount) <= 0 \
            and partner.commercial_partner_id == payment.partner_id.commercial_partner_id
        if self.env.context.get('payment_covered') is COVERED or (payment.approval_seal and payment.approval_seal == payment._seal()):
            return True
        if disbursement := payment.refund_disbursement_ids.filtered(lambda d: d.phase != 'failed')[:1]:
            return same(disbursement.request_id.approved_amount, disbursement.request_id.currency_id, disbursement.request_id.partner_id)
        if advance := payment.hcm_advance_id:
            others = advance.payment_ids.filtered(lambda p: p != payment and p.payment_type == 'outbound' and p.state not in ('draft', 'canceled', 'rejected'))
            return advance.state in ('approved', 'paid') and not others and same(advance.amount, advance.currency_id, advance.employee_id.work_contact_id)
        refund = payment.payment_transaction_id
        if refund:
            return refund.operation == 'refund' and refund.state == 'done' and refund.payment_id in (payment, payment.browse()) and same(abs(refund.amount), refund.currency_id, refund.partner_id)
        # Biaya yang dibayar kartu atau kas perusahaan: uangnya keluar saat belanja, dan biayanya sudah disetujui
        spent = payment.move_id.expense_ids
        return bool(spent) and all(expense.payment_mode == 'company_account' and expense.approval_state == 'approved' for expense in spent) \
            and payment.company_currency_id.compare_amounts(abs(payment.amount_company_currency_signed), sum(spent.mapped('total_amount'))) <= 0

    # ------------------------------------------------------------------ digabung dengan pembayaran lain ke penerima yang sama
    def _window_day(self):
        return datetime.combine(self.date or fields.Date.context_today(self), time())

    def _window_domain(self, start, end):
        """Tanggalnya diisi orang, jadi waktu pencatatannya ikut dihitung."""
        reach, made = (end - start) / 2, self.create_date or fields.Datetime.now()
        return [('payment_type', '=', 'outbound'), ('state', 'in', ('paid', 'reconciled')),
                '|', '&', ('date', '>=', start.date()), ('date', '<=', end.date()), '&', ('create_date', '>=', made - reach), ('create_date', '<=', made + reach)]

    def _window_partner_domain(self):
        return super()._window_partner_domain() if self.partner_id else [('partner_id', '=', False)]

    def _approval_nearby(self, gate):
        """Yang sudah disetujui lewat jalurnya sendiri atau lewat batch tidak dihitung lagi."""
        def seen(payment):
            batch = payment.batch_payment_id
            return payment._approval_covered() or bool(batch and batch._approval_gate() and batch._approval_state() == 'approved')
        return super()._approval_nearby(gate).filtered(lambda payment: not seen(payment))

    def _window_text(self, days, total, limit, names):
        return self.env._('Digabung dengan pembayaran lain ke penerima yang sama dalam %(d)s hari, nilainya %(t)s dan mencapai batas %(m)s: %(n)s.', d=days, t=total, m=limit, n=names)

    # ------------------------------------------------------------------ yang masuk batch disetujui bersama batch-nya
    def _approval_batch(self):
        batch = self.sudo().batch_payment_id
        return batch if batch.batch_type == 'outbound' and batch._approval_gate() and batch._approval_required() else batch.browse()

    def _approval_state(self):
        batch = self._approval_batch()
        return batch._approval_state() if batch else super()._approval_state()

    def _approval_changes(self):
        batch = self._approval_batch()
        return batch._approval_changes() if batch else super()._approval_changes()

    def action_request_approval(self):
        self.ensure_one()
        batch = self._approval_batch()
        return batch.with_env(self.env).action_request_approval() if batch else super().action_request_approval()

    def action_view_approval(self):
        self.ensure_one()
        batch = self._approval_batch()
        return batch.with_env(self.env).action_view_approval() if batch else super().action_view_approval()

    @api.depends_context('uid')
    def _compute_approval_status(self):
        super()._compute_approval_status()
        for payment in self:
            wait, where = False, ''
            if payment.approval_needed and payment.approval_status in ('pending', 'approved'):
                batch = payment._approval_batch()
                where = self.env._(' lewat batch %s', batch.name) if batch else ''
                wait = self.env._('Menunggu persetujuan%s. Jangan ditransfer dulu.', where) if payment.approval_status == 'pending' \
                    else self.env._('Sudah disetujui%s. Lakukan transfernya, lalu klik “Konfirmasi”.', where) if not batch \
                    else self.env._('Sudah disetujui%s. Klik “Validasi” di batch-nya.', where)
            payment.approval_wait = wait

    # ------------------------------------------------------------------ penjaga
    def _check_may_leave(self):
        """Dipanggil tepat sebelum uangnya dicatat keluar."""
        leaving = self.filtered(lambda payment: payment._approval_applicable())
        leaving._approval_check()
        for payment in leaving.sudo().filtered('approval_move_ids'):
            bills, lines = payment.approval_move_ids, payment.approval_line_ids
            names = ', '.join(bills.mapped(lambda bill: bill.name or bill.display_name))
            if any(bill.state != 'posted' for bill in bills) or lines.move_id != bills:
                raise UserError(self.env._('Tagihan %s diubah atau dikembalikan ke draf sejak pembayaran ini dibuat. Konfirmasi dulu tagihannya, lalu batalkan pembayaran ini dan bayar lagi.', names))
            if payment.company_currency_id.compare_amounts(abs(sum(lines.mapped('amount_residual'))), payment.approval_open) < 0:
                raise UserError(self.env._('Sisa tagihan %(bills)s berkurang sejak pembayaran ini dibuat, mungkin sudah dibayar lewat jalan lain. '
                                           'Batalkan pembayaran ini, lalu bayar lagi sesuai sisanya.', bills=names))

    def _controlled(self):
        """Persetujuan pembayaran, batch, atau jurnal manual sedang menyala untuk perusahaan ini."""
        gates = self.env['clickerp.approval.gate'].sudo().search([('active', '=', True), ('model_id.model', 'in', ('account.payment', 'account.batch.payment', 'account.move'))])
        gates = gates.filtered(lambda gate: gate.model_id.model != 'account.move' or gate.scope == 'entry')
        companies = gates.company_id
        return self if gates.filtered(lambda gate: not gate.company_id) else self.filtered(lambda payment: payment.company_id.sudo().parent_ids & companies)

    def _check_journal(self, move):
        """Jurnalnya harus memindahkan uang sebesar dan searah yang tertulis di pembayaran, karena itulah yang disetujui."""
        self.ensure_one()
        if not self._controlled():
            return
        payment = self.sudo()
        liquid = payment._seek_for_lines()[0]
        moved = sum(liquid.mapped('amount_currency'))
        expected = payment.amount if payment.payment_type == 'inbound' else -payment.amount
        if liquid.currency_id - payment.currency_id or payment.currency_id.compare_amounts(moved, expected):
            raise UserError(self.env._('Jurnal pembayaran %s tidak sama dengan nilai pembayarannya. Ubah nilainya di pembayaran, bukan di jurnalnya. Bila jurnalnya sudah telanjur diubah, batalkan pembayaran ini dan buat lagi.', payment.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            if any(PLAN & set(vals) for vals in vals_list):
                raise AccessError(self.env._('Tagihan yang dibayar diisi lewat tombol “Bayar” di tagihannya.'))
            if any(vals.get('move_id') for vals in vals_list):
                raise AccessError(self.env._('Jurnal pembayaran dibuat sistem, jadi tidak bisa ditautkan sendiri.'))
            if self.env['clickerp.approval.gate'].sudo().search_count([('active', '=', True), ('model_id.model', 'in', ('account.payment', 'account.batch.payment'))], limit=1):
                vals_list = [{**vals, 'state': 'draft'} if vals.get('state') not in (None, False, 'draft') and vals.get('payment_type') == 'outbound' else vals for vals in vals_list]
        typed = [bool(OWN_JOURNAL & {key for key, value in vals.items() if value}) for vals in vals_list]
        payments = super().create(vals_list)
        if any(typed) and self._journal_from_outside():
            for payment, own in zip(payments, typed):
                if own:
                    payment.move_id._mark_by_hand()
        return payments

    def _journal_from_outside(self):
        """Isi jurnalnya dikirim langsung ke pembayaran, bukan disusun jendela pembayaran atau fitur lain."""
        if not request:
            return self.env.context.get('entry_by_hand') is BY_HAND
        model, method, _payload = _called()
        return model == self._name and method in HAND_METHODS

    def write(self, vals):
        if not self.env.su and PLAN & set(vals):
            raise AccessError(self.env._('Tagihan yang dibayar diisi lewat tombol “Bayar” di tagihannya.'))
        own_move = vals.get('move_id') and self.env['account.move'].sudo().browse(vals['move_id'])
        if own_move and not self.env.su and own_move.origin_payment_id != self:
            raise AccessError(self.env._('Jurnal pembayaran dibuat sistem, jadi tidak bisa ditautkan sendiri.'))
        if own_move and set(vals) == {'move_id', 'state'} and own_move.state == 'draft' and own_move.origin_payment_id == self:
            return super().write(vals)      # inti baru menyiapkan jurnalnya; penjaganya bekerja saat jurnal itu diposting
        if SETTLED & set(vals) and self.env.context.get('payment_free') is not FREE:
            self._check_not_settled(vals)
        going = self.browse()
        if vals.get('state') in ('paid', 'reconciled'):
            going = self.filtered(lambda payment: payment._approval_applicable())
        if going:
            rest = {key: value for key, value in vals.items() if key != 'state'}
            if rest:        # nilai yang dikirim bersamaan ikut diperiksa
                self.write(rest)
                vals = {'state': vals['state']}
            going._check_may_leave()
        res = super().write(vals)
        if going:
            going._after_leaving()
        return res

    def _check_not_settled(self, vals):
        """Nilai, penerima, dan rekening pembayaran yang sudah tercatat keluar tidak berubah: berkas bank dibuat dari sini."""
        settled = self.filtered(lambda payment: payment.payment_type == 'outbound' and payment.state in ('paid', 'reconciled') and payment.move_id.state == 'posted')._controlled()
        for payment in settled:
            for name in SETTLED & set(vals):
                field = payment._fields[name]
                if field.convert_to_cache(vals[name], payment) != field.convert_to_cache(payment[name], payment):
                    raise UserError(self.env._('Pembayaran %s sudah tercatat keluar. Kembalikan ke draf dulu bila nilai, penerima, atau rekeningnya salah.', payment.display_name))

    def _after_leaving(self):
        """Tagihannya dilunasi, dan permintaan atau pengingat yang masih terbuka ditutup."""
        for payment in self.filtered(lambda p: p.state in ('paid', 'reconciled') and p.move_id.state != 'draft'):
            lines, rate = payment.sudo().approval_line_ids.with_env(self.env), payment.approval_rate
            if lines:
                payment.sudo().write({'approval_line_ids': [(5,)], 'approval_move_ids': [(5,)], 'approval_open': 0, 'approval_rate': 0})
                self.env['account.payment.register']._reconcile_payments([{'payment': payment, 'to_reconcile': lines, **({'rate': rate} if rate else {})}])
            waiting = payment._approval_requests()[:1]
            if waiting.state in ('new', 'pending'):
                waiting._supersede(self.env._('Pembayarannya sudah disetujui lewat batch.'))
            payment.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO) and a.summary == self._approved_summary()).unlink()

    # ------------------------------------------------------------------ mengajukan
    def _hold_for_approval(self, lines, rate=0.0):
        """Simpan sebagai draf beserta tagihan yang akan dilunasi."""
        self.ensure_one()
        drafts = lines.move_id.filtered(lambda move: move.state != 'posted')
        if drafts:
            raise UserError(self.env._('Pembayaran senilai ini perlu disetujui, jadi tagihannya dikonfirmasi dulu: %s.', ', '.join(drafts.mapped('display_name'))))
        if self.state != 'draft':
            self.state = 'draft'    # selisih bayar membuat jurnalnya lebih dulu, tetapi belum diposting
        self.sudo().write({'approval_line_ids': [(6, 0, lines.ids)], 'approval_move_ids': [(6, 0, lines.move_id.ids)], 'approval_open': abs(sum(lines.mapped('amount_residual'))), 'approval_rate': rate})
        lines.move_id.matched_payment_ids = [(4, self.id)]

    def _send_for_approval(self):
        """Beberapa pembayaran sekaligus dari rekening yang sama menjadi satu batch, supaya penyetuju memutuskan sekali."""
        Batch = self.env['account.batch.payment']
        for group in self.grouped(lambda p: (p.journal_id, p.currency_id, p.payment_method_line_id)).values():
            first = group[0]
            if len(group) > 1 and first.journal_id.type == 'bank' and Batch.has_access('create'):
                with_file = bool(first.journal_id.bank_account_id) and all(p.partner_bank_id.account_number for p in group)
                batch = Batch.new({'batch_type': 'outbound', 'journal_id': first.journal_id.id})
                if batch._approval_gate():
                    batch = Batch.create({'batch_type': 'outbound', 'journal_id': first.journal_id.id, 'payment_method_line_id': first.payment_method_line_id.id,
                                          'payment_ids': [(6, 0, group.ids)], **({} if with_file else {'export_format': False})})
                    if batch._approval_required():
                        batch.action_request_approval()
                        continue
                    group.batch_payment_id = False
                    batch.unlink()
            for payment in group:
                payment.action_request_approval()

    def _approval_send(self, gate, content, amount, reason=False):
        """Penyetuju melihat dibayar dari mana, ke siapa, dan untuk tagihan apa tanpa perlu akses pembukuan."""
        self.ensure_one()
        payment, _ = self.sudo(), self.env._
        account = payment.partner_bank_id
        rows = [(_('Dibayar dari'), payment.journal_id.display_name), (_('Penerima'), payment.partner_id.display_name or '-'),
                (_('Rekening tujuan'), ' · '.join(filter(None, [account.account_number, account.bank_name, account.holder_name])) or _('belum diisi')), (_('Keterangan'), payment.memo or '-')]
        for move in payment.approval_line_ids.move_id:
            lines = payment.approval_line_ids.filtered(lambda line: line.move_id == move)
            due = min(filter(None, lines.mapped('date_maturity')), default=False)
            rows.append((move.name, _('%(ref)s, sisa %(left)s, jatuh tempo %(due)s', ref=move.ref or '-', left=formatLang(self.env, abs(sum(lines.mapped('amount_residual_currency'))), currency_obj=lines[:1].currency_id),
                                      due=format_date(self.env, due) if due else '-')))
        for line in payment.move_id and payment._seek_for_lines()[2]:       # selisih yang dihapus
            rows.append((_('Selisih ke %s', line.account_id.display_name), formatLang(self.env, abs(line.balance), currency_obj=payment.company_currency_id)))
        sent = super()._approval_send(gate, content, amount, self._approval_details(reason, rows))
        if sent.category_id.has_partner != 'no':
            sent.sudo().partner_id = payment.partner_id
        return sent

    def _approval_title(self):
        payment = self.sudo()
        return self.env._('Pembayaran ke %(who)s, %(amount)s', who=payment.partner_id.display_name or '-', amount=formatLang(self.env, payment.amount, currency_obj=payment.currency_id))

    def _approved_summary(self):
        return self.env._('Sudah disetujui: transfer, lalu Konfirmasi')

    def _clickerp_on_approval(self, sent, state):
        result = super()._clickerp_on_approval(sent, state)
        if state == 'approved':
            self.sudo().activity_schedule(TODO, user_id=sent.request_owner_id.id, summary=self._approved_summary())
        return result

    # ------------------------------------------------------------------ batch
    def _can_join_batch(self):
        """Draf yang menunggu persetujuan boleh masuk batch: persetujuan batch-nya berlaku untuk semua isinya."""
        return super()._can_join_batch() or (self.state == 'draft' and self.payment_type == 'outbound' and bool(self._approval_gate()))
