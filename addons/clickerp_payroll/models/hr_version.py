from odoo import api, fields, models


class HrVersion(models.Model):
    _inherit = 'hr.version'

    # Karyawan yang dibuat pengguna tanpa zona waktu (impor, integrasi) mengikuti zona perusahaan, bukan 'UTC'.
    tz = fields.Selection(default=lambda self: self.env.company._clickerp_default_tz())

    wage_type = fields.Selection(
        [('monthly', 'Gaji Tetap'), ('hourly', 'Gaji Per Jam')], string='Tipe Gaji',
        compute='_compute_wage_type', store=True, readonly=False, groups='hr.group_hr_manager')
    hourly_wage = fields.Monetary('Gaji Per Jam', groups='hr.group_hr_manager', tracking=1)
    schedule_pay = fields.Selection(
        [('monthly', 'Bulanan'), ('bi-weekly', '2 Mingguan'), ('weekly', 'Mingguan')], string='Frekuensi Gaji',
        compute='_compute_schedule_pay', store=True, readonly=False, groups='hr.group_hr_manager')
    employer_cost = fields.Monetary('Biaya Perusahaan (Tahunan)', compute='_compute_employer_cost',
                                    inverse='_inverse_employer_cost', groups='hr.group_hr_manager')

    @api.depends('structure_type_id')
    def _compute_wage_type(self):
        for v in self:
            v.wage_type = v.structure_type_id.wage_type or 'monthly'

    @api.depends('structure_type_id')
    def _compute_schedule_pay(self):
        for v in self:
            v.schedule_pay = v.structure_type_id.default_schedule_pay or 'monthly'

    @api.depends('wage', 'schedule_pay')
    def _compute_employer_cost(self):
        for v in self:
            v.employer_cost = (v.wage or 0.0) * v._get_salary_costs_factor()

    def _inverse_employer_cost(self):
        for v in self:
            f = v._get_salary_costs_factor()
            if f:
                v.wage = v.employer_cost / f

    def _get_salary_costs_factor(self):
        self.ensure_one()
        return {'monthly': 12.0, 'bi-weekly': 26.0, 'weekly': 52.0}.get(self.schedule_pay or 'monthly', 12.0)

    def _get_contract_wage_field(self):
        self.ensure_one()
        return 'hourly_wage' if self.wage_type == 'hourly' else 'wage'


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    salary_attachment_ids = fields.One2many('hr.salary.attachment', 'employee_id', string='Penyesuaian Slip Gaji')
    payslip_count = fields.Integer('Jumlah Slip Gaji', compute='_compute_payslip_count', groups='clickerp_payroll.group_payroll_user')

    def _compute_payslip_count(self):
        data = self.env['hr.payslip']._read_group([('employee_id', 'in', self.ids)], ['employee_id'], ['__count'])
        counts = {e.id: c for e, c in data}
        for emp in self:
            emp.payslip_count = counts.get(emp.id, 0)

    def _has_payslip(self, date_from, date_to):
        self.ensure_one()
        return bool(self.env['hr.payslip'].sudo().search_count([
            ('employee_id', '=', self.id), ('state', '!=', 'cancel'), ('refund_of_id', '=', False),
            ('date_from', '<=', date_to), ('date_to', '>=', date_from)], limit=1))

    def action_open_payslips(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Slip Gaji'), 'res_model': 'hr.payslip',
                'view_mode': 'list,form', 'domain': [('employee_id', '=', self.id)],
                'context': {'default_employee_id': self.id}}
