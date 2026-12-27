from odoo import api, fields, models
from odoo.exceptions import UserError

from .po_match import STATES


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    po_match_ids = fields.One2many('clickerp.po.match', 'order_id', 'Pencocokan PO')
    po_match_state = fields.Selection(STATES, 'Hasil Cocokkan PO', compute='_compute_po_match_state', compute_sudo=True)

    @api.depends('po_match_ids.state')
    def _compute_po_match_state(self):
        for order in self:
            order.po_match_state = order.po_match_ids.sorted('id')[-1:].state

    def action_match_po(self):
        """Buka pemeriksaan yang belum selesai, atau mulai yang baru terhadap versi yang dipegang pelanggan."""
        self.ensure_one()
        self.check_access('write')
        version = self.version_ids.sorted('revision')[-1:]
        if self.state not in ('sent', 'sale') or not version:
            raise UserError(self.env._('Kirim penawarannya dulu, supaya ada versi yang bisa dibandingkan dengan PO pelanggan.'))
        match = self.po_match_ids.filtered(lambda m: m.state == 'draft' and m.version_id == version)[:1] or \
            self.env['clickerp.po.match'].create({'order_id': self.id, 'version_id': version.id, 'po_number': self.client_order_ref})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Cocokkan PO'), 'res_model': match._name, 'res_id': match.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_view_po_matches(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_po_match.action_po_match'), 'domain': [('order_id', '=', self.id)]}
