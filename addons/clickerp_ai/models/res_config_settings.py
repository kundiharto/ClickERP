from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_ai_enabled = fields.Boolean('Aktifkan AI', config_parameter='clickerp_ai.enabled', default=True)
    clickerp_ai_model = fields.Char('Model', config_parameter='clickerp_ai.model', default='claude-sonnet-5-5')
    clickerp_ai_api_key = fields.Char(
        'Kunci API (Anthropic)', config_parameter='clickerp_ai.api_key',
        help='Alternatif: variabel lingkungan ANTHROPIC_API_KEY pada server (lebih aman, diprioritaskan).')
