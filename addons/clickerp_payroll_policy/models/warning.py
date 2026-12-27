from odoo import fields, models


class HrPayrollWarning(models.Model):
    _inherit = 'hr.payroll.warning'

    check_key = fields.Selection(selection_add=[
        ('absence_pending', 'Tidak hadir belum diputuskan'), ('overtime_pending', 'Pengajuan lembur menunggu'),
        ('thr_due', 'THR perlu disiapkan')], ondelete={'absence_pending': 'cascade', 'overtime_pending': 'cascade', 'thr_due': 'cascade'})

    def _get_records(self):
        if self.check_key == 'absence_pending':
            return self.env['hr.attendance.exception'].search([('decision', '=', 'pending')]), 'hr.attendance.exception'
        if self.check_key == 'overtime_pending':
            return self.env['hr.overtime.request'].search([('state', '=', 'submitted')]), 'hr.overtime.request'
        if self.check_key == 'thr_due':
            policies = [self.env['hr.thr.policy']._for(company) for company in self.env.companies]
            if waiting := self.env['hr.employee'].union(*(policy._waiting() for policy in policies)):
                return waiting, 'hr.employee'
            return self.env['res.company'].union(*(policy.company_id for policy in policies if policy._date_unknown())), 'res.company'
        return super()._get_records()

    def action_open(self):
        if self.check_key != 'thr_due':
            return super().action_open()
        records, model = self._get_records()
        if model == 'hr.employee' or not self.env.user.has_group('clickerp_payroll.group_payroll_manager'):
            return self.env['ir.actions.act_window']._for_xml_id('clickerp_payroll_policy.action_thr_wizard')
        return self.env['hr.thr.policy'].action_open_rule()
