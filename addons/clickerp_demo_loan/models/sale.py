from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    demo_line_id = fields.Many2one('clickerp.demo.loan.line', readonly=True, copy=False, index='btree_not_null', ondelete='set null')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _action_confirm(self):
        res = super()._action_confirm()
        for line in self.sudo().order_line.filtered(lambda l: l.demo_line_id.loan_id.state == 'out'):
            line._deliver_demo_unit()
        return res


class SaleOrderLineDelivery(models.Model):
    _inherit = 'sale.order.line'

    def _quote_ready_qty(self):
        """Unitnya sudah di tangan pelanggan, jadi memang siap."""
        demo = self.sudo().demo_line_id
        held = sum(demo.loan_id._outside_lots(demo).values()) if demo.loan_id.state == 'out' else 0
        return self.product_uom_qty if held and self._quote_product_qty() <= held else super()._quote_ready_qty()

    def _deliver_demo_unit(self):
        """Yang sudah di pelanggan dikeluarkan dari lokasi pinjaman; sisanya tetap diambil dari gudang seperti biasa."""
        self.ensure_one()
        demo = self.demo_line_id
        loan, unit = demo.loan_id, self.product_id.uom_id
        place, lots = loan._place(), loan._outside_lots(demo)
        moves = self.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and m.product_id == self.product_id)
        qty = min(sum(lots.values()), self._quote_product_qty())
        if not moves or unit.compare(qty, 0) <= 0:
            return
        warehouse, customer = self.order_id.warehouse_id, self.order_id.partner_shipping_id
        final = moves.filtered(lambda m: m.location_dest_id.usage == 'customer')[:1]
        target = final.location_dest_id or customer.property_stock_customer
        template = final or moves[:1]
        picking = self.env['stock.picking'].create({'picking_type_id': warehouse.out_type_id.id, 'partner_id': customer.id, 'location_id': place.id, 'location_dest_id': target.id, 'origin': self.order_id.name,
                                                    'company_id': self.company_id.id, 'demo_loan_id': loan.id, 'scheduled_date': template.date})
        out = template.copy({'picking_id': picking.id, 'picking_type_id': warehouse.out_type_id.id, 'product_uom_qty': unit._compute_quantity(qty, template.uom_id), 'location_id': place.id, 'location_dest_id': target.id,
                             'move_orig_ids': [], 'move_dest_ids': [], 'procure_method': 'make_to_stock', 'demo_line_id': demo.id, 'sale_line_id': self.id, 'origin': self.order_id.name})
        for _step, group in moves.grouped(lambda m: (m.location_id, m.location_dest_id)).items():
            left = qty
            for move in group:
                gone = min(left, move.product_qty)
                left -= gone
                if unit.compare(gone, move.product_qty) >= 0:
                    move._action_cancel()
                elif gone:
                    move._do_unreserve()
                    move.product_uom_qty -= unit._compute_quantity(gone, move.uom_id)
                    move._action_assign()
        out._action_confirm(merge=False)
        loan._reserve(out, place, lots)
