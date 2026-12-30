"""Hapus Piutang: sisa faktur yang tidak akan dibayar menjadi beban, setelah disetujui.

Jurnalnya melunasi fakturnya, tetapi bukan pembayaran. Karena itu status pembayarannya "Dibalik", bukan "Lunas": semua yang membaca faktur lunas (komisi,
Laporan Penjualan, kebiasaan bayar, uang yang bisa dikembalikan) tidak pernah mengiranya uang masuk. Yang ternyata dibayar juga dipulihkan dulu, sehingga
pembayarannya melunasi faktur seperti biasa.

Yang dihapus adalah nilai buku sisa tagihannya, jadi faktur mata uang asing tidak menimbulkan selisih kurs. PPN Keluaran sengaja tidak disentuh."""
from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.misc import format_date, formatLang

from odoo.addons.clickerp_guide.navigation import guide_error, settings_error

DEBT = 'clickerp.bad.debt'
ASKERS = 'account.group_account_user'
DECIDER = 'account.group_account_manager'
CATEGORY = 'clickerp_account_followup.approval_category_bad_debt'
WRITABLE = {'move_id', 'reason', 'note', 'attachment_ids'}
NAMES = ('piutang tak tertagih', 'piutang tidak tertagih', 'piutang ragu', 'bad debt')


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_bad_debt_account_id = fields.Many2one('account.account', 'Akun Beban Piutang Tak Tertagih')

    def _clickerp_bad_debt_account(self):
        """Akun pilihan perusahaan. Bila belum dipilih: satu-satunya akun beban yang namanya memang itu. Tidak pernah membuat akun."""
        self.ensure_one()
        if self.clickerp_bad_debt_account_id:
            return self.clickerp_bad_debt_account_id
        found = self.env['account.account'].sudo().with_context(lang='id_ID').search(Domain.AND([
            [('company_ids', 'parent_of', self.id), ('account_type', 'in', ('expense', 'expense_other'))], Domain.OR([[('name', 'ilike', name)] for name in NAMES])]), limit=2)
        return found if len(found) == 1 else found.browse()


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_bad_debt_account_id = fields.Many2one(related='company_id.clickerp_bad_debt_account_id', readonly=False, domain="[('account_type', 'in', ('expense', 'expense_other'))]")


class BadDebt(models.Model):
    _name = 'clickerp.bad.debt'
    _description = 'Penghapusan Piutang'
    _inherit = ['mail.thread', 'clickerp.approval.mixin']
    _order = 'id desc'
    _mail_post_access = 'read'      # isinya tidak diubah siapa pun, tetapi pengajuannya tercatat atas nama orangnya

    move_id = fields.Many2one('account.move', 'Faktur', required=True, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='move_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='move_id.currency_id')
    partner_id = fields.Many2one(related='move_id.commercial_partner_id', string='Pelanggan', store=True)
    amount = fields.Monetary('Dihapus', readonly=True)
    reason = fields.Selection([('gone', 'Pelanggan tutup atau tidak ditemukan'), ('bankrupt', 'Pailit atau dalam PKPU'), ('dispute', 'Sengketa yang tidak dapat ditagih'),
                               ('cost', 'Biaya menagih lebih besar dari nilainya'), ('other', 'Lainnya')], 'Alasan', required=True)
    note = fields.Text('Penjelasan')
    attachment_ids = fields.Many2many('ir.attachment', string='Bukti')
    state = fields.Selection([('new', 'Baru'), ('waiting', 'Menunggu Persetujuan'), ('posted', 'Dihapus'), ('refused', 'Ditolak'), ('canceled', 'Dibatalkan'), ('restored', 'Dipulihkan')],
                             'Status', default='new', required=True, readonly=True, copy=False)
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False)
    self_decided = fields.Boolean('Diputuskan Pengajunya Sendiri', readonly=True, copy=False)
    entry_id = fields.Many2one('account.move', 'Jurnal Penghapusan', readonly=True, copy=False, ondelete='restrict')
    restore_id = fields.Many2one('account.move', 'Jurnal Pemulihan', readonly=True, copy=False, ondelete='restrict')

    # Satu faktur hanya punya satu penghapusan yang berjalan, juga bila dua orang mengajukannya bersamaan.
    _one_active = models.UniqueIndex("(move_id) WHERE state IN ('waiting', 'posted')", 'Penghapusan piutang untuk faktur ini sudah diajukan.')

    @api.depends('move_id')
    def _compute_display_name(self):
        for debt in self:
            debt.display_name = self.env._('Penghapusan piutang %s', debt.sudo().move_id.name or '')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.keys() - WRITABLE for vals in vals_list):
            raise AccessError(self.env._('Status dan jurnal penghapusan piutang hanya diisi sistem setelah disetujui.'))
        return super().create(vals_list)

    def write(self, vals):
        """Pengajuan yang belum terkirim (mis. buktinya kurang) masih bisa dilengkapi pembuatnya."""
        if not self.env.su and vals.keys() - WRITABLE:
            raise AccessError(self.env._('Status dan jurnal penghapusan piutang hanya diisi sistem setelah disetujui.'))
        return super().write(vals)

    @api.autovacuum
    def _gc_unsent(self):
        """Jendela yang ditutup sebelum pengajuannya terkirim meninggalkan baris kosong."""
        self.sudo().search([('state', '=', 'new'), ('create_date', '<', fields.Datetime.now() - timedelta(days=1))]).unlink()

    # ------------------------------------------------------------------ mengajukan
    def action_submit(self):
        self.ensure_one()
        _, debt, move = self.env._, self.sudo(), self.move_id
        if not self.env.user.has_group(ASKERS):
            raise AccessError(_('Penghapusan piutang diajukan Akuntan atau Manajer Keuangan.'))
        if self.state != 'new':
            raise UserError(_('Pengajuan ini sudah dikirim.'))
        move._check_bad_debt()
        if self.reason == 'other' and not (self.note or '').strip():
            raise UserError(_('Tulis penjelasannya, karena alasannya “Lainnya”.'))
        if not move.company_id.sudo()._clickerp_bad_debt_account():
            raise settings_error(self.env, _('Akun beban untuk piutang tak tertagih belum dipilih. Pilih sekali di Pengaturan ▸ Penagihan ▸ Piutang Tak Tertagih.'),
                                 'account', 'clickerp_bad_debt', _('Buka Pengaturan'))
        debt.attachment_ids.write({'res_model': DEBT, 'res_id': self.id})
        debt.flush_model(['state'])      # yang lama sudah bukan "menunggu" di database sebelum yang ini menjadi satu-satunya
        debt.write({'state': 'waiting', 'amount': move.amount_residual})
        self.with_company(move.company_id).action_request_approval()
        request = debt._approval_requests()[:1]
        debt.approval_request_id = request
        request.write({'reason': debt._decision_table(), 'partner_id': debt.partner_id.id})
        debt.self_decided = request.approver_ids.user_id == self.env.user
        names = ', '.join(request.approver_ids.user_id.mapped('name'))
        if debt.self_decided:
            for record in (debt, request):
                record.message_post(body=_('%s memutuskan pengajuannya sendiri karena belum ada penyetuju dan tidak punya atasan yang bisa memutuskan.', names))
        move.sudo().message_post(body=_('Penghapusan piutang %(amount)s diajukan: %(why)s. Menunggu keputusan %(who)s.', amount=debt._money(debt.amount), why=debt._why(), who=names))
        return {'type': 'ir.actions.act_window_close'}

    def _money(self, amount):
        return formatLang(self.env, amount, currency_obj=self.currency_id)

    def _why(self):
        return ': '.join(filter(None, [dict(self._fields['reason']._description_selection(self.env))[self.reason], self.note]))

    def _decision_table(self):
        """Semua yang perlu dilihat penyetuju, di permintaannya sendiri: ia belum tentu punya hak membuka fakturnya."""
        self.ensure_one()
        _, move = self.env._, self.move_id
        rows = [(_('Pelanggan'), self.partner_id.display_name), (_('Faktur'), move.name), (_('Jatuh tempo'), _('%(day)s, lewat %(count)s hari', day=format_date(self.env, move.invoice_date_due),
                                                                                                         count=(fields.Date.context_today(self) - move.invoice_date_due).days)),
                (_('Nilai faktur'), self._money(move.amount_total)), (_('Yang akan dihapus'), self._money(self.amount)), (_('Alasan'), self._why()),
                (_('Dibukukan ke'), move.company_id._clickerp_bad_debt_account().display_name),
                (_('Pajak'), _('PPN Keluaran fakturnya tidak dibalik. Perlakuan PPN dan biaya fiskalnya perlu dipastikan ke konsultan pajak.'))]
        return Markup('<table class="table table-sm mb-0"><tbody>%s</tbody></table>') % Markup().join(
            Markup('<tr><th class="pe-3 align-top text-nowrap">%s</th><td style="white-space: pre-line">%s</td></tr>') % row for row in rows)

    # ------------------------------------------------------------------ mesin persetujuan
    def _approval_gate(self):
        """Selalu lewat persetujuan, berapa pun nilainya. Penyetujunya diatur di kategori “Penghapusan Piutang”."""
        Gate = self.env['clickerp.approval.gate'].sudo()
        return Gate.new({'category_id': self.env.ref(CATEGORY).id, 'amount_field': 'amount', 'min_amount': 0.0}) if self.state == 'waiting' else Gate

    def _approval_applicable(self):
        return self.state == 'waiting'

    def _approval_parts(self, gate):
        return [(self.move_id.amount_residual, self.currency_id)]

    def _approver_rows(self, owner, applicants):
        """Penyetuju kategorinya; bila kosong, atasan pengajunya. Manajer Keuangan tanpa atasan memutuskan sendiri, dan itu ditandai."""
        self.ensure_one()
        category, company = self.env.ref(CATEGORY).sudo(), self.company_id
        rows = category._approvers_for(owner, applicants, company)
        if not rows:
            decider = category._superiors(owner, company)[:1] or (owner if owner.has_group(DECIDER) else owner.browse())
            rows = [{'user_id': decider.id, 'required': True, 'sequence': 0}] if decider else []
        if not rows:
            raise guide_error(self.env, self.env._('Penyetuju penghapusan piutang belum ada. Isi penyetuju kategori “%s” di Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan.', category.name),
                              'clickerp_approvals.action_category', self.env._('Buka Kategori Persetujuan'), res_id=category.id)
        return rows

    def _clickerp_on_approval(self, request, state):
        debt, _ = self.sudo(), self.env._
        if debt.state != 'waiting' or request.sudo() != debt.approval_request_id:
            return
        move = debt.move_id
        if state != 'approved':
            debt.state = 'refused'
            move.message_post(body=_('Penghapusan piutang ditolak: %s', request.refuse_reason or '-'))
            return
        if move.state != 'posted' or move.currency_id.is_zero(move.amount_residual):
            debt.state = 'canceled'
            move.message_post(body=_('Penghapusan piutang tidak dijalankan karena fakturnya sudah tidak bersisa.'))
            return
        super()._clickerp_on_approval(request, state)      # menolak bila sisanya naik sejak diajukan
        debt._book()

    # ------------------------------------------------------------------ membukukan
    def _book(self):
        """Sisa tagihannya menjadi beban. Kredit per baris jatuh tempo memakai nilai bukunya, jadi kurs hari ini tidak berpengaruh."""
        self.ensure_one()
        _, move, company = self.env._, self.move_id, self.company_id
        lines = move.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled)
        account = company._clickerp_bad_debt_account()
        journal = self.env['account.journal'].search([('type', '=', 'general'), ('company_id', 'parent_of', company.id),
                                                      ('id', 'not in', (company.currency_exchange_journal_id | company.tax_cash_basis_journal_id).ids)], limit=1)
        if not account or not journal:
            raise settings_error(self.env, _('Akun beban piutang tak tertagih atau jurnal umumnya belum tersedia. Lengkapi di Pengaturan ▸ Penagihan ▸ Piutang Tak Tertagih, lalu setujui lagi.'),
                                 'account', 'clickerp_bad_debt', _('Buka Pengaturan'))
        label, partner = _('Penghapusan piutang %(invoice)s %(customer)s', invoice=move.name, customer=self.partner_id.name), self.partner_id
        foreign, booked = sum(lines.mapped('amount_residual_currency')), sum(lines.mapped('amount_residual'))
        self.amount = move.amount_residual
        entry = self.env['account.move'].with_company(company).create({
            'move_type': 'entry', 'journal_id': journal.id, 'date': fields.Date.context_today(self), 'ref': label, 'partner_id': partner.id, 'bad_debt_origin_id': self.id,
            'line_ids': [Command.create({'account_id': account.id, 'name': label, 'partner_id': partner.id, 'currency_id': move.currency_id.id, 'amount_currency': foreign, 'balance': booked}),
                         *(Command.create({'account_id': line.account_id.id, 'name': label, 'partner_id': partner.id, 'currency_id': line.currency_id.id,
                                           'amount_currency': -line.amount_residual_currency, 'balance': -line.amount_residual}) for line in lines)]})
        entry._post(soft=False)
        self.write({'entry_id': entry.id, 'state': 'posted'})
        for receivable in lines.account_id:
            (lines | entry.line_ids).filtered(lambda l, receivable=receivable: l.account_id == receivable).reconcile()
        if not move.currency_id.is_zero(move.amount_residual):
            raise UserError(_('Sisa %s tidak habis setelah dihapus, jadi tidak ada yang dibukukan. Hubungi administrator.', move.name))
        move.message_post(body=_('Piutang %(amount)s dihapus dengan jurnal %(entry)s.', amount=self._money(self.amount), entry=entry._get_html_link()))
        entry.message_post(body=_('Menghapus sisa piutang %s.', move._get_html_link()))

    def action_restore(self):
        """Ternyata dibayar juga: balik jurnalnya, sehingga fakturnya terbuka lagi dan pembayarannya dicocokkan seperti biasa."""
        self.ensure_one()
        _, debt = self.env._, self.sudo()
        if not self.env.user.has_group(ASKERS):
            raise AccessError(_('Piutang yang dihapus dipulihkan Akuntan atau Manajer Keuangan.'))
        if debt.state != 'posted':
            raise UserError(_('Piutang ini tidak sedang dihapus. Muat ulang halamannya.'))
        entry = debt.entry_id.with_context(clickerp_bad_debt=True)
        reversal = entry._reverse_moves([{'date': fields.Date.context_today(self), 'ref': _('Pemulihan piutang %(invoice)s %(customer)s', invoice=debt.move_id.name, customer=debt.partner_id.name)}], cancel=True)
        debt.write({'state': 'restored', 'restore_id': reversal.id})
        debt.move_id.message_post(body=_('Piutang yang dihapus dipulihkan dengan jurnal %s. Fakturnya kembali harus dibayar.', reversal._get_html_link()))
        return True

    def action_open_entry(self):
        self.ensure_one()
        return self.entry_id._clickerp_open()

    def action_open_invoice(self):
        self.ensure_one()
        return self.move_id._clickerp_open()

    def _clickerp_open_form(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': DEBT, 'res_id': self.id, 'views': [(False, 'form')]}


class AccountMove(models.Model):
    _inherit = 'account.move'

    bad_debt_ids = fields.One2many('clickerp.bad.debt', 'move_id', 'Penghapusan Piutang', groups='account.group_account_readonly,account.group_account_invoice')
    bad_debt_origin_id = fields.Many2one('clickerp.bad.debt', 'Menghapus Piutang', readonly=True, copy=False, index='btree_not_null', groups='account.group_account_readonly,account.group_account_invoice')
    bad_debt_id = fields.Many2one('clickerp.bad.debt', compute='_compute_bad_debt', compute_sudo=True)
    bad_debt_state = fields.Selection([('waiting', 'Menunggu Persetujuan'), ('posted', 'Dihapus')], compute='_compute_bad_debt', compute_sudo=True)
    bad_debt_note = fields.Char(compute='_compute_bad_debt', compute_sudo=True)
    bad_debt_ok = fields.Boolean(compute='_compute_bad_debt', compute_sudo=True)
    status_in_payment = fields.Selection(selection_add=[('written_off', 'Piutang dihapus')], ondelete={'written_off': 'set null'})

    @api.depends('bad_debt_ids.state', 'state', 'payment_state', 'invoice_date_due')
    def _compute_bad_debt(self):
        _ = self.env._
        for move in self:
            debt = move.bad_debt_ids.filtered(lambda d: d.state in ('waiting', 'posted'))[:1]
            move.bad_debt_id, move.bad_debt_state = debt, debt.state or False
            move.bad_debt_ok = not debt and not move._bad_debt_problem()
            move.bad_debt_note = False
            if debt.state == 'waiting':
                move.bad_debt_note = _('Penghapusan piutang %(amount)s menunggu keputusan %(who)s.', amount=debt._money(debt.amount),
                                       who=', '.join(debt.approval_request_id.approver_ids.filtered(lambda a: a.status in ('new', 'pending')).user_id.mapped('name')) or '-')
            elif debt:
                move.bad_debt_note = _('Piutang %(amount)s dihapus pada %(day)s. Uangnya tidak pernah diterima. Ternyata dibayar juga? Klik “Pulihkan”, lalu catat pembayarannya.',
                                       amount=debt._money(debt.amount), day=format_date(self.env, debt.entry_id.date))

    def _bad_debt_problem(self):
        """Mengapa faktur ini tidak bisa dihapus piutangnya; kosong bila bisa."""
        self.ensure_one()
        _ = self.env._
        if self.move_type != 'out_invoice' or self.state != 'posted' or self.payment_state not in ('not_paid', 'partial'):
            return _('Yang bisa dihapus hanya faktur pelanggan yang masih bersisa.')
        if not self.invoice_date_due or self.invoice_date_due >= fields.Date.context_today(self):
            return _('%s belum lewat jatuh tempo, jadi piutangnya belum bisa dihapus.', self.name)
        return False

    def _check_bad_debt(self):
        self.ensure_one()
        problem = self._bad_debt_problem()
        if problem:
            raise UserError(problem)
        if self.bad_debt_id:
            raise UserError(self.env._('Penghapusan piutang %s sudah diajukan dan menunggu keputusan.', self.name))

    def _clickerp_written_off(self):
        """Bagian faktur yang dilunasi jurnal penghapusan, dalam mata uang fakturnya. Bukan uang yang diterima."""
        self.ensure_one()
        return sum(self.sudo().line_ids.matched_credit_ids.filtered(lambda p: p.credit_move_id.move_id.bad_debt_origin_id).mapped('debit_amount_currency'))

    def _compute_payment_state(self):
        super()._compute_payment_state()
        settled = self.filtered(lambda m: m.id and m.move_type == 'out_invoice' and m.payment_state in ('paid', 'in_payment'))
        if settled:
            partials = self.env['account.partial.reconcile'].sudo().search([('debit_move_id.move_id', 'in', settled.ids), ('credit_move_id.move_id.bad_debt_origin_id', '!=', False)])
            settled.filtered(lambda m: m in partials.debit_move_id.move_id).payment_state = 'reversed'

    @api.depends('bad_debt_ids.state')
    def _compute_status_in_payment(self):
        super()._compute_status_in_payment()
        for move in self:
            if move.payment_state == 'reversed' and move.bad_debt_state == 'posted':
                move.status_in_payment = 'written_off'

    # ------------------------------------------------------------------ tombol
    def action_clickerp_bad_debt(self):
        self.ensure_one()
        if not self.env.user.has_group(ASKERS):
            raise AccessError(self.env._('Penghapusan piutang diajukan Akuntan atau Manajer Keuangan.'))
        self._check_bad_debt()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Hapus Piutang %s', self.name), 'res_model': DEBT, 'views': [(self.env.ref('clickerp_account_followup.view_bad_debt_ask').id, 'form')],
                'target': 'new', 'context': {'default_move_id': self.id}}

    def action_clickerp_bad_debt_restore(self):
        self.ensure_one()
        if not self.bad_debt_id:
            raise UserError(self.env._('Piutang ini tidak sedang dihapus. Muat ulang halamannya.'))
        return self.bad_debt_id.action_restore()

    def action_clickerp_bad_debt_open(self):
        """Dari faktur: pengajuannya. Dari jurnalnya: fakturnya."""
        self.ensure_one()
        origin = self.bad_debt_origin_id
        return origin.move_id._clickerp_open() if origin else self.bad_debt_id._clickerp_open_form()

    def _clickerp_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.id, 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ jurnalnya hanya dibatalkan lewat Pulihkan
    def _check_bad_debt_entry(self):
        if not self.env.context.get('clickerp_bad_debt') and self.sudo().bad_debt_origin_id.filtered(lambda d: d.state == 'posted'):
            raise UserError(self.env._('Jurnal ini menghapus piutang yang sudah disetujui. Buka fakturnya, lalu klik “Pulihkan”.'))

    def button_draft(self):
        self._check_bad_debt_entry()
        return super().button_draft()

    def button_cancel(self):
        self._check_bad_debt_entry()
        return super().button_cancel()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        self._check_bad_debt_entry()
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)


class AccountPartialReconcile(models.Model):
    _inherit = 'account.partial.reconcile'

    def unlink(self):
        self.sudo().credit_move_id.move_id._check_bad_debt_entry()
        return super().unlink()


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _bad_debts(self):
        """{permintaan: penghapusan} untuk permintaan yang berasal dari Hapus Piutang."""
        return {rec: rec._linked_record() for rec in self.sudo() if rec.res_model == DEBT and rec._linked_record() is not None}

    def _category_approvers(self):
        debt = next(iter(self._bad_debts().values()), None)
        return debt._approver_rows(self.request_owner_id, self._applicants()) if debt is not None else super()._category_approvers()

    def action_force_approve(self):
        if self._bad_debts():
            raise UserError(self.env._('Penghapusan piutang tidak bisa disetujui paksa. Penyetujunya memutuskan sendiri.'))
        return super().action_force_approve()

    def action_withdraw(self):
        if any(rec.state == 'refused' for rec in self._bad_debts()):
            raise UserError(self.env._('Penolakannya sudah berlaku. Ajukan lagi dari fakturnya dengan “Hapus Piutang”.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._bad_debts():
            raise UserError(self.env._('Ajukan lagi dari fakturnya dengan “Hapus Piutang”, supaya sisanya diperiksa ulang.'))
        return super().action_draft()

    def action_cancel(self):
        debts = self._bad_debts()
        if any(debt.state == 'posted' for debt in debts.values()):
            raise UserError(self.env._('Piutangnya sudah dihapus. Buka fakturnya, lalu klik “Pulihkan”.'))
        result = super().action_cancel()
        for debt in debts.values():
            if debt.state == 'waiting':
                debt.state = 'canceled'
                debt.move_id.message_post(body=self.env._('Pengajuan penghapusan piutang dibatalkan.'))
        return result
