from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    group_inquiry_chat = fields.Boolean('Ambil Inquiry dari WhatsApp', group='clickerp_pi_core.group_pi_sales', implied_group='clickerp_inquiry_chat.group_inquiry_chat')
