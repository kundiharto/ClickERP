from odoo.tests import tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplySteps(SupplyCase):
    """Gudang yang menerima lewat area masuk, atau mengirim lewat area keluar."""

    def finish(self, moves):
        for picking in moves.picking_id.filtered(lambda p: p.state not in ('done', 'cancel')):
            picking.action_assign()
            picking.move_ids.picked = True
            picking.with_context(skip_backorder=True).button_validate()
        self.sync()

    def test_receipt_in_two_steps(self):
        self.warehouse.reception_steps = 'two_steps'
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertEqual(self.state(order), 'ordered')
        self.receive(purchase)
        self.assertEqual((order.order_line.supply_state, order.order_line.supply_open_qty), ('incoming', 0), 'sudah datang, belum di rak')
        inner = self.env['stock.move'].search([('product_id', '=', self.goods.id), ('state', 'not in', ('done', 'cancel')), ('location_dest_id', 'child_of', self.stock.id)])
        self.finish(inner)
        self.assertEqual(order.order_line.supply_state, 'ready')

    def test_delivery_in_two_steps(self):
        self.warehouse.delivery_steps = 'pick_ship'
        order = self.sell({self.goods: 5})
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('open', 5))
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertEqual(self.state(order), 'ordered')
        self.receive(purchase)
        self.assertEqual(order.order_line.supply_state, 'ready')
        self.finish(order.order_line.move_ids)
        self.assertEqual((order.order_line.supply_state, order.order_line.supply_text), ('ready', 'Siap dikirim'), 'sudah diambil, belum berangkat')
        self.finish(order.order_line.move_ids)
        self.assertEqual(order.order_line.supply_state, 'done')
