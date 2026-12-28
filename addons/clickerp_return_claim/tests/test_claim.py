from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon
from odoo.addons.clickerp_insights.models.insight_rules import RULES


@tagged('post_install', '-at_install')
class TestClaim(AssetCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Rimba Optik Ltd', 'email': 'klaim@rimbaoptik.test'})
        cls.keeper = new_test_user(cls.env, 'gudang_klaim', 'base.group_user,stock.group_stock_user')
        cls.buyer = new_test_user(cls.env, 'beli_klaim', 'base.group_user,purchase.group_purchase_user')
        cls.books = new_test_user(cls.env, 'buku_klaim', 'base.group_user,account.group_account_invoice')

    def receive(self, product, serials=(), qty=0):
        """Order pembelian sampai barang diterima dan tagihannya diposting."""
        qty = qty or len(serials)
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_qty': qty, 'price_unit': 3_000_000})]})
        order.with_context(skip_duplicate_check=True).button_confirm()
        if order.state == 'to approve':
            order.button_approve()
        picking = order.picking_ids
        if serials:
            picking.move_ids.move_line_ids.unlink()
            picking.move_ids.move_line_ids = [(0, 0, {'product_id': product.id, 'lot_name': s, 'quantity': 1, 'picking_id': picking.id,
                                                      'location_id': picking.location_id.id, 'location_dest_id': picking.location_dest_id.id}) for s in serials]
        else:
            picking.move_ids.quantity = qty
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')
        return order, picking

    def bill(self, order):
        order.action_create_invoice()
        bill = order.invoice_ids
        bill.write({'invoice_date': fields.Date.today(), 'ref': f'INV-{order.name}'})
        bill.with_context(skip_duplicate_check=True).action_post()
        self.assertEqual(bill.state, 'posted')
        return bill

    def sell(self, product, lots=(), qty=0):
        qty = qty or len(lots)
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_uom_qty': qty, 'price_unit': 5_000_000})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        for line, lot in zip(picking.move_ids.move_line_ids, lots):
            line.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')
        return order, picking

    def invoice(self, order):
        invoice = order._create_invoices()
        invoice.with_context(skip_duplicate_check=True).action_post()
        self.assertEqual(invoice.state, 'posted')
        return invoice

    def lot(self, serial):
        return self.env['stock.lot'].search([('name', '=', serial), ('product_id', '=', self.device.id)])

    def case(self, **vals):
        return self.env['clickerp.quality.alert'].create({'title': 'Alat rusak', **vals})

    def test_ticket_to_vendor_answer(self):
        purchase, receipt = self.receive(self.device, ['KLM-1', 'KLM-2', 'KLM-3'])
        bill = self.bill(purchase)
        order, delivery = self.sell(self.device, self.lot('KLM-1') | self.lot('KLM-2'))
        invoice = self.invoice(order)
        ticket = self.ticket(serial='KLM-2', partner_id=self.customer.id)
        action = ticket.action_return_case()
        case = self.env['clickerp.quality.alert'].browse(action['res_id'])
        self.assertEqual(ticket.action_return_case()['res_id'], case.id, 'klik kedua membuka kasus yang sama')
        self.assertEqual((case.customer_delivery_id, case.vendor_receipt_id, case.customer_id, case.vendor_id),
                         (delivery, receipt, self.customer, self.vendor))
        self.assertIn('belum dibuat', ticket.return_steps)

        # gudang: draf retur satu unit dengan nomor seri yang sama
        back = self.env['stock.picking'].browse(case.with_user(self.keeper).action_customer_return()['res_id'])
        self.assertEqual((back.return_id, sum(back.move_ids.mapped('product_uom_qty')), back.state != 'done'), (delivery, 1, True))
        self.assertEqual(back.move_ids.move_line_ids.lot_id, self.lot('KLM-2'))
        self.assertEqual(case.with_user(self.keeper).action_customer_return()['res_id'], back.id)
        self.assertEqual(delivery.return_ids, back)
        back.move_ids.picked = True
        back.with_context(skip_backorder=True).button_validate()
        self.assertEqual(back.state, 'done')

        # akuntan: draf nota kredit satu dari dua unit; tidak ada yang terposting sendiri
        refund = self.env['account.move'].browse(case.with_user(self.books).action_customer_refund()['res_id'])
        self.assertEqual((refund.move_type, refund.state, refund.reversed_entry_id), ('out_refund', 'draft', invoice))
        self.assertEqual((refund.invoice_line_ids.quantity, refund.amount_untaxed), (1, 5_000_000))
        self.assertAlmostEqual(refund.amount_tax * 2, invoice.amount_tax)
        self.assertEqual(case.with_user(self.books).action_customer_refund()['res_id'], refund.id)

        # pembelian: status baru berubah setelah email dikirim
        action = case.with_user(self.buyer).action_claim_email()
        self.assertEqual(case.claim_state, 'none')
        composer = self.env['mail.compose.message'].with_user(self.buyer).with_context(**action['context']).create({})
        self.assertIn('KLM-2', composer.body)
        self.assertEqual(composer.partner_ids, self.vendor)
        composer._action_send_mail()
        self.assertEqual((case.claim_state, case.claim_sent_on), ('sent', fields.Date.context_today(case)))
        case.with_user(self.buyer).action_claim_accepted()

        # barang ke pemasok dan nota kreditnya
        out = self.env['stock.picking'].browse(case.with_user(self.keeper).action_vendor_return()['res_id'])
        self.assertEqual((out.return_id, out.move_ids.product_uom_qty, out.location_dest_id.usage), (receipt, 1, 'supplier'))
        vendor_refund = self.env['account.move'].browse(case.with_user(self.books).action_vendor_refund()['res_id'])
        self.assertEqual((vendor_refund.move_type, vendor_refund.state, vendor_refund.reversed_entry_id, vendor_refund.amount_untaxed),
                         ('in_refund', 'draft', bill, 3_000_000))
        self.assertIn('Disetujui Pemasok', ticket.with_user(self.agent).return_steps)

    def test_without_serial_asks_for_the_origin(self):
        self.receive(self.plain, qty=5)
        self.receive(self.plain, qty=5)
        _order, delivery = self.sell(self.plain, qty=4)
        case = self.case(product_id=self.plain.id)
        self.assertFalse(case.vendor_receipt_id, 'dua penerimaan: tidak ditebak')
        self.assertFalse(case.customer_delivery_id)
        with self.assertRaisesRegex(UserError, 'Pengiriman ke Pelanggan'):
            case.with_user(self.keeper).action_customer_return()
        case.write({'customer_delivery_id': delivery.id, 'claim_qty': 3})
        back = self.env['stock.picking'].browse(case.with_user(self.keeper).action_customer_return()['res_id'])
        self.assertEqual(back.move_ids.product_uom_qty, 3)
        # kasus kedua dari pengiriman yang sama hanya boleh memakai sisanya
        second = self.case(product_id=self.plain.id, claim_qty=2, customer_delivery_id=delivery.id)
        with self.assertRaisesRegex(UserError, '1 '):
            second.with_user(self.keeper).action_customer_return()
        second.claim_qty = 1
        self.assertNotEqual(second.with_user(self.keeper).action_customer_return()['res_id'], back.id)

    def test_only_receipt_is_found(self):
        _order, receipt = self.receive(self.plain, qty=2)
        self.assertEqual(self.case(product_id=self.plain.id).vendor_receipt_id, receipt)
        self.assertEqual(self.case(product_id=self.plain.id, picking_id=receipt.id).vendor_receipt_id, receipt)

    def test_not_invoiced_needs_no_credit_note(self):
        self.receive(self.plain, qty=2)
        _order, delivery = self.sell(self.plain, qty=2)
        case = self.case(product_id=self.plain.id, customer_delivery_id=delivery.id)
        self.assertIn('belum difakturkan', case.claim_steps)
        with self.assertRaisesRegex(UserError, 'tidak perlu nota kredit'):
            case.with_user(self.books).action_customer_refund()
        with self.assertRaisesRegex(UserError, 'Tagihan pemasoknya'):
            case.with_user(self.books).action_vendor_refund()

    def test_existing_return_is_linked(self):
        self.receive(self.plain, qty=2)
        _order, delivery = self.sell(self.plain, qty=2)
        made = delivery._create_return()
        made.move_ids.product_uom_qty = 1
        case = self.case(product_id=self.plain.id, customer_delivery_id=delivery.id)
        self.assertEqual(case.with_user(self.keeper).action_customer_return()['res_id'], made.id)

    def test_each_role_only_its_step(self):
        _order, receipt = self.receive(self.plain, qty=2)
        _order, delivery = self.sell(self.plain, qty=2)
        case = self.case(product_id=self.plain.id, customer_delivery_id=delivery.id, vendor_receipt_id=receipt.id)
        for user, method in [(self.keeper, 'action_customer_refund'), (self.books, 'action_customer_return'), (self.keeper, 'action_claim_sent'),
                             (self.buyer, 'action_vendor_refund'), (self.buyer, 'action_vendor_return')]:
            with self.subTest(user=user.login, method=method), self.assertRaises(AccessError):
                getattr(case.with_user(user), method)()
        with self.assertRaises(UserError):
            case.with_user(self.keeper).write({'claim_state': 'accepted'})
        with self.assertRaises(AccessError):
            case.with_user(self.agent).read(['title'])   # bukan dari tiket

    def test_rejected_needs_a_reason(self):
        _order, receipt = self.receive(self.plain, qty=2)
        case = self.case(product_id=self.plain.id, vendor_receipt_id=receipt.id).with_user(self.buyer)
        case.action_claim_sent()
        with self.assertRaisesRegex(UserError, 'Catatan Klaim'):
            case.action_claim_rejected()
        case.claim_note = 'Lewat masa garansi pabrik'
        case.action_claim_rejected()
        self.assertIn('Lewat masa garansi pabrik', case.claim_steps)
        self.assertNotIn('Nota kredit dari pemasok', case.claim_steps)

    def test_reminder_follows_the_setting(self):
        _order, receipt = self.receive(self.plain, qty=2)
        case = self.case(product_id=self.plain.id, vendor_receipt_id=receipt.id)
        case.with_user(self.buyer).action_claim_sent()
        waiting = next(r['fn'] for r in RULES if r['code'] == 'vendor_claims_waiting')
        env = self.env(user=self.buyer)
        found = lambda: case.id in self.env['clickerp.quality.alert'].search((waiting(env) or {'domain': [('id', '=', 0)]})['domain']).ids
        self.assertFalse(found())
        case.sudo().claim_sent_on = self.env.company._clickerp_local_day() - timedelta(days=5)
        self.assertFalse(found())
        self.env.company.vendor_claim_days = 5
        self.assertTrue(found())
        self.assertIsNone(waiting(self.env(user=self.keeper)))

    # ------------------------------------------------------------------ barang di karantina
    def customer_back(self, case, qty=1):
        """Barang kembali dari pelanggan dan gagal pemeriksaan, jadi masuk karantina."""
        back = self.env['stock.picking'].browse(case.with_user(self.keeper).action_customer_return()['res_id'])
        self.env['clickerp.quality.point'].create({'title': 'Periksa barang kembali', 'picking_type_ids': [(6, 0, back.picking_type_id.ids)],
                                                   'product_ids': [(6, 0, case.product_id.ids)]})
        back._create_quality_checks()
        back.quality_check_ids.do_fail()
        back.move_ids.picked = True
        action = back.with_user(self.keeper).with_context(skip_backorder=True).button_validate()
        wizard = self.env[action['res_model']].with_user(self.keeper).with_context(action['context']).browse(action['res_id'])
        wizard.line_ids.qty = qty
        wizard.action_quarantine()
        self.assertEqual(back.state, 'done')
        return back, back.picking_type_id.warehouse_id.quality_quarantine_id

    def vendor_back(self, case):
        out = self.env['stock.picking'].browse(case.with_user(self.keeper).action_vendor_return()['res_id'])
        out.move_ids.picked = True
        return out

    def test_quarantined_serial_goes_straight_to_the_vendor(self):
        _purchase, receipt = self.receive(self.device, ['KRT-1', 'KRT-2', 'KRT-3'])
        self.sell(self.device, self.lot('KRT-2'))
        ticket = self.ticket(serial='KRT-2', partner_id=self.customer.id)
        case = self.env['clickerp.quality.alert'].browse(ticket.action_return_case()['res_id'])
        back, quarantine = self.customer_back(case)
        found = back.quality_check_ids.alert_ids
        self.assertEqual(found.quarantine_qty, 1)
        out = self.vendor_back(case)
        self.assertEqual((out.return_id, out.move_line_ids.location_id, out.move_line_ids.lot_id), (receipt, quarantine, self.lot('KRT-2')))
        out.with_user(self.keeper).with_context(skip_backorder=True).button_validate()
        self.assertEqual((out.state, found.quarantine_qty), ('done', 0))
        self.assertFalse(self.env['stock.quant'].search([('location_id', '=', quarantine.id), ('quantity', '>', 0), ('product_id', '=', self.device.id)]))
        for alert in case | found:
            self.assertIn('diretur ke pemasok dari karantina', ' '.join(alert.message_ids.mapped('body')))

    def test_quarantined_units_first_then_stock(self):
        _purchase, receipt = self.receive(self.plain, qty=10)
        _order, delivery = self.sell(self.plain, qty=4)
        case = self.case(product_id=self.plain.id, customer_delivery_id=delivery.id, vendor_receipt_id=receipt.id, claim_qty=3)
        back, quarantine = self.customer_back(case, qty=2)
        stock = receipt.location_dest_id
        free = self.env['stock.quant']._get_available_quantity(self.plain, stock)
        out = self.vendor_back(case)
        self.assertEqual(sorted((l.location_id == quarantine, l.quantity) for l in out.move_line_ids), [(False, 1), (True, 2)])
        out.with_user(self.keeper).with_context(skip_backorder=True).button_validate()
        self.assertEqual(out.state, 'done')
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.plain, stock), free - 1)
        self.assertEqual(back.quality_check_ids.alert_ids.quarantine_qty, 0)

    def test_released_units_are_taken_from_stock(self):
        """Yang sudah dilepas Manajer Mutu bukan lagi barang karantina."""
        _purchase, receipt = self.receive(self.plain, qty=10)
        _order, delivery = self.sell(self.plain, qty=2)
        case = self.case(product_id=self.plain.id, customer_delivery_id=delivery.id, vendor_receipt_id=receipt.id, claim_qty=2)
        back, quarantine = self.customer_back(case, qty=2)
        manager = new_test_user(self.env, 'mutu_klaim', 'stock.group_stock_user,clickerp_quality.group_quality_manager')
        action = back.quality_check_ids.alert_ids.with_user(manager).action_release_quarantine()
        wizard = self.env[action['res_model']].with_user(manager).browse(action['res_id'])
        wizard.reason = 'Sudah dites ulang'
        wizard.action_release()
        self.assertNotIn(quarantine, self.vendor_back(case).move_line_ids.location_id)
