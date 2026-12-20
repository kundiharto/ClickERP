from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    planning_role_ids = fields.Many2many('clickerp.planning.role', 'clickerp_planning_emp_role_rel', 'employee_id', 'role_id',
                                         string='Peran Planning', groups='hr.group_hr_user')
    default_planning_role_id = fields.Many2one('clickerp.planning.role', 'Peran Bawaan', groups='hr.group_hr_user',
                                               domain="[('id', 'in', planning_role_ids)]")
