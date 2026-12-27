from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    vendor_claim_days = fields.Integer('Ingatkan Klaim Pemasok Setelah (hari)', default=7)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    vendor_claim_days = fields.Integer(related='company_id.vendor_claim_days', readonly=False)
