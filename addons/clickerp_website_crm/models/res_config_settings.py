from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    website_contact_team_id = fields.Many2one(related='website_id.crm_default_team_id', readonly=False, string='Tim Penjualan Situs')
    website_contact_user_id = fields.Many2one(related='website_id.crm_default_user_id', readonly=False, string='Salesperson Situs')
