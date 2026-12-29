from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


@tagged('post_install', '-at_install', 'clickerp_helpdesk_repair', 'repair_quote')
class TestRepairQuote(AssetCommon):
    """Gudang meminta penawaran tanpa hak menjual; Penjualan menerima draf yang sudah terisi."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        warehouse = cls.env.ref('clickerp_roles.role_warehouse', raise_if_not_found=False)
        cls.keeper = new_test_user(cls.env, 'gudang_penawaran', 'base.group_user,' + ('clickerp_roles.role_warehouse' if warehouse else 'stock.group_stock_user'))
        cls.seller = new_test_user(cls.env, 'sales_perbaikan', 'base.group_user,sales_team.group_sale_salesman', name='Sales Perbaikan')
        cls.customer.user_id = cls.seller
        if 'clickerp.warranty.policy' in cls.env:
            cls.env['clickerp.warranty.policy']._for(cls.env.company).repair_rule = 'free'       # aturan ini diuji di modul garansi
        cls.work = cls.env['product.product'].create({'name': 'Jasa Bongkar', 'type': 'service', 'list_price': 250_000})
        cls.plain.list_price = 90_000
        cls.stock_in(cls.plain, qty=20)
        cls.lot = cls.stock_in(cls.device, 'RQ-001')

    def repair(self, **vals):
        repair = self.env['repair.order'].with_user(self.keeper).create({'partner_id': self.customer.id, 'product_id': self.device.id, 'lot_id': self.lot.id, **vals})
        self.part(repair, 2)
        self.env['repair.service.line'].with_user(self.keeper).create({'repair_id': repair.id, 'product_id': self.work.id, 'quantity': 1})
        return repair

    def part(self, repair, qty):
        return self.env['stock.move'].with_user(self.keeper).create({'repair_id': repair.id, 'repair_line_type': 'add', 'product_id': self.plain.id, 'product_uom_qty': qty})

    def lines(self, order):
        return sorted((line.product_id.name, line.product_uom_qty) for line in order.order_line if line.product_uom_qty)

    def test_warehouse_asks_and_sales_receives(self):
        repair = self.repair()
        self.assertFalse(repair.can_quote_myself or repair.can_invoice_myself)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            repair.action_create_sale_order()
        action = repair.action_request_quote()
        self.assertIn('Sales Perbaikan', action['params']['message'])
        order = repair.sudo().sale_order_id
        self.assertEqual((order.state, order.user_id, order.partner_id, order.origin), ('draft', self.seller, self.customer, repair.name))
        self.assertEqual(self.lines(order), [('Baterai Garansi', 2), ('Jasa Bongkar', 1)])
        self.assertEqual(order.activity_ids.user_id, self.seller)
        self.assertIn(order.name, repair.quote_label)
        self.assertIn('sudah ada', repair.action_request_quote()['params']['message'])
        self.assertEqual(self.env['sale.order'].search_count([('origin', '=', repair.name)]), 1)
        order.with_user(self.seller).order_line[0].price_unit = 95_000
        with self.assertRaises(AccessError):
            order.with_user(self.keeper).order_line[0].write({'price_unit': 1})

    def test_draft_follows_the_work(self):
        repair = self.repair()
        repair.action_request_quote()
        order = repair.sudo().sale_order_id
        extra = self.part(repair, 3)
        self.assertEqual(self.lines(order), [('Baterai Garansi', 2), ('Baterai Garansi', 3), ('Jasa Bongkar', 1)])
        extra.product_uom_qty = 4
        self.assertEqual(self.lines(order)[1], ('Baterai Garansi', 4))
        extra._action_cancel()
        self.assertEqual(self.lines(order), [('Baterai Garansi', 2), ('Jasa Bongkar', 1)])

    def agreed(self, **vals):
        repair = self.repair(**vals)
        repair.action_request_quote()
        order = repair.sudo().sale_order_id
        order.with_context(skip_duplicate_check=True).action_confirm()
        repair.action_validate()
        return repair, order

    def finish(self, repair, used):
        for move, qty in used.items():
            move.write({'quantity': qty, 'picked': True})
        repair.action_repair_done()

    def told(self, order):
        return order.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_helpdesk_repair.activity_repair_changed'))

    def test_repair_can_be_finished_after_the_customer_agrees(self):
        repair, order = self.agreed()
        self.finish(repair, {repair.move_ids: 2})
        self.assertEqual((repair.state, order.state), ('done', 'sale'))
        self.assertEqual(self.lines(order), [('Baterai Garansi', 2), ('Jasa Bongkar', 1)])
        self.assertEqual([line.qty_delivered for line in order.order_line], [2, 1])
        self.assertFalse(self.told(order))

    def test_agreed_order_is_kept_and_sales_is_told(self):
        repair, order = self.agreed()
        total = order.amount_total
        extra = self.part(repair, 3)
        self.assertEqual(self.told(order).user_id, self.seller)
        self.assertIn('disetujui 2, dipakai 5', self.told(order).note)
        extra.product_uom_qty = 1
        self.assertIn('disetujui 2, dipakai 3', self.told(order).note)
        self.assertEqual((len(self.told(order)), order.amount_total), (1, total))
        extra._action_cancel()
        self.assertFalse(self.told(order), 'Selisihnya sudah tidak ada, jadi aktivitasnya ditutup sendiri.')
        repair.repair_service_line_ids.unlink()
        self.assertIn('Jasa Bongkar: disetujui 1, dipakai 0', self.told(order).note)
        self.finish(repair, {repair.move_ids.filtered(lambda m: m.state != 'cancel'): 1})
        self.assertIn('Baterai Garansi: disetujui 2, dipakai 1', self.told(order).note)
        self.assertIn('Jasa Bongkar: disetujui 1, dipakai 0', self.told(order).note)
        self.assertEqual((repair.state, order.amount_total), ('done', total))

    def test_cancelled_repair_leaves_the_agreed_order_to_sales(self):
        repair, order = self.agreed()
        repair.action_repair_cancel()
        self.assertEqual(self.lines(order), [('Baterai Garansi', 2), ('Jasa Bongkar', 1)])
        self.assertIn('Baterai Garansi: disetujui 2, dipakai 0', self.told(order).note)

    def test_repair_born_from_an_order_can_be_finished(self):
        service = self.env['product.product'].create({'name': 'Servis Berkala', 'type': 'service', 'service_tracking': 'repair', 'list_price': 100_000})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'user_id': self.seller.id, 'order_line': [(0, 0, {'product_id': service.id, 'product_uom_qty': 1})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        repair = order.repair_order_ids.with_user(self.keeper)
        repair.write({'product_id': self.device.id, 'lot_id': self.lot.id})
        repair.action_repair_done()
        self.assertEqual((repair.state, order.order_line.qty_delivered), ('done', 1))

    def test_who_may_sell_keeps_the_original_behaviour(self):
        repair, order = self.agreed()
        move = repair.move_ids.with_user(self.env.ref('base.user_admin'))
        move.product_uom_qty = 4
        self.assertIn(('Baterai Garansi', 4), self.lines(order))
        self.assertFalse(self.told(order))

    def test_customer_without_sales_goes_to_someone_who_can_sell(self):
        self.customer.user_id = False
        repair = self.repair()
        receiver = repair._quote_receiver()
        self.assertTrue(self.env['sale.order'].with_user(receiver).has_access('create'))
        repair.action_request_quote()
        self.assertEqual(repair.sudo().sale_order_id.user_id, receiver)

    def test_warranty_is_free_and_customer_is_needed(self):
        repair = self.repair(under_warranty=True)
        repair.action_request_quote()
        self.assertEqual(repair.sudo().sale_order_id.amount_total, 0)
        nobody = self.env['repair.order'].with_user(self.keeper).create({'product_id': self.device.id, 'lot_id': self.lot.id})
        with self.assertRaisesRegex(UserError, 'pelanggannya'):
            nobody.action_request_quote()

    def test_buttons_follow_the_person(self):
        repair = self.repair()
        form = Form(repair)
        self.assertFalse(form.can_quote_myself)
        self.env['repair.order'].with_user(self.keeper).get_view(view_type='form')
        self.assertTrue(repair.with_user(self.env.ref('base.user_admin')).can_quote_myself)
