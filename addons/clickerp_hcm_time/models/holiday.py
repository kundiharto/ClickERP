from odoo import fields, models


class ResourceCalendarLeaves(models.Model):
    _inherit = 'resource.calendar.leaves'

    hcm_kind = fields.Selection([('national', 'Libur Nasional'), ('joint', 'Cuti Bersama'), ('company', 'Libur Perusahaan')], 'Jenis Libur')
    hcm_source = fields.Char('Dasar', help='Surat keputusan atau pengumuman yang menjadi dasarnya.')
