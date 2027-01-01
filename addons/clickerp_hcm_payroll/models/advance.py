"""Kasbon karyawan. Uangnya keluar lewat Pembayaran biasa, dan cicilannya lewat Penyesuaian Slip Gaji yang sudah ada."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, format_date
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_approvals.models.adjust import term
from odoo.addons.clickerp_guide.navigation import guide_error

POSTED = ('paid', 'reconciled')
LOCKED = {'state', 'requested_by_id', 'decided_by_id', 'decided_date', 'approver_ids'}


class HcmCashAdvance(models.Model):
    _name = 'hcm.cash.advance'
    _description = 'Kasbon'
    _inherit = ['hcm.adjust', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    _adjust_names = ('amount', 'months', 'date_start')
    _adjust_confirm = 'adjust_confirm_advance'

    name = fields.Char('Nomor', readonly=True, copy=False, default=lambda s: s.env._('Baru'))
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='restrict', default=lambda s: s.env.user.employee_id, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', related='employee_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    amount = fields.Monetary('Jumlah', required=True, tracking=True)
    months = fields.Integer('Dicicil (bulan)', default=1, required=True, tracking=True)
    date_start = fields.Date('Mulai Dipotong', required=True, default=lambda s: fields.Date.context_today(s) + relativedelta(day=1), help='Bulan slip gaji pertama yang memotong cicilannya.')
    reason = fields.Char('Keperluan', required=True)
    installment = fields.Monetary('Cicilan per Bulan', compute='_compute_installment')
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu Persetujuan'), ('approved', 'Menunggu Dibayar'), ('paid', 'Berjalan'), ('done', 'Lunas'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan')],
                             'Status', default='draft', required=True, readonly=True, copy=False, index=True, tracking=True)
    note = fields.Char('Perlu Diperhatikan', compute='_compute_note', compute_sudo=True)
    requested_by_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    approver_ids = fields.Many2many('res.users', 'hcm_cash_advance_approver_rel', string='Penyetuju', readonly=True, copy=False)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    decided_date = fields.Datetime('Diputuskan', readonly=True, copy=False)
    refuse_reason = fields.Char('Alasan Ditolak', copy=False)
    can_decide = fields.Boolean(compute='_compute_can_decide')
    payment_ids = fields.One2many('account.payment', 'hcm_advance_id', 'Pembayaran', groups='account.group_account_invoice')
    attachment_ids = fields.One2many('hr.salary.attachment', 'hcm_advance_id', 'Cicilan', readonly=True, groups='clickerp_payroll.group_payroll_user')
    deducted = fields.Monetary('Sudah Dipotong', compute='_compute_remaining', compute_sudo=True, store=True)
    settled = fields.Monetary('Dibayar Langsung', compute='_compute_remaining', compute_sudo=True, store=True)
    remaining = fields.Monetary('Sisa', compute='_compute_remaining', compute_sudo=True, store=True)

    _positive = models.Constraint('CHECK(amount > 0 AND months >= 1)', 'Jumlah dan lama cicilan harus lebih dari nol.')

    @api.depends('name', 'employee_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Kasbon %(name)s %(who)s', name=rec.name if rec.state != 'draft' else '', who=rec.employee_id.name or '').replace('  ', ' ')

    @api.depends('amount', 'months')
    def _compute_installment(self):
        for rec in self:
            rec.installment = rec._plan(rec.amount, rec.months)[0] if rec.amount and rec.months > 0 else 0.0

    @api.depends('amount', 'state', 'attachment_ids.paid_amount', 'payment_ids.state', 'payment_ids.amount', 'payment_ids.payment_type')
    def _compute_remaining(self):
        for rec in self:
            rec.deducted = sum(rec.attachment_ids.mapped('paid_amount'))
            rec.settled = sum(rec.payment_ids.filtered(lambda p: p.payment_type == 'inbound' and p.state in POSTED).mapped('amount'))
            rec.remaining = max(rec.amount - rec.deducted - rec.settled, 0.0) if rec.state in ('paid', 'done') else 0.0

    @api.depends('employee_id', 'amount', 'months', 'date_start', 'state')
    def _compute_note(self):
        for rec in self:
            rec.note = rec._problem() if rec.state in ('draft', 'submitted') and rec.employee_id else False

    @api.depends_context('uid')
    @api.depends('state', 'employee_id', 'requested_by_id')
    def _compute_can_decide(self):
        for rec in self:
            rec.can_decide = rec.state == 'submitted' and not rec._own() and self.env['hcm.policy']._can('approve_advance', rec.company_id)

    def _own(self):
        return self.env.user in (self.sudo().requested_by_id | self.sudo().employee_id.user_id)

    def _money(self, value):
        return formatLang(self.env, value, currency_obj=self.currency_id)

    @api.model
    def _plan(self, amount, months):
        """Cicilan bulat ke atas; selisihnya di cicilan terakhir."""
        each = self.env.company.currency_id.round(amount / months)
        rows = [each] * (months - 1)
        return [*rows, self.env.company.currency_id.round(amount - sum(rows))]

    def _problem(self):
        """Yang perlu diketahui sebelum disetujui: jatah, lama cicilan, dan akhir kontrak."""
        self.ensure_one()
        _, policy, notes = self.env._, self.env['hcm.policy']._for(self.company_id), []
        wage = self.employee_id.sudo().version_id.wage
        used = sum(self.sudo().search([('employee_id', '=', self.employee_id.id), ('state', 'in', ['approved', 'paid']), ('id', '!=', self._origin.id)]).mapped(lambda a: a.remaining or a.amount))
        if policy.advance_percent and wage and self.amount + used > wage * policy.advance_percent / 100:
            notes.append(_('Melebihi batas %(percent)s%% gaji pokok. Yang masih bisa diajukan %(left)s.', percent=policy.advance_percent, left=self._money(max(wage * policy.advance_percent / 100 - used, 0))))
        if self.months > policy.advance_months:
            notes.append(_('Cicilannya paling lama %s bulan.', policy.advance_months))
        end = self.employee_id.sudo().contract_date_end
        if end and self.date_start and self.date_start + relativedelta(months=self.months - 1) > end:
            notes.append(_('Kontraknya berakhir %s, sebelum cicilannya lunas.', format_date(self.env, end)))
        return ' '.join(notes) or False

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                for name in LOCKED & set(vals):
                    vals.pop(name)
            vals['name'] = self.env['ir.sequence'].sudo().next_by_code('hcm.cash.advance') or '/'
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if LOCKED & set(vals):
                raise UserError(self.env._('Status kasbon diubah lewat tombolnya.'))
            locked = {'employee_id', 'amount', 'months', 'date_start'} & set(vals)
            if locked and self.filtered(lambda a: a.state != 'draft' and not (locked <= set(a._adjust_names) and a._adjust_open())):
                raise UserError(self.env._('Kasbon yang sudah diajukan tidak bisa diubah. Tarik dulu ke draf.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if self.filtered(lambda a: a.state not in ('draft', 'cancelled')):
            raise UserError(self.env._('Kasbon yang sudah diajukan tidak bisa dihapus. Batalkan saja.'))

    # ------------------------------------------------------------------ tombol
    def action_submit(self):
        for rec in self.filtered(lambda a: a.state == 'draft'):
            policy, person = self.env['hcm.policy']._for(rec.company_id), rec.employee_id.sudo()
            if person.user_id != self.env.user and not self.env.user.has_group('hr.group_hr_user'):
                raise UserError(self.env._('Kasbon orang lain diajukan bagian SDM.'))
            if not policy.advance_on:
                raise UserError(self.env._('Pengajuan kasbon sedang tidak dibuka. Hubungi bagian SDM.'))
            if problem := rec._blocking_problem():
                raise UserError(problem)
            people = policy._holders('approve_advance') - (self.env.user | person.user_id)
            if not people:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang boleh menyetujui kasbon. Tambahkan di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            rec.sudo().write({'state': 'submitted', 'requested_by_id': self.env.uid, 'approver_ids': [(6, 0, people.ids)]})
            rec._adjust_freeze()
            for user in people:
                rec.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Putuskan kasbon %s', person.name))
        return True

    def _blocking_problem(self):
        """Batas jumlah dan lama cicilan berlaku bagi semua; akhir kontrak hanya peringatan untuk penyetuju."""
        policy, note = self.env['hcm.policy']._for(self.company_id), self._problem()
        if not note:
            return False
        end = self.employee_id.sudo().contract_date_end
        only_contract = end and self.sudo().new({'employee_id': self.employee_id.id, 'amount': self.amount, 'months': 1, 'date_start': self.date_start}, origin=self)._problem() is False and self.months <= policy.advance_months
        return False if only_contract else note

    def action_withdraw(self):
        for rec in self.filtered(lambda a: a.state == 'submitted'):
            if not rec._own() and not self.env.user.has_group('hr.group_hr_user'):
                raise UserError(self.env._('Hanya pengajunya yang bisa menarik kasbon ini.'))
            rec.sudo().write({'state': 'draft', 'approver_ids': [(5,)]})
            rec.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def _check_may_decide(self):
        for rec in self:
            if rec.state != 'submitted':
                raise UserError(self.env._('Kasbon ini tidak sedang menunggu persetujuan.'))
            if rec._own():
                raise UserError(self.env._('Kasbon Anda sendiri, atau yang Anda ajukan, diputuskan orang lain.'))
            if not self.env['hcm.policy']._can('approve_advance', rec.company_id):
                raise UserError(self.env._('Kebijakan SDM belum memberi Anda hak menyetujui kasbon.'))

    def _decide(self, state):
        self.lock_for_update()
        self.invalidate_recordset(['state'])
        self._check_may_decide()
        self.sudo().write({'state': state, 'decided_by_id': self.env.uid, 'decided_date': fields.Datetime.now()})
        self.sudo().activity_unlink(['mail.mail_activity_data_todo'])

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def _adjust_terms(self):
        _, env = self.env._, self.env
        return {'amount': term(env, _('Jumlah'), self.amount, 'amount', currency=self.currency_id), 'months': term(env, _('Dicicil'), self.months, text=_('%s bulan', self.months)),
                'date_start': term(env, _('Mulai Dipotong'), self.date_start, 'date')}

    def _adjust_decider(self):
        return self.can_decide

    def _adjust_owner(self):
        rec = self.sudo()
        return (rec.employee_id.user_id or rec.requested_by_id).sudo(False)

    def action_approve(self):
        self._check_may_decide()
        for rec in self.filtered(lambda a: a._adjust_diff()):
            if problem := rec._blocking_problem():
                raise UserError(problem)
        ready = self - self._adjust_pause()
        ready._decide('approved')
        for rec in ready.sudo():
            rec._prepare_payment()
        for rec in ready:
            rec._adjust_done()
        return True

    def action_reject(self):
        if self.filtered(lambda a: not (a.refuse_reason or '').strip()):
            raise UserError(self.env._('Tulis alasan ditolaknya.'))
        self._decide('rejected')
        for rec in self.sudo():
            if partner := rec.employee_id.user_id.partner_id:
                rec.message_post(body=self.env._('Kasbon Anda belum disetujui: %s', rec.refuse_reason), partner_ids=partner.ids, subtype_xmlid='mail.mt_comment')
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state not in ('draft', 'submitted', 'approved'):
                raise UserError(self.env._('Kasbon yang uangnya sudah keluar tidak bisa dibatalkan. Catat pelunasannya.'))
            if not rec._own() and not self.env.user.has_group('hr.group_hr_user') and not self.env['hcm.policy']._can('approve_advance', rec.company_id):
                raise UserError(self.env._('Anda tidak bisa membatalkan kasbon ini.'))
            rec.sudo().payment_ids.filtered(lambda p: p.state == 'draft').action_cancel()
            rec.sudo().state = 'cancelled'
            rec.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    # ------------------------------------------------------------------ uang keluar dan pelunasan
    def _payment_vals(self, payment_type, amount):
        policy, person = self.env['hcm.policy']._for(self.company_id), self.employee_id.sudo()
        return {'payment_type': payment_type, 'partner_type': 'customer', 'partner_id': person.work_contact_id.id, 'amount': amount, 'currency_id': self.currency_id.id, 'company_id': self.company_id.id,
                'journal_id': policy.advance_journal_id.id, 'destination_account_id': policy.advance_account_id.id, 'memo': self.display_name, 'hcm_advance_id': self.id}

    def _prepare_payment(self):
        """Draf pembayaran untuk Keuangan. Tanpa akun dan kas yang diatur, tidak ada jurnal yang dibuat diam-diam ke akun yang salah."""
        self.ensure_one()
        policy = self.env['hcm.policy']._for(self.company_id)
        if self.sudo().payment_ids.filtered(lambda p: p.payment_type == 'outbound' and p.state not in ('canceled', 'rejected')) or not (policy.advance_journal_id and policy.advance_account_id):
            return False
        return self.env['account.payment'].sudo().with_company(self.company_id).create(self._payment_vals('outbound', self.amount))

    def action_pay(self):
        self.ensure_one()
        if self.state != 'approved':
            raise UserError(self.env._('Kasbon ini belum disetujui atau sudah dibayar.'))
        payment = self._prepare_payment() or self.sudo().payment_ids.filtered(lambda p: p.payment_type == 'outbound' and p.state == 'draft')[:1]
        if not payment:
            if not self.env.user.has_group('account.group_account_manager'):
                raise UserError(self.env._('Kas dan Akun Piutang Kasbon belum dipilih. Minta Manajer Keuangan membuka kasbon ini, lalu klik “Bayarkan”.'))
            return {'type': 'ir.actions.act_window', 'name': self.env._('Kasbon Pertama: Kas dan Akunnya'), 'res_model': 'hcm.advance.account', 'view_mode': 'form', 'target': 'new', 'context': {'default_advance_id': self.id}}
        return self._show_payment(payment)

    def action_settle(self):
        """Pelunasan di luar gaji, misalnya karyawannya keluar."""
        self.ensure_one()
        if self.state != 'paid' or not self.remaining:
            raise UserError(self.env._('Tidak ada sisa yang perlu dilunasi.'))
        open_draft = self.sudo().payment_ids.filtered(lambda p: p.payment_type == 'inbound' and p.state == 'draft')[:1]
        return self._show_payment(open_draft or self.env['account.payment'].sudo().with_company(self.company_id).create(self._payment_vals('inbound', self.remaining)))

    def _show_payment(self, payment):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pembayaran'), 'res_model': 'account.payment', 'res_id': payment.id, 'view_mode': 'form'}

    def action_deduct_all(self):
        """Seluruh sisanya dipotong di slip berikutnya."""
        if not self.env.user.has_group('clickerp_payroll.group_payroll_user'):
            raise UserError(self.env._('Potongan gaji diatur petugas penggajian.'))
        for rec in self.filtered(lambda a: a.state == 'paid'):
            month = fields.Date.context_today(self) + relativedelta(day=1)
            rec.sudo().attachment_ids.filtered(lambda a: a.state == 'open' and a.date_start > month).write({'date_start': month})
            rec.sudo().message_post(body=self.env._('Seluruh sisa kasbon dipotong di slip gaji berikutnya.'))
        return True

    def _follow_payment(self):
        """Status mengikuti uangnya: baru berjalan setelah pembayarannya terposting, dan kembali menunggu bila pembayarannya ditarik."""
        for rec in self.sudo():
            out = rec.payment_ids.filtered(lambda p: p.payment_type == 'outbound' and p.state in POSTED)
            if out and rec.state == 'approved':
                rec.state = 'paid'
                rec._create_installments()
            elif not out and rec.state in ('paid', 'done'):
                if rec.deducted or rec.settled:
                    raise UserError(self.env._('%s sudah mulai dicicil, jadi pembayarannya tidak bisa ditarik.', rec.display_name))
                rec.attachment_ids.unlink()
                rec.state = 'approved'
            rec._replan()

    def _create_installments(self):
        struct = self.employee_id.version_id.structure_type_id.default_struct_id
        rule = struct.rule_ids.filtered(lambda r: r.code == 'CICILAN_KASBON')[:1] or self.env.ref('clickerp_hcm_payroll.rule_advance')
        self.env['hcm.policy']._for(self.company_id)._sync_advance_account()
        rows = self._plan(self.amount, self.months)
        self.env['hr.salary.attachment'].sudo().create([{
            'employee_id': self.employee_id.id, 'company_id': self.company_id.id, 'salary_rule_id': rule.id, 'amount': amount, 'date_start': self.date_start + relativedelta(months=number), 'hcm_advance_id': self.id,
            'description': self.env._('Cicilan %(no)s dari %(all)s, %(name)s', no=number + 1, all=len(rows), name=self.name)} for number, amount in enumerate(rows)])

    def _replan(self):
        """Cicilan yang belum terpotong disamakan dengan sisanya, dimulai dari cicilan paling akhir."""
        self.ensure_one()
        if self.state not in ('paid', 'done'):
            return
        rows = self.attachment_ids.filtered(lambda a: not a.paid_amount).sorted('date_start', reverse=True)
        gap = self.currency_id.round(sum(rows.mapped('amount')) + sum(self.attachment_ids.filtered('paid_amount').mapped('remaining_amount')) - self.remaining)
        planned = self._plan(self.amount, self.months)
        for row in rows:
            if float_compare(gap, 0, precision_rounding=self.currency_id.rounding) > 0:
                cut = min(gap, row.amount)
                row.write({'amount': row.amount - cut, 'state': 'close' if cut == row.amount else 'open'})
                gap -= cut
            elif gap < 0:
                add = min(-gap, max(planned[0], planned[-1]) - row.amount)
                if add > 0:
                    row.write({'amount': row.amount + add, 'state': 'open'})
                    gap += add
        self.state = 'paid' if self.remaining > 0 else 'done'


class HrSalaryAttachment(models.Model):
    _inherit = 'hr.salary.attachment'

    hcm_advance_id = fields.Many2one('hcm.cash.advance', 'Kasbon', readonly=True, index=True, ondelete='restrict')

    def write(self, vals):
        if not self.env.su and {'amount', 'paid_amount', 'state', 'employee_id', 'salary_rule_id', 'is_recurring', 'hcm_advance_id'} & set(vals) and self.filtered('hcm_advance_id'):
            raise guide_error(self.env, self.env._('Cicilan ini mengikuti kasbonnya. Ubah dari kasbonnya.'),
                              'clickerp_hcm_payroll.action_advance', self.env._('Buka Kasbonnya'), res_id=self.hcm_advance_id[:1].id, operation='read')
        return super().write(vals)

    def _mark_paid(self, slip):
        mine = self.filtered('hcm_advance_id')
        super(HrSalaryAttachment, self - mine)._mark_paid(slip)
        super(HrSalaryAttachment, mine.sudo())._mark_paid(slip)
        self._advance_status()

    def _give_back(self, slip):
        mine = self.filtered('hcm_advance_id')
        super(HrSalaryAttachment, self - mine)._give_back(slip)
        super(HrSalaryAttachment, mine.sudo())._give_back(slip)
        self._advance_status()

    def _advance_status(self):
        for advance in self.sudo().hcm_advance_id:
            advance.state = 'paid' if advance.remaining > 0 else 'done'


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    hcm_advance_id = fields.Many2one('hcm.cash.advance', 'Kasbon', readonly=True, index=True, copy=False, ondelete='restrict')

    def write(self, vals):
        if not self.env.su and self.hcm_advance_id and {'amount', 'partner_id', 'destination_account_id', 'payment_type', 'currency_id'} & set(vals):
            changed = self.filtered(lambda p: p.hcm_advance_id and p.payment_type == 'outbound' and any(vals.get(n, p[n]) != p[n] for n in ('amount', 'payment_type')))
            if changed:
                raise UserError(self.env._('Jumlah kasbon mengikuti yang sudah disetujui. Batalkan kasbonnya bila jumlahnya berubah.'))
        res = super().write(vals)
        if 'state' in vals and (advances := self.sudo().hcm_advance_id):
            advances._follow_payment()
        return res


class AccountMove(models.Model):
    _inherit = 'account.move'

    def button_draft(self):
        res = super().button_draft()
        if advances := self.sudo().origin_payment_id.hcm_advance_id:
            advances._follow_payment()
        return res


class HcmOffboarding(models.Model):
    _inherit = 'hcm.offboarding'

    def _impact_sources(self):
        return super()._impact_sources() + [{'key': 'advance', 'label': self.env._('Kasbon belum lunas'), 'model': 'hcm.cash.advance', 'critical': True,
                                             'domain': [('employee_id', '=', self.employee_id.id), ('state', '=', 'paid')], 'note': self.env._('Potong sisanya di gaji terakhir atau catat pelunasannya.')}]


class HcmAdvanceAccount(models.TransientModel):
    _name = 'hcm.advance.account'
    _description = 'Kas dan Akun Kasbon'

    advance_id = fields.Many2one('hcm.cash.advance', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='advance_id.company_id')
    journal_id = fields.Many2one('account.journal', 'Dibayar dari', required=True, compute='_compute_journal_id', store=True, readonly=False, precompute=True,
                                 domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]")
    account_id = fields.Many2one('account.account', 'Akun Piutang Kasbon', compute='_compute_account_id', store=True, readonly=False, precompute=True, domain="[('account_type', '=', 'asset_receivable'), ('company_ids', 'in', company_id)]",
                                 help='Kosongkan untuk membuat akun baru bernama Piutang Kasbon Karyawan.')

    @api.depends('advance_id')
    def _compute_journal_id(self):
        for wizard in self:
            company = wizard.advance_id.company_id
            wizard.journal_id = self.env['hcm.policy']._for(company).advance_journal_id or self.env['account.journal'].search([('type', 'in', ('cash', 'bank')), ('company_id', '=', company.id)], order='type desc, sequence', limit=1)

    @api.depends('advance_id')
    def _compute_account_id(self):
        for wizard in self:
            wizard.account_id = self.env['hcm.policy']._for(wizard.advance_id.company_id).advance_account_id

    def action_apply(self):
        """Sekali untuk seterusnya: disimpan di Kebijakan SDM, lalu pembayarannya langsung dibuka."""
        self.ensure_one()
        if not self.env.user.has_group('account.group_account_manager'):
            raise UserError(self.env._('Kas dan akun kasbon dipilih Manajer Keuangan.'))
        advance = self.advance_id
        account = self.account_id
        if not account:
            Account = self.env['account.account'].with_company(advance.company_id)
            near = Account.search([('account_type', '=', 'asset_receivable'), ('company_ids', 'in', advance.company_id.id)], order='code desc', limit=1)
            account = Account.create({'name': self.env._('Piutang Kasbon Karyawan'), 'code': Account._search_new_account_code(near.code or '11210010'), 'account_type': 'asset_receivable', 'reconcile': True})
        self.env['hcm.policy']._for(advance.company_id).write({'advance_journal_id': self.journal_id.id, 'advance_account_id': account.id})
        return advance.action_pay()
