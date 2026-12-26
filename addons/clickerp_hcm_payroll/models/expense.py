"""Penegakan aturan pengeluaran. Batas per jabatan memakai batas bawaan di jenis pengeluarannya; yang ditambahkan hanya apa yang terjadi bila dilanggar."""
from odoo import models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

SPENT = ('submitted', 'approved', 'posted', 'in_payment', 'paid')


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    def _can_be_autovalidated(self):
        """Tanpa penyetuju lain, pengajuannya menunggu; tidak langsung disetujui."""
        return super()._can_be_autovalidated() and not self.env['hcm.policy']._for(self.company_id).expense_dual

    def action_submit(self):
        for expense in self:
            policy = self.env['hcm.policy']._for(expense.company_id)
            if policy.expense_receipt_from and not expense.nb_attachment and expense.total_amount >= policy.expense_receipt_from:
                raise UserError(self.env._('Lampirkan struk atau notanya. Pengeluaran mulai %s wajib berbukti.', formatLang(self.env, policy.expense_receipt_from, currency_obj=expense.company_currency_id)))
        return super().action_submit()

    def _do_approve(self):
        if not self.env.su:
            self._check_expense_policy()
        return super()._do_approve()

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
