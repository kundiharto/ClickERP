"""Penegakan aturan pengeluaran. Batas per jabatan memakai batas bawaan di jenis pengeluarannya; yang ditambahkan hanya apa yang terjadi bila dilanggar."""
from odoo import fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_approvals.models.adjust import term

SPENT = ('submitted', 'approved', 'posted', 'in_payment', 'paid')


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    adjust_confirm_advance = fields.Boolean('Kasbon yang Diubah Menunggu Karyawan', tracking=True)
    adjust_confirm_expense = fields.Boolean('Pengeluaran yang Diubah Menunggu Karyawan', tracking=True)


class HrExpense(models.Model):
    _name = 'hr.expense'
    _inherit = ['hr.expense', 'hcm.adjust']

    _adjust_names = ('product_id', 'total_amount_currency', 'total_amount', 'quantity', 'price_unit', 'currency_id', 'date')
    _adjust_confirm = 'adjust_confirm_expense'
    _adjust_free = True

    def _adjust_depends(self):
        return ['product_id', 'total_amount_currency', 'currency_id', 'date']

    def _adjust_terms(self):
        _, env = self.env._, self.env
        return {'product': term(env, _('Kategori'), self.product_id.id, text=self.product_id.sudo().name), 'total': term(env, _('Nilai'), self.total_amount_currency, 'amount', currency=self.currency_id),
                'currency': term(env, _('Mata Uang'), self.currency_id.name), 'date': term(env, _('Tanggal'), self.date, 'date')}

    def _adjust_decider(self):
        return self.state == 'submitted' and self.is_editable and self.can_approve and not self.is_own_expense

    def _adjust_accept(self):
        return self._do_approve()

    def _can_be_autovalidated(self):
        """Tanpa penyetuju lain, pengajuannya menunggu; tidak langsung disetujui."""
        return super()._can_be_autovalidated() and not self.env['hcm.policy']._for(self.company_id).expense_dual

    def action_submit(self):
        for expense in self:
            policy = self.env['hcm.policy']._for(expense.company_id)
            if policy.expense_receipt_from and not expense.nb_attachment and expense.total_amount >= policy.expense_receipt_from:
                raise UserError(self.env._('Lampirkan struk atau notanya. Pengeluaran mulai %s wajib berbukti.', formatLang(self.env, policy.expense_receipt_from, currency_obj=expense.company_currency_id)))
        result = super().action_submit()
        self.filtered(lambda expense: expense.state == 'submitted')._adjust_freeze()
        return result

    def _do_approve(self):
        if not self.env.su:
            self._check_expense_policy()
        waiting = self.filtered(lambda expense: expense.state == 'submitted')
        ready = self - (waiting._adjust_pause() if not self.env.su else self.browse())
        changed = (waiting & ready).filtered(lambda expense: expense._adjust_diff())
        result = super(HrExpense, ready)._do_approve() if ready else None
        for expense in changed:
            expense._adjust_done()
        return result

    def _check_expense_policy(self):
        for expense in self.filtered(lambda e: e.state in ('draft', 'submitted')):
            policy = self.env['hcm.policy']._for(expense.company_id)
            if policy.expense_dual and expense.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('Pengeluaran Anda sendiri disetujui orang lain. Minta atasan atau rekan yang berhak.'))
            if policy.expense_over == 'block' and expense.is_expense_exceeding_job_position_limit:
                raise UserError(self.env._('%(name)s melebihi batas %(limit)s untuk jabatannya. Setujui sebatas aturan, atau tolak.', name=expense.name,
                                           limit=formatLang(self.env, expense.expense_job_position_limit_amount, currency_obj=expense.company_currency_id)))
            if policy.expense_twin == 'block' and (twins := (expense.duplicate_expense_ids | expense.same_receipt_expense_ids).filtered(lambda e: e.state in SPENT and e != expense)):
                raise UserError(self.env._('%(name)s tampak sama dengan %(other)s yang sudah diajukan %(who)s. Tolak salah satunya.', name=expense.name, other=twins[0].name, who=twins[0].employee_id.name))
