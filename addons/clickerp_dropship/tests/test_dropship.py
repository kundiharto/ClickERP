from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_order_supply.tests.common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_dropship')
class TestDropship(SupplyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.buyer, cls.seller = cls.person('Pembeli Langsung', 'role_supply'), cls.person('Sales Langsung', 'role_sales')
        cls.supplier = cls.env['res.partner'].create({'name': 'Pemasok Langsung'})
        cls.tool = cls.env['product.product'].create({'name': 'Alat Langsung', 'type': 'consu', 'is_storable': True, 'tracking': 'serial', 'list_price': 1000, 'quote_warranty_months': 12,
                                                      'seller_ids': [Command.create({'partner_id': cls.supplier.id, 'price': 700, 'delay': 14})]})
        cls.customer = cls.env['res.partner'].create({'name': 'PT Penerima Langsung', 'user_id': cls.seller.id})

    def order(self, qty=2, product=None):
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': (product or self.tool).id, 'product_uom_qty': qty})]})
        order.order_line.direct_ship = True
        return order

    def confirmed(self, qty=2):
        order = self.order(qty)
        order.with_context(skip_duplicate_check=True).sudo().action_confirm()
        purchase = order.sudo().order_line.purchase_line_ids.order_id
        return order, purchase

    def test_quotation_never_says_ready(self):
        self.env['stock.quant']._update_available_quantity(self.tool, self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id, 2,
                                                           lot_id=self.env['stock.lot'].create({'name': 'GDG-1', 'product_id': self.tool.id}))
        order = self.order()
        self.assertIn('Indent 14 hari', order.order_line.quote_stock_status)
        self.assertIn(self.env.ref('stock_dropshipping.route_drop_shipping'), order.order_line.route_ids)
        order.order_line.direct_ship = False
        self.assertFalse(order.order_line.route_ids)

    def test_position_is_visible_to_sales(self):
        order, purchase = self.confirmed()
        line = order.order_line
        self.assertEqual((purchase.partner_id, line.supply_state), (self.supplier, 'preparing'))
        purchase.button_confirm()
        self.assertEqual(line.supply_state, 'ordered')
        self.assertTrue(purchase.with_user(self.buyer).direct_open)
        wizard = self.env['clickerp.dropship.receive'].with_user(self.buyer).browse(purchase.with_user(self.buyer).action_direct_receive()['res_id'])
        wizard.waybill = 'RESI-77'
        wizard.action_shipped()
        self.assertEqual((line.supply_state, order.expedition_ref), ('shipped', 'RESI-77'))
        self.assertNotIn(self.supplier.name, ' '.join(order.sudo().message_ids.mapped('body')))

    def test_received_by_the_customer(self):
        order, purchase = self.confirmed()
        purchase.button_confirm()
        yesterday = self.env.company._clickerp_local_day() - timedelta(days=1)
        wizard = self.env['clickerp.dropship.receive'].with_user(self.buyer).browse(purchase.with_user(self.buyer).action_direct_receive()['res_id'])
        wizard.write({'arrived_on': yesterday, 'receiver': 'Bu Tini', 'proof_ids': [Command.create({'name': 'bukti.txt', 'raw': b'ok'})]})
        with self.assertRaises(UserError):
            wizard.action_received()        # nomor serinya belum diisi
        wizard.line_ids.serials = 'LSG-1, LSG-2'
        wizard.action_received()
        picking = order.sudo().picking_ids
        self.assertEqual((picking.state, order.order_line.qty_delivered, order.order_line.supply_state), ('done', 2, 'done'))
        self.assertEqual(set(picking.move_line_ids.lot_id.mapped('name')), {'LSG-1', 'LSG-2'})
        self.assertIn('Bu Tini', ' '.join(order.sudo().message_ids.mapped('body')))
        self.assertFalse(order.sudo().message_ids.attachment_ids, 'surat jalan pemasok tidak ikut ke sales')
        self.assertFalse(self.tool.with_context(location=picking.picking_type_id.warehouse_id.lot_stock_id.id).qty_available, 'tidak pernah masuk stok')
        with self.assertRaises(UserError):
            purchase.with_user(self.buyer).action_direct_receive()
        if 'clickerp.warranty.policy' in self.env:
            Unit = self.env['clickerp.customer.unit']
            Unit._sync_deliveries(self.env.company)
            units = Unit.search([('picking_id', '=', picking.id)])
            self.assertEqual((set(units.mapped('serial')), units[:1].warranty_start), ({'LSG-1', 'LSG-2'}, yesterday))

    def test_unpaid_deposit_is_not_bypassed(self):
        control = self.env['clickerp.sale.control']._for(self.env.company) or self.env['clickerp.sale.control'].create({'company_id': self.env.company.id})
        control.dp_hold_delivery = True
        order = self.order()
        order.sudo().prepayment_percent = 0.5
        order.with_context(skip_duplicate_check=True).sudo().action_confirm()
        purchase = order.sudo().order_line.purchase_line_ids.order_id
        self.assertIn(order.name, purchase.with_user(self.buyer).direct_pay_note)
        purchase.button_confirm()
        wizard = self.env['clickerp.dropship.receive'].with_user(self.buyer).browse(purchase.with_user(self.buyer).action_direct_receive()['res_id'])
        self.assertTrue(wizard.pay_note)
        wizard.waybill = 'RESI-1'
        with self.assertRaises(UserError):
            wizard.action_shipped()
        wizard.pay_reason = 'Sudah telanjur berangkat'
        wizard.action_shipped()
        self.assertIn('telanjur', ' '.join(order.sudo().message_ids.mapped('body')))

    def test_partial_arrival_keeps_waiting(self):
        order, purchase = self.confirmed(3)
        purchase.button_confirm()
        wizard = self.env['clickerp.dropship.receive'].with_user(self.buyer).browse(purchase.with_user(self.buyer).action_direct_receive()['res_id'])
        wizard.line_ids.write({'qty': 1, 'serials': 'LSG-9'})
        wizard.action_received()
        self.assertEqual(order.order_line.qty_delivered, 1)
        self.assertIn(order.order_line.supply_state, ('ordered', 'shipped'))

    def test_vendor_is_needed(self):
        blank = self.env['product.product'].create({'name': 'Tanpa Pemasok', 'type': 'consu', 'is_storable': True})
        with self.assertRaises(UserError):
            self.order(product=blank).sudo().action_confirm()

    def test_rights_and_screens(self):
        order, purchase = self.confirmed()
        purchase.button_confirm()
        with self.assertRaises(AccessError):
            purchase.with_user(self.seller).sudo(False).action_direct_receive()
        with self.assertRaises(UserError):
            order.order_line.direct_ship = False
        Form(purchase.with_user(self.buyer))
        Form(order)

    def test_offered_only_where_it_fits(self):
        """Tombolnya tampil saat barangnya berpemasok dan stoknya kurang. Sekali klik menandai semua yang cocok, dan kolomnya baru tampil sesudah itu."""
        bare = self.env['product.product'].create({'name': 'Alat Tanpa Pemasok', 'type': 'consu', 'is_storable': True, 'list_price': 1000, 'quote_warranty_months': 12})
        stocked = self.env['product.product'].create({'name': 'Alat Ada Stok', 'type': 'consu', 'is_storable': True, 'list_price': 1000, 'quote_warranty_months': 12,
                                                      'seller_ids': [Command.create({'partner_id': self.supplier.id, 'price': 700})]})
        self.env['stock.quant']._update_available_quantity(stocked, self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id, 5)
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': p.id, 'product_uom_qty': 2}) for p in (bare, stocked)]})
        self.assertEqual((order.direct_offer, order.direct_used), (False, False))
        order.order_line = [Command.create({'product_id': self.tool.id, 'product_uom_qty': 2})]
        self.assertEqual((order.direct_offer, order.direct_used), (True, False))
        order.action_direct_ship()
        self.assertEqual(order.order_line.filtered('direct_ship').product_id, self.tool)
        self.assertEqual((order.direct_offer, order.direct_used), (False, True))
        order.order_line.filtered('direct_ship').direct_ship_shown = False
        self.assertEqual((order.direct_offer, order.direct_used), (True, False), 'dibatalkan dari kolomnya')
        order.order_line.filtered(lambda l: l.product_id == stocked).product_uom_qty = 9
        order.action_direct_ship()
        self.assertEqual(order.order_line.filtered('direct_ship').product_id, self.tool | stocked, 'stoknya kini kurang')

    def test_not_offered_after_confirmation(self):
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': self.tool.id, 'product_uom_qty': 1})]})
        order.with_context(skip_duplicate_check=True).sudo().action_confirm()
        self.assertEqual((order.direct_offer, order.direct_used), (False, False))
        with self.assertRaises(UserError):
            order.action_direct_ship()
        self.assertTrue(self.confirmed()[0].direct_used)
