"""Jalan pintas dari proyek, peluang, dan pesanan. Isiannya ikut terbawa."""
from odoo import api, fields, models


class BondSource(models.AbstractModel):
    _name = 'clickerp.tender.bond.source'
    _description = 'Dokumen yang Punya Jaminan'

    _bond_link = None

    bond_count = fields.Integer('Jaminan', compute='_compute_bond_count')

    @api.depends_context('uid')
    def _compute_bond_count(self):
        """Hanya yang boleh dibaca orang ini."""
        Bond = self.env['clickerp.tender.bond']
        found = dict(Bond._read_group([(self._bond_link, 'in', self._origin.ids)], [self._bond_link], ['__count'])) if Bond.has_access('read') else {}
        for rec in self:
            rec.bond_count = found.get(rec._origin, 0)

    def action_open_bonds(self):
        self.ensure_one()
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Jaminan Tender'), 'res_model': 'clickerp.tender.bond', 'domain': [(self._bond_link, '=', self.id)], 'views': [(False, 'list'), (False, 'form')], 'context': self._bond_defaults()}
        return action if self.bond_count else {**action, 'views': [(False, 'form')]}

    def action_new_bond(self):
        """Jaminan baru dari dokumen ini, juga bila tendernya tidak dicatat sebagai Proyek Pasar."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Catat Jaminan Tender'), 'res_model': 'clickerp.tender.bond', 'views': [(False, 'form')], 'context': self._bond_defaults()}

    def _bond_defaults(self):
        return {f'default_{self._bond_link}': self.id, 'default_company_id': (self.company_id or self.env.company).id}


class MarketProject(models.Model):
    _name = 'clickerp.market.project'
    _inherit = ['clickerp.market.project', 'clickerp.tender.bond.source']

    _bond_link = 'project_id'


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.tender.bond.source']

    _bond_link = 'lead_id'

    def _bond_defaults(self):
        return {**super()._bond_defaults(), 'default_project_id': self.market_project_id.id}


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.tender.bond.source']

    _bond_link = 'order_id'

    def _bond_defaults(self):
        return {**super()._bond_defaults(), 'default_project_id': self.market_project_id.id, 'default_lead_id': self.opportunity_id.id, 'default_currency_id': self.currency_id.id}
