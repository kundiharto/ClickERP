from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import Form, GuardCommon


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestVendorBill(GuardCommon):

    def vals(self, ref='INV/2026/077', date='2026-03-05', partner=None, move_type='in_invoice', amount=250000.0):
        return {'move_type': move_type, 'partner_id': (partner or self.vendor).id, 'ref': ref, 'invoice_date': date,
                'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': amount, 'tax_ids': False})]}

    def bill(self, *args, **kwargs):
        return self.env['account.move'].create(self.vals(*args, **kwargs))

    def test_same_number_and_date_is_held_on_save(self):
        bill = self.bill()
        with self.assertRaisesRegex(UserError, 'INV/2026/077'):
            self.save(self.env['account.move'], self.vals(ref=' inv/2026/077 ', amount=99.0))
        self.assertEqual(self.env['account.move'].search_count([('partner_id', '=', self.vendor.id)]), 1, bill)

    def test_same_number_and_date_is_held_on_confirm(self):
        self.bill().action_post()
        twin = self.bill()   # dibuat otomatis, mis. dari email; belum ada yang menahannya
        with self.assertRaisesRegex(UserError, 'INV/2026/077'):
            twin.action_post()

    def test_warning_while_typing(self):
        bill = self.bill()
        form = Form(self.env['account.move'].with_context(default_move_type='in_invoice'))
        form.partner_id = self.vendor
        form.ref = 'inv-2026-077'
        self.assertEqual([i['id'] for i in form.clickerp_duplicates['items']], bill.ids)
        self.assertFalse(form.clickerp_duplicates['hold'])
        form.ref = 'INV-2026-078'
        self.assertFalse(form.clickerp_duplicates)

    def test_other_date_only_warns(self):
        self.bill(ref='LANGGANAN-9001')
        march = self.save(self.env['account.move'], self.vals(ref='LANGGANAN-9001', date='2026-04-05'))
        self.assertTrue(self.found(march))
        march.action_post()
        self.assertEqual(march.state, 'posted')

    def test_same_amount_and_date_without_number_still_warns(self):
        self.bill(ref='A-1')
        self.assertTrue(self.found(self.bill(ref='B-2')))

    def test_not_a_duplicate(self):
        self.bill()
        for vals in (self.vals(partner=self.other_vendor), self.vals(move_type='in_refund'), self.vals(date='2025-03-05')):
            self.assertFalse(self.found(self.save(self.env['account.move'], vals)))

    def test_cancelled_or_reversed_bill_may_be_entered_again(self):
        wrong = self.bill()
        wrong.button_cancel()
        again = self.save(self.env['account.move'], self.vals())
        again.action_post()
        again._reverse_moves([{'invoice_date': '2026-03-05', 'date': '2026-03-05'}], cancel=True)
        self.assertEqual(again.payment_state, 'reversed')
        self.save(self.env['account.move'], self.vals()).action_post()

    def test_unrelated_edit_of_old_duplicate_is_allowed(self):
        self.bill()
        old = self.bill()
        self.save(old, {'narration': 'Catatan'})
        with self.assertRaises(UserError):
            self.save(old, {'ref': 'INV/2026/077 '})

    def test_automatic_process_is_not_held(self):
        self.bill().action_post()
        self.bill().sudo().action_post()

    def test_copy_does_not_carry_the_number(self):
        self.assertFalse(self.bill().copy().ref)


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestCustomerOrder(GuardCommon):

    def order(self, ref='PO-2026-15', partner=None, qty=2, **vals):
        return self.env['sale.order'].create({'partner_id': (partner or self.customer).id, 'client_order_ref': ref, **vals,
                                              'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': qty})]})

    def test_warning_while_typing_covers_other_contact_and_spelling(self):
        order = self.order()
        order.state = 'sent'
        form = Form(self.env['sale.order'])
        form.partner_id = self.contact
        form.client_order_ref = 'po 2026/15'
        self.assertEqual([i['id'] for i in form.clickerp_duplicates['items']], order.ids)
        self.assertFalse(form.clickerp_duplicates['hold'])

    def test_second_quotation_for_one_po_can_be_saved_and_confirmed(self):
        self.order().action_confirm()
        rest = self.save(self.env['sale.order'], {'partner_id': self.customer.id, 'client_order_ref': 'PO-2026-15',
                                                  'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 5})]})
        self.assertTrue(self.found(rest))
        rest.action_confirm()
        self.assertEqual(rest.state, 'sale')

    def test_same_po_and_same_goods_is_held_on_confirm(self):
        first = self.order()
        first.action_confirm()
        twin = self.order()
        self.assertTrue(twin.clickerp_duplicates['hold'])
        with self.assertRaisesRegex(UserError, first.name):
            twin.action_confirm()
        twin.client_order_ref = 'PO-2026-15 kiriman 2'
        twin.action_confirm()
        self.assertEqual(twin.state, 'sale')

    def test_customer_confirming_online_is_not_held(self):
        self.order().action_confirm()
        twin = self.order()
        twin.sudo().action_confirm()
        self.assertEqual(twin.state, 'sale')

    def test_words_without_a_number_are_ignored(self):
        self.order(ref='via WhatsApp')
        self.assertFalse(self.found(self.order(ref='via WhatsApp')))

    def test_cancelled_order_is_ignored(self):
        self.order().action_cancel()
        self.assertFalse(self.found(self.order()))
