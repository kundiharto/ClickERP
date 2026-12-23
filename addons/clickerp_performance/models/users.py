"""Cakupan tim dari struktur organisasi, dan grup atasan yang mengikuti data karyawan."""
from odoo import api, fields, models

TEAM = 'clickerp_performance.group_kpi_team'


class ResUsers(models.Model):
    _inherit = 'res.users'

    work_team_user_ids = fields.Many2many('res.users', compute='_compute_work_team', string='Anggota Tim', compute_sudo=True)
    work_team_employee_ids = fields.Many2many('hr.employee', compute='_compute_work_team', string='Karyawan Tim', compute_sudo=True)

    @api.depends_context('uid')
    def _compute_work_team(self):
        Employee = self.env['hr.employee'].sudo().with_context(active_test=False, allowed_company_ids=self.env['res.company'].sudo().search([]).ids)
        for user in self:
            own = Employee.search([('user_id', '=', user._origin.id or user.id)])
            team = Employee.browse()
            if own:
                departments = self.env['hr.department'].sudo().search([('manager_id', 'in', own.ids)])
                team = Employee.search(['|', ('id', 'child_of', own.ids), ('department_id', 'child_of', departments.ids)] if departments else [('id', 'child_of', own.ids)]) - own
            user.work_team_employee_ids = team
            user.work_team_user_ids = team.user_id - user

    @api.model
    def _sync_kpi_supervisors(self):
        """Atasan otomatis mendapat izin melihat timnya, dan kehilangannya saat tidak lagi memimpin siapa pun."""
        group = self.env.ref(TEAM, raise_if_not_found=False)
        if not group:
            return
        group = group.sudo()
        employees = self.env['hr.employee'].sudo().with_context(allowed_company_ids=self.env['res.company'].sudo().search([]).ids).search([])
        managers = (employees.parent_id.user_id | employees.department_id.manager_id.user_id).filtered(lambda u: u.active and not u.share)
        current = group.user_ids
        if managers != current:
            group.write({'user_ids': [(4, u.id) for u in managers - current] + [(3, u.id) for u in current - managers]})


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        if not self.env.context.get('salary_simulation'):
            self.env['res.users']._sync_kpi_supervisors()
        return employees

    def write(self, vals):
        res = super().write(vals)
        if {'parent_id', 'department_id', 'user_id', 'active'} & set(vals):
            self.env['res.users']._sync_kpi_supervisors()
        return res


class HrDepartment(models.Model):
    _inherit = 'hr.department'

    def write(self, vals):
        res = super().write(vals)
        if 'manager_id' in vals:
            self.env['res.users']._sync_kpi_supervisors()
        return res
