"""Riwayat klaim dibuka dari pelanggan dan dari produknya."""
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    warranty_claim_count = fields.Integer('Klaim Garansi', compute='_compute_warranty_claim_count')

    @api.depends_context('uid')
    def _compute_warranty_claim_count(self):
        Ticket = self.env['clickerp.helpdesk.ticket']
        may = Ticket.has_access('read') and not self.env.user.share
        for rec in self:
            rec.warranty_claim_count = Ticket.search_count(rec._warranty_claim_domain()) if may and rec._origin else 0

    def _warranty_claim_domain(self):
        return [('claim_result', '!=', False), ('partner_id', 'child_of', self._origin.commercial_partner_id.ids)]

    def action_warranty_claims(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_warranty.action_claims'), 'domain': self._warranty_claim_domain(), 'context': {}}


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    warranty_claim_count = fields.Integer('Klaim Garansi', compute='_compute_warranty_claim_count')

    @api.depends_context('uid')
    def _compute_warranty_claim_count(self):
        Ticket, counts = self.env['clickerp.helpdesk.ticket'], {}
        if Ticket.has_access('read') and not self.env.user.share:
            for product, count in Ticket._read_group([('claim_result', '!=', False), ('product_id.product_tmpl_id', 'in', self.ids)], ['product_id'], ['__count']):
                counts[product.product_tmpl_id.id] = counts.get(product.product_tmpl_id.id, 0) + count
        for rec in self:
            rec.warranty_claim_count = counts.get(rec._origin.id, 0)

    def action_warranty_claims(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_warranty.action_claims'), 'domain': [('claim_result', '!=', False), ('product_id.product_tmpl_id', '=', self.id)], 'context': {}}


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def action_warranty_claims(self):
        """Layar varian mewarisi tombol produknya; jumlah di tombolnya juga per produk."""
        self.ensure_one()
        return self.product_tmpl_id.action_warranty_claims()
