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
class TestTaxInvoiceNumber(GuardCommon):
    """Satu Faktur Pajak diterbitkan satu penjual. Beberapa tagihan dari penjual itu boleh memakainya (faktur pajak gabungan)."""

    FP = '04002600012345678'

    def vals(self, ref, partner=None, fp=FP, **vals):
        return {'move_type': 'in_invoice', 'partner_id': (partner or self.vendor).id, 'ref': ref, 'invoice_date': '2026-03-05', 'clickerp_fp_number': fp,
                'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': 100.0 * len(ref), 'tax_ids': False})], **vals}

    def bill(self, *args, **kwargs):
        return self.env['account.move'].create(self.vals(*args, **kwargs))

    def test_other_vendor_is_held_on_save_and_confirm(self):
        self.bill('A-100')
        with self.assertRaisesRegex(UserError, 'Faktur Pajak'):
            self.save(self.env['account.move'], self.vals('B-2000', self.other_vendor, fp='04.002-600012345678'))
        with self.assertRaisesRegex(UserError, 'Faktur Pajak'):
            self.bill('B-2000', self.other_vendor).action_post()

    def test_same_vendor_and_bill_number_is_held_despite_other_date(self):
        self.bill('A-100')
        with self.assertRaisesRegex(UserError, 'Faktur Pajak'):
            self.save(self.env['account.move'], self.vals('a 100', invoice_date='2026-04-09'))

    def test_combined_tax_invoice_only_warns(self):
        first = self.bill('A-100')
        second = self.save(self.env['account.move'], self.vals('A-20000'))
        self.assertEqual([i['id'] for i in second.clickerp_duplicates['items']], first.ids)
        self.assertFalse(second.clickerp_duplicates['hold'])
        second.action_post()
        self.assertEqual(second.state, 'posted')

    def test_replacement_tax_invoice_only_warns(self):
        self.bill('A-100')
        for ref, fp in (('B-2000', '04012600012345678'), ('B-30000', '0402600012345678')):    # kode status pengganti; format lama 16 digit
            self.assertFalse(self.save(self.env['account.move'], self.vals(ref, self.other_vendor, fp=fp)).clickerp_duplicates['hold'])

    def test_number_filled_in_after_posting(self):
        self.bill('A-100').action_post()
        late = self.bill('B-2000', self.other_vendor, fp=False)
        late.action_post()
        self.assertFalse(self.found(late))
        with self.assertRaisesRegex(UserError, 'Faktur Pajak'):
            self.save(late, {'clickerp_fp_number': self.FP})
        same = self.bill('A-20000', fp=False)
        same.action_post()
        self.assertTrue(self.found(self.save(same, {'clickerp_fp_number': self.FP})))

    def test_warning_while_typing(self):
        bill = self.bill('A-100')
        form = Form(self.env['account.move'].with_context(default_move_type='in_invoice'))
        form.partner_id = self.other_vendor
        form.clickerp_fp_number = self.FP
        self.assertEqual([i['id'] for i in form.clickerp_duplicates['items']], bill.ids)
        self.assertTrue(form.clickerp_duplicates['hold'])
        form.clickerp_fp_number = self.FP[:12]       # belum selesai diketik
        self.assertFalse(form.clickerp_duplicates)

    def test_not_a_duplicate(self):
        self.bill('A-100')
        cancelled = self.bill('C-1', fp='04002600099999999')
        cancelled.button_cancel()
        for vals in (self.vals('B-2000', self.other_vendor, fp='04002600012345679'), self.vals('B-30000', self.other_vendor, fp='04002600099999999'),
                     self.vals('RET-100', self.other_vendor, move_type='in_refund')):
            self.assertFalse(self.found(self.save(self.env['account.move'], vals)))

    def test_two_people_at_the_same_moment_share_one_key(self):
        first, second = self.bill('A-100'), self.bill('B-2000', self.other_vendor)
        self.assertTrue(set(first._duplicate_keys()) & set(second._duplicate_keys()))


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


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestExpenseBill(GuardCommon):
    """Tagihan dari klaim biaya: kolom nomornya berisi uraian belanja, jadi uraian yang sama bukan tanda ganda."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'hr.expense' not in cls.env:
            cls.skipTest(cls, 'Modul klaim biaya tidak terpasang')
        cls.employee = cls.env['hr.employee'].sudo().create({'name': 'Karyawan Uji Klaim'})

    def bill(self, date='2026-03-05', amount=500000.0, ref='Hotel satu malam'):
        move = self.env['account.move'].create({
            'move_type': 'in_receipt', 'partner_id': self.vendor.id, 'ref': ref, 'invoice_date': date,
            'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': amount, 'tax_ids': False})]})
        self.env['hr.expense'].sudo().create({'name': ref, 'employee_id': self.employee.id, 'product_id': self.product.id, 'total_amount_currency': amount, 'account_move_id': move.id})
        return move

    def test_same_description_is_not_a_duplicate(self):
        self.bill()
        self.assertFalse(self.found(self.bill(date='2026-03-19')))
        self.assertFalse(self.found(self.bill(amount=425000.0)))

    def test_two_claims_on_one_day_can_be_confirmed(self):
        self.bill().action_post()
        other = self.bill(amount=425000.0)
        other.action_post()
        self.assertEqual(other.state, 'posted')

    def test_same_description_date_and_amount_warns_only(self):
        self.bill()
        twin = self.bill()
        self.assertTrue(self.found(twin))
        self.assertIn('uraian, tanggal, dan nilai sama', twin.clickerp_duplicates['items'][0]['info'])
        twin.action_post()
        self.assertEqual(twin.state, 'posted')
