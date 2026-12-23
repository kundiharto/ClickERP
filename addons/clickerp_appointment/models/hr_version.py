from odoo import fields, models


class HrVersion(models.Model):
    _inherit = 'hr.version'

    # Karyawan yang dibuat pengguna tanpa zona waktu (impor, integrasi) mengikuti zona perusahaan, bukan 'UTC'.
    tz = fields.Selection(default=lambda self: self.env.company._clickerp_default_tz())
