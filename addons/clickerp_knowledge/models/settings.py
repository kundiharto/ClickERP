from odoo import fields, models

from .article import ACCESS


class ResCompany(models.Model):
    _inherit = 'res.company'

    knowledge_access = fields.Selection(ACCESS, 'Akses Artikel Knowledge Baru', default='write', required=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    knowledge_access = fields.Selection(related='company_id.knowledge_access', readonly=False, required=True)
