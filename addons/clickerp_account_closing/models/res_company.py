from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_month_closing = fields.Boolean('Tutup Bulan')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_month_closing = fields.Boolean(related='company_id.clickerp_month_closing', readonly=False)
