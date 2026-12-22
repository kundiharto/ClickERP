from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    dedupe_override_mode = fields.Selection([('warn', 'Peringatan saja'), ('require_reason', 'Wajib alasan bila ada kandidat')],
                                            string='Mode override duplikat', config_parameter='clickerp_dedupe.override_mode', default='require_reason')
    dedupe_warn_threshold = fields.Float('Ambang peringatan (kemiripan nama)', config_parameter='clickerp_dedupe.warn_threshold', default=0.60)
    dedupe_high_threshold = fields.Float('Ambang kemiripan tinggi', config_parameter='clickerp_dedupe.high_threshold', default=0.78)
    dedupe_public_email_domains = fields.Char('Domain email publik tambahan', config_parameter='clickerp_dedupe.public_email_domains',
                                              help='Dipisah koma; ditambahkan ke daftar bawaan (gmail.com, yahoo.co.id, …).')
    dedupe_place_provider = fields.Selection([('none', 'Nonaktif (bawaan)'), ('osm_photon', 'OSM Photon (self-hosted)'),
                                              ('google_places', 'Google Places (BYOK)')], string='Penyedia lookup Maps',
                                             config_parameter='clickerp_dedupe.place_provider', default='none')
    dedupe_google_api_key = fields.Char('Google Places API key', config_parameter='clickerp_dedupe.google_places_api_key',
                                        groups='base.group_system', help='Kunci milik Anda sendiri (BYOK). Tidak pernah ditulis ke log.')
    dedupe_google_base_url = fields.Char('Google Places base URL', config_parameter='clickerp_dedupe.google_places_base_url',
                                         default='https://places.googleapis.com')
    dedupe_google_field_mask = fields.Char('Google field mask (details)', config_parameter='clickerp_dedupe.google_places_field_mask',
                                           default='id,displayName,formattedAddress,addressComponents,location,internationalPhoneNumber')
    dedupe_photon_url = fields.Char('URL Photon', config_parameter='clickerp_dedupe.osm_photon_url')
    dedupe_place_country = fields.Char('Negara bawaan (ISO-2)', config_parameter='clickerp_dedupe.place_default_country', default='ID')
    dedupe_place_timeout = fields.Integer('Timeout lookup (detik)', config_parameter='clickerp_dedupe.place_timeout', default=5)
    dedupe_place_rate_limit = fields.Integer('Batas lookup per pengguna per menit', config_parameter='clickerp_dedupe.place_rate_limit', default=20)
