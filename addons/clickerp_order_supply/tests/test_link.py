from odoo.tests import tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyLink(SupplyCase):
    """Kaitan pesanan ke PO: terbentuk sendiri, dan tidak merugikan pelanggan saat PO atau pesanannya berubah."""

    def setUp(self):
        super().setUp()
        self.Link = self.env['clickerp.supply.link']

    def waiting(self, order):
        return order.order_line.move_ids.filtered(lambda m: m.state not in ('done', 'cancel'))

    def linked(self, purchase):
        return purchase.order_line.move_dest_ids | purchase.order_line.move_ids.move_dest_ids

    # ---------------------------------------------------------------- terbentuk sendiri
    def test_named_order_is_linked_on_confirm(self):
        order, other = self.sell({self.goods: 5}), self.sell({self.goods: 5}, days=10)
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertEqual((self.state(order), self.state(other)), ('ordered', 'open'))
        self.assertEqual(purchase.order_line.move_ids.move_dest_ids, order.order_line.move_ids)
        self.assertFalse(purchase.order_line.propagate_cancel or purchase.order_line.move_ids.propagate_cancel)

    def test_typed_draft_is_linked_at_once(self):
        order = self.sell({self.goods: 5, self.cable: 2})
        line = order.order_line.filtered(lambda l: l.product_id == self.goods)
        purchase = self.buy({self.goods: 3}, confirm=False, origin=f'{order.name}, permintaan lisan')
        self.assertEqual((line.supply_text, line.supply_open_qty), ('3 disiapkan, 2 belum diproses', 2), 'tanpa menunggu penjadwal')
        purchase.order_line.with_user(self.supply).product_qty = 5
        self.assertEqual((line.supply_state, line.supply_open_qty), ('preparing', 0))
        purchase.order_line.with_user(self.supply).product_id = self.cable
        self.assertEqual((line.supply_state, (order.order_line - line).supply_state), ('open', 'preparing'))
        purchase.with_user(self.supply).origin = False
        self.assertEqual((order.order_line - line).supply_state, 'open')

    def test_deleting_the_draft_line_returns_the_need(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, confirm=False, origin=order.name)
        self.assertEqual(order.order_line.supply_state, 'preparing')
        purchase.order_line.with_user(self.supply).unlink()
        self.assertEqual((order.order_line.supply_state, self.waiting(order).state), ('open', 'confirmed'))

    def test_switch_off_links_nothing(self):
        self.company.supply_link_origin = False
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertFalse(self.linked(purchase))
        self.assertEqual(self.state(order), 'incoming')

    def test_unnamed_purchase_serves_waiting_orders_only_when_asked(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, confirm=False)
        self.assertFalse(self.linked(purchase))
        purchase.button_cancel()
        self.company.supply_link_waiting = True
        self.assertEqual(self.linked(self.buy({self.goods: 5}, confirm=False)), order.order_line.move_ids)

    def test_goods_already_on_hand_are_not_tied_to_the_purchase(self):
        self.have(self.goods, 5)
        order = self.sell({self.goods: 5})
        self.assertFalse(self.linked(self.buy({self.goods: 5}, origin=order.name)))
        self.assertEqual(self.state(order), 'ready')

    def test_approval_step_keeps_the_link(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, confirm=False, origin=order.name)
        purchase.state = 'to approve'
        self.assertEqual(self.state(order), 'preparing')
        purchase.button_approve(force=True)
        self.assertEqual(self.state(order), 'ordered')

    # ---------------------------------------------------------------- jumlah
    def test_two_orders_share_one_line(self):
        later, sooner = self.sell({self.goods: 4}, days=40), self.sell({self.goods: 5}, days=20)
        purchase = self.buy({self.goods: 9}, origin=f'{later.name}, {sooner.name}')
        self.assertEqual((self.state(later), self.state(sooner)), ('ordered', 'ordered'))
        self.receive(purchase, 5)
        self.assertEqual((sooner.order_line.supply_state, later.order_line.supply_state), ('ready', 'ordered'))
        self.receive(purchase)
        self.assertEqual(later.order_line.supply_state, 'ready')

    def test_small_purchase_serves_the_nearest_schedule(self):
        later, sooner = self.sell({self.goods: 5}, days=40), self.sell({self.goods: 5}, days=20)
        self.buy({self.goods: 7}, origin=f'{later.name}, {sooner.name}')
        self.sync()
        self.assertEqual(sooner.order_line.supply_state, 'ordered')
        self.assertEqual((later.order_line.supply_state, later.order_line.supply_open_qty), ('open', 3))
        self.assertEqual(sum(self.waiting(later).mapped('product_qty')), 5)

    def test_dozen_and_unit(self):
        order = self.sell({self.goods: 1}, order_line=[(0, 0, {'product_id': self.goods.id, 'product_uom_qty': 1, 'product_uom_id': self.env.ref('uom.product_uom_dozen').id, 'price_unit': 100})])
        purchase = self.buy({self.goods: 12}, origin=order.name)
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('ordered', 0))
        self.receive(purchase)
        self.assertEqual(order.order_line.supply_state, 'ready')

    # ---------------------------------------------------------------- pengaman
    def test_cancelled_purchase_keeps_the_delivery(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        purchase.with_user(self.supply).button_cancel()
        self.assertEqual((purchase.state, self.waiting(order).mapped('state')), ('cancel', ['confirmed']))
        self.assertEqual((order.order_line.supply_state, order.order_line.supply_open_qty), ('open', 5))
        note = purchase.activity_ids
        self.assertEqual((len(note), note.user_id), (1, self.supply))
        self.assertIn(order.name, note.note)
        self.assertFalse(self.linked(purchase).filtered(lambda m: m.state != 'cancel'))

    def test_the_allocation_button_is_as_safe(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5})
        self.env['stock.allocation.report'].action_assign(purchase.picking_ids.move_ids.ids, order.order_line.move_ids.ids, 5)
        purchase.picking_ids.action_cancel()
        self.assertEqual(self.waiting(order).state, 'confirmed', 'penerimaan yang dibatalkan juga tidak membatalkan pengiriman')

    def test_cancel_draft_confirm_again(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        purchase.button_cancel()
        purchase.button_draft()
        self.assertEqual(order.order_line.supply_state, 'preparing')
        purchase.button_confirm()
        self.assertEqual(self.state(order), 'ordered')
        self.assertEqual(len(self.waiting(order).move_orig_ids.filtered(lambda m: m.state != 'cancel')), 1)

    def test_order_quantity_changes(self):
        order = self.sell({self.goods: 3})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        for qty in (2, 5):
            order.order_line.product_uom_qty = qty
            moves = self.waiting(order)
            self.assertEqual((sum(moves.mapped('product_qty')), set(moves.mapped('location_dest_id.usage'))), (qty, {'customer'}))
            self.assertEqual(self.state(order), 'ordered')
        self.assertEqual(sum(purchase.order_line.move_ids.filtered(lambda m: m.state != 'cancel').mapped('product_qty')), 5)
        order.order_line.product_uom_qty = 8
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('open', 3))

    def test_cancelled_order_frees_the_receipt(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        order._action_cancel()
        self.assertEqual(purchase.picking_ids.state, 'assigned')
        self.assertFalse(self.linked(purchase))
        self.assertFalse(order.order_line.supply_state)

    def test_other_stock_is_offered(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.have(self.goods, 4)
        self.assertFalse(self.Link._releasable_moves(self.company) & self.waiting(order), 'stoknya belum cukup')
        self.have(self.goods, 1)
        self.sync()
        self.assertEqual(order.order_line.supply_state, 'ordered')
        self.assertEqual(self.Link._releasable_moves(self.company) & self.waiting(order), self.waiting(order))
        self.company.supply_release_auto = True
        self.assertEqual(self.state(order), 'ready')
        self.assertFalse(self.linked(purchase))

    def test_smaller_purchase_leaves_the_rest_to_another_draft(self):
        order = self.sell({self.goods: 5})
        first = self.buy({self.goods: 5}, origin=order.name)
        first.order_line.product_qty = 3
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('open', 2))
        second = self.buy({self.goods: 2}, confirm=False, origin=order.name)
        self.assertEqual(order.order_line.supply_text, f'3 dipesan, 2 disiapkan · tiba {self.short(5)}')
        second.order_line.product_qty = 1
        self.assertEqual(order.order_line.supply_open_qty, 1)
        second.order_line.product_qty = 2
        second.button_confirm()
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('ordered', 0))

    def test_order_confirmed_after_the_purchase_was_typed(self):
        order = self.sell({self.goods: 5}, confirm=False)
        self.buy({self.goods: 5}, confirm=False, origin=order.name)
        order.action_confirm()
        self.assertEqual(self.state(order), 'preparing')

    def test_draft_from_before_the_module_is_linked_on_confirm(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, confirm=False, origin=order.name)
        self.Link._unlink(order.order_line.move_ids)
        purchase.button_confirm()
        self.assertEqual(self.state(order), 'ordered')

    def test_refused_remainder_becomes_a_need_again(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        picking = purchase.picking_ids
        picking.move_ids.quantity = 3
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids).button_validate()
        self.sync()
        self.assertEqual((order.order_line.supply_text, order.order_line.supply_open_qty), ('3 siap, 2 belum diproses', 2))
        self.assertNotIn('cancel', order.order_line.move_ids.mapped('state'))

    def test_arrival_wakes_the_status(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        triggers = self.env['ir.cron.trigger'].sudo().search([('cron_id', '=', self.env.ref('clickerp_roles.ir_cron_ready_date').id)])
        triggers.unlink()
        purchase.picking_ids.move_ids.picked = True
        purchase.picking_ids.button_validate()
        self.assertTrue(self.env['ir.cron.trigger'].sudo().search_count([('cron_id', '=', self.env.ref('clickerp_roles.ir_cron_ready_date').id)]))
