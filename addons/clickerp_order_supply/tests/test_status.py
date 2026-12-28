from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyStatus(SupplyCase):
    """Status tiap barang di pesanan, dari belum diproses sampai terkirim. Kaitannya diisi langsung lewat kolom bawaan."""

    def tie(self, purchase, order):
        """Kaitan PO draf, seperti yang dibuat layanan kaitan."""
        for line in purchase.order_line:
            line.write({'propagate_cancel': False, 'move_dest_ids': [(4, m.id) for m in order.order_line.move_ids if m.product_id == line.product_id]})

    def test_stages_follow_the_purchase(self):
        order = self.sell({self.goods: 5})
        line = order.order_line
        self.assertEqual((self.state(order), line.supply_open_qty, line.supply_text), ('open', 5, 'Belum diproses'))
        purchase = self.buy({self.goods: 5}, confirm=False)
        self.tie(purchase, order)
        self.assertEqual((self.state(order), line.supply_open_qty, line.supply_text), ('preparing', 0, 'Disiapkan Pembelian'))
        purchase.button_confirm()
        self.assertEqual((self.state(order), line.supply_date, line.supply_text), ('ordered', self.day(5), f'Dipesan · tiba {self.short(5)}'))
        self.receive(purchase)
        self.assertEqual((line.supply_state, line.supply_text, line.supply_date), ('ready', 'Siap dikirim', False))
        self.ship(order)
        self.assertEqual((line.supply_state, line.supply_text), ('done', 'Terkirim'))

    def test_unlinked_arrival_is_only_expected(self):
        order = self.sell({self.goods: 5})
        self.buy({self.goods: 5})
        self.assertEqual((self.state(order), order.order_line.supply_text), ('incoming', f'Menunggu stok masuk · tiba {self.short(5)}'))
        self.assertFalse(order.order_line.supply_open_qty)

    def test_split_quantity_is_told(self):
        self.have(self.goods, 4)
        order = self.sell({self.goods: 10})
        self.assertEqual((self.state(order), order.order_line.supply_text, order.order_line.supply_open_qty), ('open', '4 siap, 6 belum diproses', 6))
        purchase = self.buy({self.goods: 6}, days=8)
        self.env['stock.allocation.report'].action_assign(purchase.picking_ids.move_ids.ids, order.order_line.move_ids.ids, 6)
        self.assertEqual((self.state(order), order.order_line.supply_text), ('ordered', f'4 siap, 6 dipesan · tiba {self.short(8)}'))

    def test_one_draft_is_shared_by_the_nearest_schedule(self):
        later, sooner = self.sell({self.goods: 5}, days=40), self.sell({self.goods: 5}, days=20)
        purchase = self.buy({self.goods: 7}, confirm=False)
        self.tie(purchase, later | sooner)
        self.assertEqual((self.state(sooner), later.order_line.supply_text), ('preparing', '2 disiapkan, 3 belum diproses'))

    def test_overdue_arrival_is_not_promised_again(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5})
        self.env['stock.allocation.report'].action_assign(purchase.picking_ids.move_ids.ids, order.order_line.move_ids.ids, 5)
        purchase.order_line.date_planned = self.moment(-3)
        self.sync()
        self.assertEqual(order.order_line.supply_text, f'Dipesan · {self.short(-3)}, belum datang')

    def test_made_item_says_making(self):
        order = self.sell({self.goods: 5})
        production = self.env['mrp.production'].create({'product_id': self.goods.id, 'product_qty': 5, 'date_start': self.moment(3)})
        production.action_confirm()
        order.order_line.move_ids.write({'move_orig_ids': [(4, m.id) for m in production.move_finished_ids], 'procure_method': 'make_to_order'})
        self.assertEqual(self.state(order), 'making')

    def test_kit_uses_its_components(self):
        kit = self.env['product.product'].create({'name': 'Paket Uji', 'is_storable': True})
        self.env['mrp.bom'].create({'product_tmpl_id': kit.product_tmpl_id.id, 'type': 'phantom', 'bom_line_ids': [
            (0, 0, {'product_id': self.goods.id, 'product_qty': 1}), (0, 0, {'product_id': self.cable.id, 'product_qty': 2})]})
        self.have(self.goods, 3)
        order = self.sell({kit: 3})
        self.assertEqual((self.state(order), order.order_line.supply_text), ('open', 'Belum diproses'))
        self.assertEqual({m.product_id: m.supply_open_qty for m in order.order_line.move_ids}, {self.goods: 0, self.cable: 6})
        self.have(self.cable, 6)
        order.picking_ids.action_assign()
        self.assertEqual((self.state(order), order.order_line.supply_text), ('ready', 'Siap dikirim'))

    def test_service_has_no_state(self):
        service = self.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service'})
        order = self.sell({service: 1, self.goods: 1})
        self.assertEqual((self.state(order, service), self.state(order, self.goods)), (False, 'open'))

    def test_order_label_when_draft(self):
        order = self.sell({self.goods: 5, self.cable: 2})
        purchase = self.buy({self.goods: 5}, confirm=False)
        self.tie(purchase, order)
        self.sync()
        self.assertEqual(order.ready_label, 'Belum dipesan', 'kabelnya belum diproses')
        self.tie(self.buy({self.cable: 2}, confirm=False), order)
        self.sync()
        self.assertEqual(order.ready_label, 'Disiapkan Pembelian')

    def test_cancelled_order_clears_it(self):
        order = self.sell({self.goods: 5})
        self.assertEqual(self.state(order), 'open')
        order._action_cancel()
        self.assertFalse(self.state(order))
        self.assertFalse(order.order_line.move_ids.filtered('supply_open_qty'))

    def test_only_the_system_writes_it(self):
        order = self.sell({self.goods: 5}, confirm=False)
        for name, value in (('supply_state', 'done'), ('supply_text', 'Terkirim'), ('supply_date', self.day()), ('supply_open_qty', 0)):
            with self.assertRaises(AccessError):
                order.order_line.with_user(self.sales).write({name: value})

    def test_sales_opens_the_order_from_the_list(self):
        order = self.sell({self.goods: 5})
        self.sync()
        action = self.env.ref('clickerp_order_supply.action_order_line_supply').with_user(self.sales).sudo().read(['domain', 'res_model'])[0]
        lines = self.env[action['res_model']].with_user(self.sales).search([('supply_state', 'not in', (False, 'done')), ('order_id', '=', order.id)])
        self.assertEqual(lines.supply_text, 'Belum diproses')
        self.assertEqual(lines.action_supply_open_order()['res_id'], order.id)
