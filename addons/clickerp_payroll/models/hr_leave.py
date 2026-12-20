from odoo import models


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    def _flag_validated_payslips(self):
        for leave in self.filtered(lambda l: l.state == 'validate'):
            slips = self.env['hr.payslip'].sudo().search([
                ('employee_id', '=', leave.employee_id.id), ('state', 'in', ('validated', 'paid')),
                ('date_from', '<=', leave.date_to), ('date_to', '>=', leave.date_from),
                ('refund_of_id', '=', False)])
            if slips:
                slips.write({'leave_modified': True})
                for s in slips:
                    s.message_post(body=self.env._('Cuti %(who)s telah disetujui setelah slip gaji ini divalidasi.', who=leave.employee_id.name))

    def _redraft_slips(self):
        for leave in self:
            self.env['hr.payslip'].sudo().search([
                ('employee_id', '=', leave.employee_id.id), ('state', '=', 'draft'),
                ('date_from', '<=', leave.date_to), ('date_to', '>=', leave.date_from)]).action_compute_sheet()

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals:
            self._flag_validated_payslips()
            self._redraft_slips()
        return res
