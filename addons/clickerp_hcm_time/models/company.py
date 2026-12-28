"""Jenis kehadiran perusahaan mengikuti negaranya. Aturan lembur suatu negara hanya mengenali jenis kehadiran negara itu sendiri."""
from odoo import api, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.depends('country_id')
    def _compute_attendance_work_entry_type_id(self):
        super()._compute_attendance_work_entry_type_id()
        # Bawaannya tidak mengganti jenis milik negara lama, misalnya pada basis data baru yang negaranya baru diisi.
        for company in self:
            current, country = company.attendance_work_entry_type_id, company.country_id
            if country and current.country_id and current.country_id != country:
                own = self.env['hr.work.entry.type'].sudo().search([('count_as', '=', 'working_time'), ('code', '=', current.code), ('country_id', '=', country.id)], limit=1)
                if own:
                    company.attendance_work_entry_type_id = own
