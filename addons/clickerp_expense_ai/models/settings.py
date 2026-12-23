from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_receipt_mode = fields.Selection(
        [('no', 'Jangan dibaca'), ('manual', 'Dibaca saat tombol Baca Struk diklik'), ('auto', 'Dibaca otomatis saat struk diunggah')],
        'Baca Struk Pengeluaran', default='manual', required=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_receipt_mode = fields.Selection(
        related='company_id.clickerp_receipt_mode', readonly=False,
        help='Foto struk dikirim ke penyedia AI yang diatur di Pengaturan AI. Isian yang sudah diketik karyawan tidak ditimpa.')
    clickerp_receipt_no_vision = fields.Boolean(compute='_compute_clickerp_receipt_no_vision')

    @api.depends('company_id')
    def _compute_clickerp_receipt_no_vision(self):
        self.clickerp_receipt_no_vision = not self.env['clickerp.ai.service'].supports_images()
