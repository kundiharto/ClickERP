from odoo import api, models


class HrEmployeeDeparture(models.Model):
    _inherit = 'hr.employee.departure'

    @api.model
    def _get_default_departure_reason(self):
        """Dikosongkan. Bawaannya Dipecat, dan itu memengaruhi hak serta surat keterangan karyawannya."""
        return self.env['hr.departure.reason']

    def action_register(self):
        """Saat harinya tiba, akun dan data karyawan ditutup seperti biasa, tetapi aset yang belum diserahkan tetap tercatat pada pemegangnya."""
        departures = self._get_departures_to_archive()
        self.env['hcm.offboarding'].sudo().search([('employee_id', 'in', departures.employee_id.filtered('active').ids), ('state', '=', 'scheduled')])._final_handover()
        held = self.env['hcm.asset.handover'].sudo().search([('employee_id', 'in', departures.employee_id.ids), ('state', '=', 'held')])
        holders = {h.equipment_id: h.employee_id for h in held}
        quiet = {'hcm_handover': True, 'tracking_disable': True, 'mail_notrack': True, 'mail_create_nosubscribe': True}
        held.equipment_id.with_context(**quiet).write({'employee_id': False})
        res = super().action_register()
        for equipment, employee in holders.items():
            equipment.with_context(**quiet).employee_id = employee
        self.env['hcm.offboarding'].sudo().search([('employee_id', 'in', departures.employee_id.ids), ('state', '=', 'scheduled')])._try_finish()
        return res
