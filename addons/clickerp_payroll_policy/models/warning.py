from odoo import fields, models


class HrPayrollWarning(models.Model):
    _inherit = 'hr.payroll.warning'

    check_key = fields.Selection(selection_add=[
        ('absence_pending', 'Tidak hadir belum diputuskan'), ('overtime_pending', 'Pengajuan lembur menunggu')],
        ondelete={'absence_pending': 'cascade', 'overtime_pending': 'cascade'})

    def _get_records(self):
        if self.check_key == 'absence_pending':
            return self.env['hr.attendance.exception'].search([('decision', '=', 'pending')]), 'hr.attendance.exception'
        if self.check_key == 'overtime_pending':
            return self.env['hr.overtime.request'].search([('state', '=', 'submitted')]), 'hr.overtime.request'
        return super()._get_records()
