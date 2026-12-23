from odoo import fields, models


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.ownership.mixin']
    _ownership_source_field = 'source_id'
    _ownership_triggers = ('partner_id', 'team_id')


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'clickerp.ownership.mixin']
    _ownership_source_field = 'lead_source_id'
    _ownership_triggers = ('parent_id',)

    lead_source_id = fields.Many2one('utm.source', 'Sumber Lead', copy=False, index='btree_not_null', ondelete='restrict',
                                     help='Dari mana pelanggan ini pertama kali datang. Terkunci setelah disimpan.')


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.ownership.mixin']
    _ownership_triggers = ('partner_id',)
