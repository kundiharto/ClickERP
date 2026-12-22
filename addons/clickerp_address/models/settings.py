from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_address_trgm_threshold = fields.Float('Ambang kemiripan pencarian (pg_trgm)', config_parameter='clickerp_address.trgm_threshold',
                                                   default=0.3, help='0.05–0.95. Lebih kecil = lebih longgar terhadap salah ketik.')
    clickerp_address_external_parser = fields.Boolean('Urai alamat dengan AI', config_parameter='clickerp_address.external_parser_enabled',
                                                      help='Menampilkan tombol “Urai dengan AI” pada Tempel alamat. Teks alamat dikirim ke penyedia AI yang diatur di ClickERP AI. Bawaan: nonaktif.')
