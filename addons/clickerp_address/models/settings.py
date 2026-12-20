from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_address_trgm_threshold = fields.Float('Ambang kemiripan pencarian (pg_trgm)', config_parameter='clickerp_address.trgm_threshold',
                                                   default=0.3, help='0.05–0.95. Lebih kecil = lebih longgar terhadap salah ketik.')
    clickerp_address_external_parser = fields.Boolean('Aktifkan parser eksternal', config_parameter='clickerp_address.external_parser_enabled',
                                                      help='Hanya berpengaruh bila modul penyedia parser eksternal terpasang. Bawaan: nonaktif.')
