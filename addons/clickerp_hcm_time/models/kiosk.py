from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    hcm_kiosk_warning = fields.Char(compute='_compute_hcm_kiosk_warning')

    @api.depends('attendance_kiosk_mode', 'attendance_kiosk_use_pin', 'company_id')
    def _compute_hcm_kiosk_warning(self):
        """Pemilihan nama dari daftar hanya aman bila tiap orang punya PIN sendiri."""
        for settings in self:
            settings.hcm_kiosk_warning = False
            if settings.attendance_kiosk_mode == 'barcode':
                continue
            if not settings.attendance_kiosk_use_pin:
                settings.hcm_kiosk_warning = self.env._('Tanpa PIN, siapa pun bisa memilih nama orang lain dari daftar kios. Nyalakan PIN di sini.')
                continue
            missing = self.env['hr.employee'].sudo().search_count([('company_id', '=', settings.company_id.id), ('pin', 'in', (False, ''))])
            if missing:
                settings.hcm_kiosk_warning = self.env._('%s karyawan belum punya PIN, jadi tidak bisa absen dengan memilih namanya. Isi di Karyawan ▸ Manajemen, tab Pengaturan.', missing)
