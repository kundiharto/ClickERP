"""Atasan otomatis boleh menyetujui pengeluaran bawahannya, mengikuti data karyawan. Pola yang sama dengan approver cuti di inti."""
from odoo import api, models

GROUP = 'clickerp_roles.group_expense_supervisor'


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def _sync_expense_supervisors(self):
        """Samakan isi grup otomatis dengan struktur organisasi. Hak yang diberikan manual lewat grup Pengeluaran tidak disentuh."""
        group = self.env.ref(GROUP, raise_if_not_found=False)
        if not group:
            return
        group = group.sudo()
        # sudo: yang mengubah atasan (Staf SDM) tidak punya hak mengubah pengguna.
        employees = self.env['hr.employee'].sudo().with_context(allowed_company_ids=self.env['res.company'].sudo().search([]).ids).search([])
        managers = (employees.expense_manager_id | employees.parent_id.user_id | employees.department_id.manager_id.user_id)
        managers = managers.filtered(lambda u: u.active and not u.share)
        current = group.user_ids
        if managers != current:
            group.write({'user_ids': [(4, u.id) for u in managers - current] + [(3, u.id) for u in current - managers]})


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    _EXPENSE_SUPERVISOR_FIELDS = {'parent_id', 'expense_manager_id', 'department_id', 'user_id', 'active'}

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        if not self.env.context.get('salary_simulation'):
            self.env['res.users']._sync_expense_supervisors()
        return employees

    def write(self, vals):
        res = super().write(vals)
        if not self._EXPENSE_SUPERVISOR_FIELDS.isdisjoint(vals):
            self.env['res.users']._sync_expense_supervisors()
        return res


class HrDepartment(models.Model):
    _inherit = 'hr.department'

    def write(self, vals):
        res = super().write(vals)
        if 'manager_id' in vals:
            self.env['res.users']._sync_expense_supervisors()
        return res
