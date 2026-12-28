from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyReview(SupplyCase):
    """Keadaan yang ditemukan saat tinjauan: penerimaan sebagian, sisa kiriman, beberapa gudang, dan jalan belakang."""

    def waiting(self, order):
        return order.order_line.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and m.location_dest_id.usage == 'customer')

    def demand(self, order):
        return sum(self.waiting(order).mapped('product_qty'))

    def returns(self, order):
        return order.order_line.move_ids.filtered(lambda m: m.location_id.usage == 'customer' and m.state != 'cancel')

    # ---------------------------------------------------------------- penerimaan sebagian
    def test_cancel_after_a_partial_arrival_keeps_the_ordered_quantity(self):
        first, second = self.sell({self.goods: 5}, days=20), self.sell({self.goods: 4}, days=40)
        purchase = self.buy({self.goods: 9}, origin=f'{first.name}, {second.name}')
        self.receive(purchase, 5)
        purchase.button_cancel()
        self.sync()
        self.assertEqual((self.demand(first), self.demand(second)), (5, 4))
        self.assertEqual((first.order_line.supply_state, second.order_line.supply_state, second.order_line.supply_open_qty), ('ready', 'open', 4))

    def test_smaller_purchase_after_a_partial_arrival(self):
        first, second = self.sell({self.goods: 5}, days=20), self.sell({self.goods: 4}, days=40)
        purchase = self.buy({self.goods: 9}, origin=f'{first.name}, {second.name}')
        self.receive(purchase, 5)
        purchase.order_line.product_qty = 7
        self.sync()
        self.assertEqual((self.demand(first), self.demand(second)), (5, 4))
        self.assertEqual(second.order_line.supply_open_qty, 2)

    def half_delivered(self):
        order = self.sell({self.goods: 10})
        purchase = self.buy({self.goods: 10}, origin=order.name)
        self.receive(purchase, 4)
        self.ship(order)
        self.assertEqual((order.order_line.qty_delivered, self.demand(order), order.order_line.supply_state), (4, 6, 'ordered'))
        return order, purchase

    def test_the_rest_can_be_taken_from_stock(self):
        order, _purchase = self.half_delivered()
        self.have(self.goods, 6)
        self.sync()
        self.env['clickerp.supply.release'].with_user(self.supply).search([('order_name', '=', order.name)]).action_take_from_stock()
        self.assertEqual((order.order_line.supply_text, sum(self.waiting(order).mapped('quantity'))), ('4 terkirim, 6 siap', 6))

    def test_smaller_order_after_a_partial_delivery(self):
        order, _purchase = self.half_delivered()
        order.order_line.product_uom_qty = 7
        self.assertFalse(self.returns(order))
        self.assertEqual((self.demand(order), self.state(order)), (3, 'ordered'))

    def test_smaller_order_after_everything_arrived(self):
        order = self.sell({self.goods: 5})
        self.receive(self.buy({self.goods: 5}, origin=order.name))
        order.order_line.product_uom_qty = 3
        self.assertFalse(self.returns(order))
        self.assertEqual((self.demand(order), self.state(order)), (3, 'ready'))

    # ---------------------------------------------------------------- jangan dipesan dua kali
    def test_need_does_not_come_back_after_the_draft(self):
        order = self.sell({self.goods: 10})
        self.buy({self.goods: 4})
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('open', 6))
        need = self.env['clickerp.supply.need'].with_user(self.supply).search([('order_name', '=', order.name)])
        need.action_create_rfq()
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('preparing', 0))

    def test_draft_follows_the_remaining_delivery(self):
        self.have(self.goods, 4)
        order = self.sell({self.goods: 10})
        purchase = self.buy({self.goods: 6}, confirm=False, origin=order.name)
        self.ship(order)
        self.assertEqual((order.order_line.supply_text, order.order_line.supply_open_qty), ('4 terkirim, 6 disiapkan', 0))
        purchase.button_confirm()
        self.assertEqual(self.state(order), 'ordered')

    # ---------------------------------------------------------------- jalan belakang
    def test_suggestions_are_not_readable_through_defaults(self):
        self.company.supply_link_origin = False
        order = self.sell({self.goods: 5})
        self.buy({self.goods: 5}, origin=order.name)
        for user in (self.sales, self.supply, new_test_user(self.env, 'portal.pasok@example.com', groups='base.group_portal')):
            with self.assertRaises(AccessError):
                self.env['clickerp.supply.backfill'].with_user(user).default_get(['line_ids'])

    def test_purchase_number_is_not_shared_with_the_order(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertEqual(self.state(order), 'ordered')
        self.assertNotIn(purchase.name, order.stock_reference_ids.mapped('name') + self.waiting(order).reference_ids.mapped('name'))
        self.assertNotIn(purchase.name, order.picking_ids.reference_ids.mapped('name'))

    # ---------------------------------------------------------------- gudang, produksi, dan rute lain
    def test_goods_for_another_warehouse_are_not_promised(self):
        other = self.env['stock.warehouse'].create({'name': 'Gudang Dua', 'code': 'GD2', 'company_id': self.company.id})
        order = self.sell({self.goods: 5}, warehouse_id=other.id)
        purchase = self.buy({self.goods: 5}, origin=order.name)
        self.assertFalse(purchase.order_line.move_ids.move_dest_ids)
        self.assertEqual((self.state(order), order.order_line.supply_open_qty), ('open', 5))
        self.env['clickerp.supply.need'].with_user(self.supply).search([('order_name', '=', order.name)]).action_create_rfq()
        draft = self.env['purchase.order'].search([('origin', '=', order.name), ('state', '=', 'draft')])
        self.assertEqual((draft.picking_type_id.warehouse_id, self.state(order)), (other, 'preparing'))

    def test_production_still_allocates_its_own_output(self):
        maker = self.person('Produksi Uji', 'role_production_manager')
        order = self.sell({self.goods: 5})
        production = self.env['mrp.production'].create({'product_id': self.goods.id, 'product_qty': 5})
        production.action_confirm()
        report = self.env['stock.allocation.report'].with_user(maker)
        self.assertTrue(report.get_report_data({'context': {'active_model': 'mrp.production', 'active_ids': production.ids}})['product_lines'])
        try:
            report.action_assign(production.move_finished_ids.ids, order.order_line.move_ids.ids, 5)
        except AccessError as error:
            self.assertNotIn('diatur oleh Pembelian', str(error), 'pembatasannya hanya untuk barang dari PO')

    def test_order_made_to_order_is_left_to_the_standard(self):
        mto = self.env.ref('stock.route_warehouse0_mto')
        mto.write({'active': True, 'product_selectable': True})
        buy = self.env.ref('purchase_stock.route_warehouse0_buy')
        buy.product_selectable = True
        product = self.item('Barang MTO', route_ids=[(6, 0, [mto.id, buy.id])])
        order = self.sell({product: 10})
        purchase = self.env['purchase.order'].search([('order_line.product_id', '=', product.id)])
        purchase.button_confirm()
        self.assertEqual(self.state(order), 'ordered')
        order.order_line.product_uom_qty = 8
        self.assertFalse(self.returns(order))
        self.assertEqual(self.demand(order), 8)

    def test_two_open_receipts_of_one_purchase(self):
        first, second = self.sell({self.goods: 5}, days=20), self.sell({self.goods: 5}, days=40)
        purchase = self.buy({self.goods: 10}, origin=f'{first.name}, {second.name}')
        move = purchase.order_line.move_ids
        half = self.env['stock.move'].create(move._split(5))
        half.picking_id = move.picking_id.copy({'move_ids': [], 'move_line_ids': []})
        half._action_confirm(merge=False)
        second.order_line.product_uom_qty = 4
        self.assertEqual((self.state(first), self.state(second), second.order_line.supply_open_qty), ('ordered', 'ordered', 0))
        self.assertTrue(self.waiting(second).move_orig_ids)
        self.assertEqual((self.demand(first), self.demand(second)), (5, 4))

    # ---------------------------------------------------------------- pembatalan
    def test_merged_purchases_never_cancel_the_delivery(self):
        self.company.supply_link_origin = False
        order = self.sell({self.goods: 5})
        self.sync()
        self.env['clickerp.supply.need'].with_user(self.supply).search([('order_name', '=', order.name)]).action_create_rfq()
        draft = self.env['purchase.order'].search([('origin', '=', order.name), ('state', '=', 'draft')])
        draft.order_line.propagate_cancel = True        # seperti baris tujuan penggabungan
        draft.order_line.with_user(self.supply).unlink()
        self.assertEqual((self.demand(order), self.state(order)), (5, 'open'))

    def test_buyer_hears_about_the_cancelled_order(self):
        order, other = self.sell({self.goods: 5}), self.sell({self.cable: 5})
        draft, firm = self.buy({self.goods: 5}, confirm=False, origin=order.name), self.buy({self.cable: 5}, origin=other.name)
        for sale, purchase in ((order, draft), (other, firm)):
            sale._action_cancel()
            self.assertEqual((purchase.activity_ids.user_id, len(purchase.activity_ids)), (self.supply, 1))
            self.assertIn(sale.name, purchase.activity_ids.note)

    # ---------------------------------------------------------------- teks
    def test_short_delivery_is_not_called_complete(self):
        self.have(self.goods, 6)
        order = self.sell({self.goods: 10})
        picking = order.picking_ids
        picking.move_ids.quantity = 6
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids).button_validate()
        self.sync()
        self.assertEqual((order.order_line.supply_state, order.order_line.supply_text), ('done', '6 dari 10 terkirim'))

    def test_large_quantity_is_written_in_full(self):
        self.have(self.goods, 1234567)
        order = self.sell({self.goods: 1234569.5})
        self.sync()
        self.assertIn('1234567 siap', order.order_line.supply_text)

    def test_urgent_delivery_goes_first(self):
        early, urgent = self.sell({self.goods: 5}, days=20), self.sell({self.goods: 5}, days=40)
        purchase = self.buy({self.goods: 10}, origin=f'{early.name}, {urgent.name}')
        urgent.order_line.move_ids.priority = '1'
        self.receive(purchase, 5)
        self.assertEqual((early.order_line.supply_state, urgent.order_line.supply_state), ('ordered', 'ready'))
