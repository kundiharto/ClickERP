from datetime import timedelta

from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from .common import ConsignCase


@tagged('post_install', '-at_install', 'clickerp_consignment')
class TestVendor(ConsignCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env['clickerp.consign.vendor'].with_user(cls.buyer).create({'partner_id': cls.supplier.id, 'line_ids': [Command.create({'product_id': cls.goods.id, 'price': 600}), Command.create({'product_id': cls.serial.id, 'price': 3000})]})

    def receive(self, qty, product=None, lot=None):
        product = product or self.goods
        picking = self.env['stock.picking'].with_user(self.keeper).with_context(**self.vendor.action_receive()['context']).create({
            'location_id': self.supplier.property_stock_supplier.id, 'location_dest_id': self.warehouse.in_type_id.default_location_dest_id.id,
            'move_ids': [Command.create({'product_id': product.id, 'product_uom_qty': qty, 'uom_id': product.uom_id.id, 'location_id': self.supplier.property_stock_supplier.id, 'location_dest_id': self.warehouse.in_type_id.default_location_dest_id.id})]})
        picking.action_confirm()
        if lot:
            picking.move_line_ids.lot_name = lot
        self.validate(picking)
        return picking

    def give_back(self, order, qty):
        delivery = order.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state == 'done')[:1]
        back = delivery._create_return()
        back.move_ids.product_uom_qty = qty
        back.action_confirm()
        back.action_assign()
        self.validate(back)
        return back

    def settle(self):
        self.env.invalidate_all()
        self.vendor.action_settle()
        return self.vendor.settlement_ids.sorted('id')[-1].sudo()

    # ------------------------------------------------------------------ nilai persediaan
    def test_consigned_goods_never_enter_our_value(self):
        self.buy(10, 500)
        self.assertEqual(self.own_value(), 5000)
        books = lambda: sum(self.env['account.move.line'].search([('account_id', '=', self.stock_account.id), ('parent_state', '=', 'posted')]).mapped('balance'))      # noqa: E731
        before = books()
        picking = self.receive(5)
        self.assertEqual(picking.move_line_ids.owner_id, self.supplier)
        self.assertEqual((self.own_value(), books(), self.goods.standard_price), (5000, before, 500), 'nilai, buku, dan harga pokok kita tidak berubah')
        self.assertEqual((self.ready(), self.vendor.stock_qty), (15, 5), 'tetapi boleh dijual')
        quant = self.env['stock.quant'].search([('product_id', '=', self.goods.id), ('owner_id', '=', self.supplier.id), ('location_id', 'child_of', self.shelf.id)])
        self.assertEqual((quant.quantity, quant.value), (5, 0))

    def test_ordinary_receipt_is_still_ours(self):
        order = self.env['purchase.order'].create({'partner_id': self.supplier.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_qty': 4, 'price_unit': 100, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        picking = order.picking_ids
        self.assertFalse(picking.consign_in or picking.consign_offer or picking.owner_id, 'penerimaan PO tidak pernah dianggap titipan')
        picking.consign_in = True
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, 'dibeli, bukan dititipkan'):
            picking._action_done()
        picking.consign_in = False
        self.assertFalse(picking.owner_id)
        self.validate(picking)
        self.assertEqual(self.own_value(), 400)

    def test_receipt_screen_marks_the_owner_by_itself(self):
        self.warehouse.in_type_id.sequence = -5
        form = Form(self.env['stock.picking'].with_user(self.keeper).with_context(default_picking_type_id=self.warehouse.in_type_id.id))
        form.partner_id = self.supplier
        self.assertTrue(form.consign_in)
        form.partner_id = self.buyer_partner
        self.assertFalse(form.consign_in)
        form.partner_id = self.supplier
        self.assertEqual(form.save().owner_id, self.supplier)

    # ------------------------------------------------------------------ laku dan ditagihkan
    def test_sold_goods_become_one_bill(self):
        self.receive(5)
        with self.assertRaisesRegex(UserError, 'Belum ada barang'):
            self.vendor.action_settle()
        order = self.sell(3)
        self.assertEqual((self.vendor.open_qty, self.vendor.open_amount, self.vendor.stock_qty), (3, 1800, 2))
        done = self.settle()
        bill = done.bill_id
        self.assertEqual((bill.state, bill.move_type, bill.partner_id, bill.invoice_line_ids.quantity, bill.invoice_line_ids.price_unit, done.amount), ('draft', 'in_invoice', self.supplier, 3, 600, 1800))
        self.assertEqual(bill.invoice_line_ids.account_id, self.cost_account, 'pokok penjualan, bukan persediaan')
        with self.assertRaises(UserError):
            self.settle()
        bill.invoice_date = self.today
        bill.action_post()
        self.assertEqual((self.own_value(), self.env['purchase.order'].search_count([('partner_id', '=', self.supplier.id)])), (0, 0))
        invoice = order._create_invoices()
        invoice.action_post()
        self.assertFalse(invoice.line_ids.filtered(lambda l: l.display_type == 'cogs'), 'pokoknya hanya dari tagihan pemasok')
        self.assertEqual(sum(self.env['account.move.line'].search([('account_id', '=', self.stock_account.id), ('parent_state', '=', 'posted')]).mapped('balance')), 0)

    def test_mixed_with_our_own_stock(self):
        """Yang ditagihkan hanya bagian yang memang milik pemasok, dan pokok barang kita tetap tercatat."""
        self.buy(2, 500)
        self.receive(5)
        order = self.sell(4)
        self.assertEqual(self.vendor.open_qty, 2, 'barang sendiri datang lebih dulu, jadi keluar lebih dulu')
        self.assertEqual(self.own_value(), 0)
        invoice = order._create_invoices()
        invoice.action_post()
        self.assertEqual(sum(invoice.line_ids.filtered(lambda l: l.account_id == self.cost_account).mapped('balance')), 1000)

    def test_returns_are_deducted(self):
        self.receive(5)
        order = self.sell(3)
        back = self.give_back(order, 1)
        self.assertEqual(back.move_line_ids.owner_id, self.supplier, 'barangnya kembali menjadi milik pemasok')
        self.assertEqual(self.own_value(), 0)
        self.assertEqual((self.vendor.open_qty, self.vendor.stock_qty), (2, 3))
        first = self.settle()
        self.assertEqual((first.bill_id.invoice_line_ids.quantity, first._by_product()[0][1:4]), (2, (3, 1, 2)))
        self.give_back(order, 1)       # diretur setelah ditagihkan
        self.assertEqual(self.vendor.open_qty, -1)
        self.sell(3)
        self.assertEqual(self.settle().bill_id.invoice_line_ids.quantity, 2)

    def test_only_returns_become_a_credit_note(self):
        self.receive(5)
        order = self.sell(2)
        self.settle()
        self.give_back(order, 2)
        refund = self.settle().bill_id
        self.assertEqual((refund.move_type, refund.invoice_line_ids.quantity, refund.amount_untaxed), ('in_refund', 2, 1200))
        with self.assertRaises(UserError):
            self.settle()

    def test_cancelled_bill_can_be_billed_again(self):
        self.receive(5)
        self.sell(3)
        first = self.settle()
        first.with_user(self.buyer).action_cancel()
        self.assertEqual((first.bill_id.state, first.cancelled, self.vendor.open_qty), ('cancel', True, 3))
        with self.assertRaises(UserError):
            first.bill_id.button_draft()
        second = self.settle()
        second.bill_id.unlink()
        self.env.invalidate_all()
        self.assertEqual((second.cancelled, self.vendor.open_qty), (True, 3))
        third = self.settle()
        third.bill_id.invoice_date = self.today
        third.bill_id.action_post()
        with self.assertRaises(UserError):
            third.with_user(self.buyer).action_cancel()

    def test_purchase_order_instead_of_a_bill(self):
        self.company.consign_in_document = 'order'
        self.receive(5)
        order = self.sell(3)
        done = self.settle()
        purchase = done.purchase_id
        self.assertEqual((purchase.state, purchase.order_line.product_qty, purchase.amount_untaxed), ('draft', 3, 1800))
        purchase.button_confirm()
        self.assertFalse(purchase.picking_ids, 'barangnya sudah diterima dulu, jadi tidak diterima lagi')
        self.assertEqual((purchase.state, purchase.order_line.qty_received), ('purchase', 3))
        purchase.action_create_invoice()
        bill = purchase.invoice_ids
        self.assertEqual((bill.invoice_line_ids.quantity, bill.invoice_line_ids.account_id), (3, self.cost_account))
        self.assertEqual(self.own_value(), 0)
        self.give_back(order, 1)
        with self.assertRaisesRegex(UserError, 'hanya retur'):
            self.settle()
        self.sell(2)
        self.assertEqual(self.settle().purchase_id.order_line.product_qty, 1)

    def test_cost_account_can_be_chosen(self):
        account = self.env['account.account'].create({'code': '519912', 'name': 'Pokok Titipan', 'account_type': 'expense_direct_cost'})
        self.company.consign_in_account_id = account
        self.receive(2)
        self.sell(1)
        self.assertEqual(self.settle().bill_id.invoice_line_ids.account_id, account)

    def test_price_is_asked_before_billing(self):
        self.vendor.line_ids.filtered(lambda l: l.product_id == self.goods).unlink()
        self.receive(2)
        self.sell(1)
        self.assertIn(self.goods.name, self.vendor.unpriced)
        with self.assertRaisesRegex(UserError, 'harga titipnya'):
            self.vendor.action_settle()

    def test_serial_number_follows(self):
        self.receive(1, self.serial, 'TT-1')
        self.sell(1, self.serial)
        row = self.env['clickerp.consign.sold'].search([('vendor_id', '=', self.vendor.id)])
        self.assertEqual((row.lot_id.name, row.qty, row.amount), ('TT-1', 1, 3000))

    def test_corrected_delivery_is_followed(self):
        """Jumlah kiriman yang dibetulkan setelah ditagihkan muncul sebagai selisih."""
        self.receive(5)
        order = self.sell(3)
        self.settle()
        order.picking_ids.move_line_ids.quantity = 2
        self.env.invalidate_all()
        self.assertEqual(self.vendor.open_qty, -1)

    # ------------------------------------------------------------------ faktur yang mendahului pengirimannya
    def early_invoice(self, qty):
        self.goods.write({'invoice_policy': 'order'})
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'user_id': self.ani.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': qty})]})
        self.confirm(order)
        invoice = order._create_invoices()
        invoice.action_post()
        return order, invoice

    def test_invoice_before_delivery_does_not_double_the_cost(self):
        self.goods.with_company(self.company).standard_price = 500
        self.receive(3)
        order, _invoice = self.early_invoice(3)
        self.assertEqual((self.book(self.stock_account), self.book(self.cost_account)), (-1500, 1500), 'saat faktur terbit, bawaannya memakai harga pokok produk')
        self.validate(order.picking_ids)
        self.assertEqual((self.book(self.stock_account), self.book(self.cost_account)), (0, 0), 'yang keluar milik pemasok, jadi dikoreksi')
        bill = self.settle().bill_id
        bill.invoice_date = self.today
        bill.action_post()
        self.assertEqual((self.book(self.stock_account), self.book(self.cost_account)), (0, 1800), 'pokoknya hanya harga titip')

    def test_closed_period_is_corrected_today(self):
        self.goods.with_company(self.company).standard_price = 500
        self.receive(3)
        order, invoice = self.early_invoice(3)
        self.env.cr.execute('UPDATE account_move SET date = %s WHERE id = %s', [self.today - timedelta(days=60), invoice.id])
        self.env.cr.execute('UPDATE account_move_line SET date = %s WHERE move_id = %s', [self.today - timedelta(days=60), invoice.id])
        self.env.invalidate_all()
        self.company.sale_lock_date = self.today - timedelta(days=30)
        self.validate(order.picking_ids)
        self.assertEqual((self.book(self.stock_account), self.book(self.cost_account)), (0, 0))
        self.assertEqual(sum(invoice.line_ids.filtered(lambda l: l.account_id == self.cost_account).mapped('balance')), 1500, 'faktur di masa yang ditutup tidak diubah')

    def test_own_and_consigned_goods_in_two_deliveries(self):
        """Yang milik sendiri tetap punya pokok, walau sisanya milik pemasok dan dikirim belakangan."""
        self.buy(2, 500)
        order, _invoice = self.early_invoice(4)
        self.validate(order.picking_ids)
        self.receive(5)
        rest = order.picking_ids.filtered(lambda p: p.state != 'done')
        rest.action_assign()
        self.validate(rest)
        self.assertEqual((self.vendor.open_qty, self.own_value(), self.book(self.cost_account)), (2, 0, 1000))
        self.goods.invoice_policy = 'delivery'
        self.buy(2, 500)
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 4})]})
        self.env['stock.quant'].search([('product_id', '=', self.goods.id), ('owner_id', '=', self.supplier.id), ('location_id', 'child_of', self.shelf.id)]).in_date = '2020-01-01'
        self.confirm(order)
        self.validate(order.picking_ids)
        order._create_invoices().action_post()
        self.assertEqual(self.book(self.cost_account), 1500, 'tiga milik pemasok, satu milik sendiri')

    # ------------------------------------------------------------------ PO barang laku berdiri sendiri
    def bought(self, **vals):
        return self.env['purchase.order'].create({'partner_id': self.supplier.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_qty': 4, 'price_unit': 100, 'tax_ids': [Command.clear()]})], **vals})

    def test_consigned_order_is_never_merged(self):
        self.company.consign_in_document = 'order'
        self.receive(5)
        self.sell(3)
        done = self.settle()
        purchase, other = done.purchase_id, self.bought(user_id=self.buyer.id)
        with self.assertRaisesRegex(UserError, 'tidak bisa digabung'):
            (purchase | other).action_merge()
        self.assertNotEqual(purchase._prepare_grouped_data(purchase), other._prepare_grouped_data(other))
        self.assertEqual((purchase.state, done.cancelled, self.vendor.open_qty), ('draft', False, 0))
        with self.assertRaises(UserError):
            purchase.order_line = [Command.create({'product_id': self.serial.id, 'product_qty': 1})]
        with self.assertRaises(UserError):
            purchase.order_line.order_id = other

    def test_replenishment_makes_its_own_order(self):
        self.company.consign_in_document = 'order'
        self.receive(5)
        self.sell(3)
        purchase = self.settle().purchase_id
        self.supplier.buyer_id = self.buyer
        purchase.user_id = self.buyer
        self.goods.seller_ids = [Command.create({'partner_id': self.supplier.id, 'price': 100})]
        point = self.env['stock.warehouse.orderpoint'].create({'product_id': self.goods.id, 'product_min_qty': 50, 'product_max_qty': 50, 'location_id': self.shelf.id, 'warehouse_id': self.warehouse.id, 'route_id': self.env.ref('purchase_stock.route_warehouse0_buy').id})
        point.action_replenish()
        lines = self.env['purchase.order.line'].search([('product_id', '=', self.goods.id), ('order_id.partner_id', '=', self.supplier.id)])
        self.assertEqual((purchase.order_line.product_qty, len(lines)), (3, 2), 'dipesan di PO lain')

    # ------------------------------------------------------------------ penanda dan pemiliknya
    def test_flag_and_owner_always_agree(self):
        context = self.vendor.action_receive()['context']
        place = {'location_id': self.supplier.property_stock_supplier.id, 'location_dest_id': self.shelf.id}
        make = lambda **vals: self.env['stock.picking'].with_context(**context).create({**place, 'move_ids': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 2, 'uom_id': self.goods.uom_id.id, **place})], **vals})      # noqa: E731
        picking = make()
        picking.owner_id = self.buyer_partner
        self.validate(picking)
        self.assertEqual((picking.owner_id, picking.move_line_ids.owner_id), (self.supplier, self.supplier))
        again = picking.copy()
        self.assertEqual((again.consign_in, again.owner_id), (True, self.supplier), 'salinannya membawa keduanya')
        by_hand = self.env['stock.picking'].create({**place, 'partner_id': self.supplier.id, 'picking_type_id': self.warehouse.in_type_id.id, 'owner_id': self.supplier.id,
                                                    'move_ids': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 2, 'uom_id': self.goods.uom_id.id, **place})]})
        self.validate(by_hand)
        self.assertTrue(by_hand.consign_in, 'pemilik yang diisi sendiri ikut ditandai')

    def test_bought_goods_never_belong_to_the_consignor(self):
        order = self.bought()
        order.button_confirm()
        picking = order.picking_ids
        picking.owner_id = self.supplier
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, 'dibeli, bukan dititipkan'):
            picking._action_done()
        picking.owner_id = False
        picking.move_line_ids.owner_id = self.supplier
        with self.assertRaisesRegex(UserError, 'dibeli, bukan dititipkan'):
            picking._action_done()

    # ------------------------------------------------------------------ bersamaan, dibalik, dibetulkan
    def test_each_settlement_writes_its_turn(self):
        self.receive(5)
        self.sell(1)
        first = self.settle()
        self.sell(1)
        second = self.settle()
        self.assertGreater(second.turn, first.turn)
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            second.turn = first.turn
            second.flush_recordset()

    def test_reversed_bill_releases_the_goods(self):
        self.receive(5)
        self.sell(3)
        done = self.settle()
        bill = done.bill_id
        bill.invoice_date = self.today
        bill.action_post()
        back = bill._reverse_moves([{'invoice_date': self.today}])
        self.env.invalidate_all()
        self.assertEqual((back.consign_settlement_id, done.cancelled, self.vendor.open_qty), (done, False, 0), 'masih draf')
        self.assertEqual(back.invoice_line_ids.account_id, self.cost_account)
        back.action_post()
        self.env.invalidate_all()
        self.assertEqual((done.cancelled, self.vendor.open_qty), (True, 3))
        with self.assertRaises(UserError):
            back.button_draft()
        self.assertEqual(self.settle().bill_id.invoice_line_ids.quantity, 3)

    def test_partial_credit_note_keeps_the_settlement(self):
        self.receive(5)
        self.sell(3)
        done = self.settle()
        done.bill_id.invoice_date = self.today
        done.bill_id.action_post()
        back = done.bill_id._reverse_moves([{'invoice_date': self.today}])
        back.invoice_line_ids.quantity = 1
        back.action_post()
        self.assertFalse(done.cancelled)

    def test_copied_bill_cannot_be_posted(self):
        self.receive(5)
        self.sell(3)
        copy = self.settle().bill_id.copy({'invoice_date': self.today})
        with self.assertRaisesRegex(UserError, 'Salinan tagihan'):
            copy.action_post()

    def test_changed_document_is_pointed_out(self):
        self.receive(5)
        self.sell(3)
        done = self.settle()
        self.assertFalse(done.diff_note)
        done.bill_id.invoice_line_ids.quantity = 2
        self.assertIn('Selisihnya tidak ditagihkan lagi', done.diff_note)
        self.assertEqual(done.bill_id.consign_diff_note, done.diff_note)

    # ------------------------------------------------------------------ satuan dan lot
    def test_sold_by_the_dozen_and_by_lot(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        self.receive(30)
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 2, 'product_uom_id': dozen.id})]})
        self.confirm(order)
        self.validate(order.picking_ids)
        self.assertEqual((self.vendor.open_qty, self.vendor.stock_qty), (24, 6))
        self.assertEqual((self.settle().bill_id.invoice_line_ids.quantity, self.vendor.settlement_ids[:1].amount), (24, 14400))
        batch = self.env['product.product'].create({'name': 'Reagen Uji', 'type': 'consu', 'is_storable': True, 'tracking': 'lot', 'categ_id': self.categ.id, 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        self.vendor.line_ids = [Command.create({'product_id': batch.id, 'price': 10})]
        self.receive(8, batch, 'LOT-A')
        self.sell(5, batch)
        row = self.env['clickerp.consign.sold'].search([('product_id', '=', batch.id)])
        self.assertEqual((row.lot_id.name, row.open_qty, row.amount), ('LOT-A', 5, 50))

    # ------------------------------------------------------------------ hak dan pengaturan
    def test_cannot_switch_off_with_work_left(self):
        self.receive(5)
        with self.assertRaisesRegex(UserError, '5 barang titipan PT Penitip'):
            self.company.consign_in = False
        self.sell(5)
        with self.assertRaisesRegex(UserError, 'tagihkan yang laku dari PT Penitip'):
            self.company.consign_in = False
        self.settle()
        self.company.consign_in = False
        self.assertFalse(self.buyer.has_group('clickerp_consignment.group_consign_in_buyer'))

    def test_rights(self):
        for user in (self.keeper, self.ani):
            for name in ('clickerp.consign.vendor', 'clickerp.consign.sold', 'clickerp.consign.settlement'):
                with self.assertRaises(AccessError):
                    self.env[name].with_user(user).check_access('read')
        self.receive(5)
        self.sell(3)
        with self.assertRaises(AccessError):
            self.vendor.with_user(self.finance).action_settle()
        self.assertEqual(self.env['clickerp.consign.sold'].with_user(self.finance).search([('vendor_id', '=', self.vendor.id)]).qty, 3)

    def test_other_company(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Titip'})
        with self.assertRaisesRegex(UserError, 'belum dinyalakan'):
            self.env['clickerp.consign.vendor'].with_company(other).create({'partner_id': self.supplier.id, 'company_id': other.id})
        other.consign_in = True
        far = self.env['clickerp.consign.vendor'].with_company(other).create({'partner_id': self.supplier.id, 'company_id': other.id})
        self.assertFalse(self.env['clickerp.consign.vendor'].with_user(self.buyer).search([('id', '=', far.id)]))
        self.receive(5)
        self.sell(1)
        self.assertEqual((far.open_qty, self.vendor.open_qty), (0, 1))

    def test_nothing_appears_until_switched_on(self):
        self.env['res.company'].search([]).write({'consign_in': False, 'consign_out': False})
        self.env.invalidate_all()
        names = ('menu_vendor_root', 'menu_vendor', 'menu_point_root', 'menu_point', 'menu_note_stock')

        def shown(user):
            """Yang benar-benar terjangkau dari aplikasi yang tampil baginya."""
            menus, found, todo = self.env['ir.ui.menu'].with_user(user).load_menus(False), set(), ['root']
            while todo:
                menu = menus[todo.pop()]
                found.add(menu['id'])
                todo += menu['children']
            return {name for name in names if self.env.ref(f'clickerp_consignment.{name}').id in found}

        people = (self.buyer, self.ani, self.keeper, self.finance)
        self.assertEqual([shown(user) for user in people], [set()] * 4)
        self.assertNotIn('name="consign_in"', self.env['stock.picking'].with_user(self.keeper).get_view(self.env.ref('stock.view_picking_form').id)['arch'])
        settings = self.env['res.config.settings'].create({'consign_in': True, 'group_stock_tracking_owner': False})
        settings.set_values()
        self.assertTrue(self.keeper.has_group('stock.group_tracking_owner'), 'pemilik stok bawaan ikut menyala')
        self.assertEqual([shown(user) for user in people], [{'menu_vendor_root', 'menu_vendor'}, set(), set(), set()])
        self.company.write({'consign_in': False, 'consign_out': True})
        self.assertEqual([shown(user) for user in people], [set(), {'menu_point_root', 'menu_point'}, {'menu_note_stock'}, set()], 'aplikasi lain tidak ikut terbuka')

    def test_screens_and_print(self):
        self.receive(5)
        self.sell(3)
        done = self.settle()
        for user in (self.buyer, self.finance):
            Form(self.vendor.with_user(user))
            Form(done.with_user(user))
        Form(done.bill_id.with_user(self.finance))
        action = self.vendor.action_open_stock()
        self.assertTrue(self.env['stock.quant'].with_user(self.buyer).search(action['domain']))
        html = str(self.env['ir.actions.report']._render_qweb_html('clickerp_consignment.report_settlement', done.ids)[0], 'utf-8')
        self.assertIn('Barang Titipan Uji', html)
