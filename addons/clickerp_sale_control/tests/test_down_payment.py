from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M, PricingCommon


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestDownPayment(PricingCommon):
    """Uang muka dari pesanan, faktur, pembayaran, sampai pembelian barangnya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Term = cls.env['account.payment.term']
        cls.term60 = Term.create({'name': '60 hari uji', 'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 60})]})
        cls.split = Term.create({'name': 'DP 50%, sisanya 14 hari', 'line_ids': [
            Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 0}), Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 14})]})
        cls.cash = cls.env.ref('account.account_payment_term_immediate')
        cls.env['clickerp.sale.control'].search([]).unlink()
        cls.control = cls.env['clickerp.sale.control'].create({'company_id': cls.company.id, 'payment_term_id': cls.term60.id})
        cls.buyer = new_test_user(cls.env, 'dp_pembeli', 'base.group_user,purchase.group_purchase_user', email='dp_pembeli@example.com')
        cls.supplier = cls.env['res.partner'].create({'name': 'Pemasok Uji DP'})
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)

    def setUp(self):
        super().setUp()
        self.product = self.make_product('Mesin Uji DP', list_price=20 * M, taxes_id=[(5, 0, 0)], invoice_policy='delivery')
        self.sheet(self.product, cost=8 * M)

    def order(self, dp=0.3, term=None, qty=1):
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': 20 * M, 'product_uom_qty': qty, 'tax_ids': [Command.clear()]})]})
        order.write({'payment_term_id': (term or self.term60).id, 'prepayment_percent': dp})
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        return order

    def wizard(self, order, **ctx):
        return Form(self.env['sale.advance.payment.inv'].with_context(active_model='sale.order', active_ids=order.ids, active_id=order.id, **ctx))

    def bill_dp(self, order, post=True):
        self.wizard(order, default_advance_payment_method='percentage').save().create_invoices()
        invoice = order.invoice_ids.sorted('id')[-1]
        if post:
            invoice.action_post()
        return invoice

    def pay(self, invoice, amount=None):
        """Dibayar sampai cocok ke faktur, sama seperti hasil rekonsiliasi bank."""
        receivable = invoice.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
        amount = amount or invoice.amount_residual
        entry = self.env['account.move'].create({'journal_id': self.bank.id, 'line_ids': [
            Command.create({'account_id': self.bank.default_account_id.id, 'debit': amount}),
            Command.create({'account_id': receivable.account_id.id, 'credit': amount, 'partner_id': receivable.partner_id.id})]})
        entry.action_post()
        (receivable | entry.line_ids.filtered(lambda l: l.account_id == receivable.account_id)).reconcile()

    def purchase(self, order, **vals):
        return self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.supplier.id, 'origin': order.name, 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'product_qty': 1, 'price_unit': 5 * M})], **vals})

    # ------------------------------------------------------------------ dari pesanan ke uang masuk
    def test_01_full_flow(self):
        order = self.order()
        self.assertEqual((order.dp_state, order.dp_open_amount), ('to_invoice', 6 * M))
        self.assertEqual(self.wizard(order, default_advance_payment_method='percentage').amount, 30)
        self.assertEqual(self.wizard(order).advance_payment_method, 'percentage', 'barang belum dikirim, jadi uang mukanya dulu')
        invoice = self.bill_dp(order, post=False)
        self.assertEqual(order.dp_state, 'to_invoice', 'faktur draf belum menagih')
        invoice.action_post()
        self.assertEqual((invoice.amount_total, invoice.invoice_date_due), (6 * M, invoice.invoice_date), 'uang muka jatuh tempo saat ditagih, bukan 60 hari lagi')
        self.assertEqual(order.dp_state, 'waiting')
        self.pay(invoice, 2 * M)
        self.assertEqual((order.dp_state, order.dp_open_amount), ('waiting', 4 * M))
        self.pay(invoice)
        self.assertEqual((order.dp_state, order.dp_open_amount), ('received', 0))
        invoice.line_ids.remove_move_reconcile()
        self.assertEqual(order.dp_state, 'waiting', 'pembayaran yang dibatalkan mengembalikan statusnya')

    def test_02_percent_follows_what_is_left(self):
        order = self.order()
        form = self.wizard(order)
        form.amount = 10
        form.save().create_invoices()
        order.invoice_ids.action_post()
        self.assertEqual(order.dp_state, 'to_invoice')
        self.assertEqual(self.wizard(order, default_advance_payment_method='percentage').amount, 20)

    def test_03_term_with_upfront_part(self):
        order = self.order(dp=0, term=self.split)
        self.assertEqual((order.dp_state, order.dp_open_amount), ('to_invoice', 10 * M))
        invoice = self.bill_dp(order)
        self.assertEqual((invoice.amount_total, len(invoice.line_ids.filtered(lambda l: l.display_type == 'payment_term'))), (10 * M, 1), 'tidak terpecah lagi')

    def test_04_no_down_payment(self):
        for order in (self.order(dp=0), self.order(dp=0, term=self.cash)):
            self.assertFalse(order.dp_state)
            self.assertEqual(self.wizard(order, default_advance_payment_method='percentage').amount, 0)
            self.assertEqual(self.wizard(order).advance_payment_method, 'delivered')

    def test_05_search_and_shared_invoice(self):
        plain, first, second = self.order(dp=0), self.order(), self.order()
        found = lambda state: self.env['sale.order'].search([('dp_state', '=', state), ('id', 'in', (plain | first | second).ids)])
        self.assertEqual(found('to_invoice'), first | second)
        self.assertEqual(found(False), plain)
        self.pay(self.bill_dp(first))
        self.assertEqual((found('received'), found('to_invoice')), (first, second))

    def test_06_credit_note_reopens(self):
        order = self.order()
        invoice = self.bill_dp(order)
        self.env['account.move.reversal'].with_context(active_model='account.move', active_ids=invoice.ids).create(
            {'journal_id': invoice.journal_id.id}).refund_moves()
        order.invoice_ids.filtered(lambda m: m.state == 'draft').action_post()
        self.assertEqual(order.dp_state, 'to_invoice')

    # ------------------------------------------------------------------ pembelian
    def test_10_purchase_is_warned_only(self):
        order = self.order()
        purchase = self.purchase(order)
        self.assertIn(f'{order.name} (belum ditagih)', purchase.dp_note)
        self.assertFalse(purchase.dp_held)
        purchase.button_confirm()
        self.assertIn(purchase.state, ('purchase', 'to approve'))

    def test_11_hold_and_override(self):
        self.control.dp_hold_purchase = True
        order = self.order()
        purchase = self.purchase(order)
        self.assertTrue(purchase.dp_held)
        with self.assertRaisesRegex(UserError, 'Pesan Tanpa DP'):
            purchase.button_confirm()
        with self.assertRaises(AccessError):
            purchase.write({'dp_override_reason': 'langsung'})
        Wizard = self.env['clickerp.purchase.without.dp'].with_user(self.buyer)
        with self.assertRaises(UserError):
            Wizard.create({'order_id': purchase.id, 'reason': '   '}).action_confirm()
        Wizard.create({'order_id': purchase.id, 'reason': 'Bukti transfer sudah ada'}).action_confirm()
        self.assertIn(purchase.state, ('purchase', 'to approve'))
        self.assertEqual((purchase.dp_override_uid, purchase.dp_override_reason), (self.buyer, 'Bukti transfer sudah ada'))
        self.assertTrue(any('Bukti transfer sudah ada' in str(m.body) for m in purchase.message_ids))
        self.assertFalse(purchase.copy().dp_override_reason)

    def test_12_hold_ends_when_paid(self):
        self.control.dp_hold_purchase = True
        order = self.order()
        purchase, other = self.purchase(order), self.purchase(self.order(dp=0))
        self.assertFalse(other.dp_note)
        self.pay(self.bill_dp(order))
        purchase.invalidate_recordset()
        self.assertFalse(purchase.dp_note or purchase.dp_held)
        purchase.button_confirm()

    def test_13_setting_is_protected(self):
        with self.assertRaises(AccessError):
            self.control.with_user(self.buyer).write({'dp_hold_purchase': True})
