from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import MatchCommon


@tagged('post_install', '-at_install', 'clickerp_purchase_match')
class TestVendorDownPayment(MatchCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.advance = cls.env['account.account'].create({'code': '118999', 'name': 'Uang Muka Uji', 'account_type': 'asset_prepayments'})
        cls.expense = cls.company_data['default_account_expense']
        cls.company.vendor_dp_account_id = cls.advance
        cls.vat = cls.env['account.tax'].create({'name': 'PPN Uji 11%', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'purchase'})

    def _simple(self, amount, account=None, tax=None, post=True, partner=None, move_type='in_invoice', **vals):
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (partner or self.vendor).id, 'invoice_date': fields.Date.today(), **vals,
            'invoice_line_ids': [Command.create({'name': 'Baris', 'quantity': 1, 'price_unit': amount, 'account_id': (account or self.expense).id,
                                                 'tax_ids': [Command.set((tax or self.env['account.tax']).ids)]})]})
        if post:
            move.action_post()
        return move

    def _dp(self, amount=1000, **vals):
        return self._simple(amount, account=self.advance, **vals)

    def _deduct(self, bill, dp):
        dp.invoice_line_ids.with_context(vendor_dp_bill_id=bill.id).action_vendor_dp_deduct()

    # ------------------------------------------------------------------ potong
    def test_one_click_deducts_with_the_same_account_and_tax(self):
        dp = self._dp(tax=self.vat)
        bill = self._simple(5000, tax=self.vat, post=False)
        self.assertEqual(bill.vendor_dp_line_ids, dp.invoice_line_ids)
        self.assertEqual(dp.invoice_line_ids.with_context(vendor_dp_bill_id=bill.id).vendor_dp_left, 1000)
        self._deduct(bill, dp)
        line = bill.invoice_line_ids.filtered('vendor_dp_source_id')
        self.assertEqual((line.account_id, line.tax_ids, line.price_subtotal), (self.advance, self.vat, -1000))
        self.assertIn(dp.name, line.name)
        self.assertAlmostEqual(bill.amount_total, 4440)
        self.assertFalse(bill.vendor_dp_line_ids, 'sudah habis dipotong')
        bill.action_post()
        self.assertAlmostEqual(sum(self.env['account.move.line'].search([('account_id', '=', self.advance.id)]).mapped('balance')), 0)

    def test_taxes_included_in_the_price(self):
        self.vat.price_include_override = 'tax_included'
        dp = self._dp(1110, tax=self.vat)
        bill = self._simple(5550, tax=self.vat, post=False)
        self._deduct(bill, dp)
        self.assertAlmostEqual(bill.amount_total, 4440)
        self.assertAlmostEqual(bill.invoice_line_ids.filtered('vendor_dp_source_id').price_subtotal, -1000)

    def test_a_larger_down_payment_leaves_the_rest(self):
        dp = self._dp(1000)
        bill = self._simple(300, post=False)
        self._deduct(bill, dp)
        self.assertAlmostEqual(bill.amount_total, 0)
        after = self._simple(5000, post=False)
        self.assertEqual(dp.invoice_line_ids.with_context(vendor_dp_bill_id=after.id).vendor_dp_left, 700)
        self._deduct(after, dp)
        self.assertAlmostEqual(after.amount_total, 4300)

    def test_purchase_order_match_is_kept(self):
        dp = self._dp(200)
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        bill = self._bill((po.order_line, 10, 100), post=False)
        self._deduct(bill, dp)
        self.assertEqual((bill.match_state, bill.amount_total), ('matched', 800))

    def test_several_down_payments_put_the_same_order_first(self):
        po = self._po((self.goods, 10, 100))
        other, same = self._dp(100, ref='PO lain'), self._dp(200, ref=f'DP {po.name}')
        bill = self._bill((po.order_line, 10, 100), post=False)
        self.assertEqual(bill.vendor_dp_line_ids.move_id.ids, [same.id, other.id])

    # ------------------------------------------------------------------ tidak dipotong dua kali
    def test_deduction_typed_by_hand_is_counted(self):
        dp = self._dp(1000)
        bill = self._simple(5000, post=False)
        bill.write({'invoice_line_ids': [Command.create({'name': 'Potong DP', 'quantity': 1, 'price_unit': -1000, 'account_id': self.advance.id, 'tax_ids': [Command.clear()]})]})
        self.assertFalse(bill.vendor_dp_line_ids)
        self.assertFalse(self._simple(5000, post=False).vendor_dp_line_ids)
        with self.assertRaises(UserError):
            self._deduct(bill, dp)

    def test_core_order_down_payment_is_not_offered_twice(self):
        dp = self._dp(200)
        po = self._po((self.goods, 10, 100))
        wizard = self.env['bill.to.po.wizard'].with_context(active_ids=[-line.id for line in dp.invoice_line_ids], active_model='purchase.bill.line.match').create({
            'purchase_order_id': po.id, 'partner_id': self.vendor.id})
        wizard.action_add_downpayment()
        self._receive(po)
        po.action_create_invoice()
        bill = po.invoice_ids - dp
        self.assertEqual(bill.amount_total, 800)
        self.assertFalse(bill.vendor_dp_line_ids)

    def test_copied_bill_does_not_deduct_again(self):
        dp = self._dp(1000)
        bill = self._simple(5000, post=False)
        self._deduct(bill, dp)
        twin = bill.copy({'invoice_date': fields.Date.today()})
        self.assertFalse(twin.invoice_line_ids.vendor_dp_source_id)
        self.assertEqual((bill.amount_total, twin.amount_total), (4000, 5000), 'salinannya tidak ikut memotong')

    def test_more_than_the_down_payment_is_refused(self):
        dp = self._dp(1000)
        bill = self._simple(5000, post=False)
        self._deduct(bill, dp)
        bill.invoice_line_ids.filtered('vendor_dp_source_id').price_unit = -1500
        with self.assertRaisesRegex(UserError, 'melebihi'):
            bill.action_post()

    def test_reversed_documents(self):
        dp, kept = self._dp(1000), self._dp(400)
        dp._reverse_moves([{'invoice_date': fields.Date.today()}], cancel=True)
        bill = self._simple(5000, post=False)
        self.assertEqual(bill.vendor_dp_line_ids.move_id, kept, 'uang muka yang dibatalkan tidak ditawarkan, dan tidak mengurangi yang lain')
        self._deduct(bill, kept)
        bill.action_post()
        bill._reverse_moves([{'invoice_date': fields.Date.today()}], cancel=True)
        again = self._simple(5000, post=False)
        self.assertEqual(again.vendor_dp_line_ids.move_id, kept, 'tagihannya dibatalkan, jadi uang mukanya tersedia lagi')

    def test_deducted_down_payment_cannot_go_back_to_draft(self):
        dp = self._dp(1000)
        bill = self._simple(5000, post=False)
        self._deduct(bill, dp)
        with self.assertRaisesRegex(UserError, 'sudah dipotong'):
            dp.button_draft()
        bill.button_cancel()
        dp.button_draft()
        self.assertEqual(dp.state, 'draft')

    # ------------------------------------------------------------------ yang tidak ditawarkan
    def test_what_is_not_offered(self):
        self._dp(1000, partner=self.env['res.partner'].create({'name': 'Vendor Lain'}))
        self._dp(1000, post=False)
        self.assertFalse(self._simple(5000, post=False).vendor_dp_line_ids)
        dp = self._dp(1000)
        self.assertFalse(self._dp(500, post=False).vendor_dp_line_ids, 'tagihan uang muka lain bukan tagihan akhir')
        self.assertFalse(self._simple(5000, post=False, move_type='in_refund').vendor_dp_line_ids)
        posted = self._simple(5000)
        self.assertEqual(posted.vendor_dp_line_ids.move_id, dp, 'masih diperingatkan setelah dikonfirmasi')
        with self.assertRaisesRegex(UserError, 'draf'):
            self._deduct(posted, dp)

    def test_other_currency_is_mentioned_not_offered(self):
        other = self.setup_other_currency('EUR')
        self._dp(1000, currency_id=other.id)
        bill = self._simple(5000, post=False)
        self.assertFalse(bill.vendor_dp_line_ids)
        self.assertIn('€', bill.vendor_dp_note)

    def test_accountant_uses_it_from_the_form(self):
        dp = self._dp(1000)
        bill = self._simple(5000, post=False)
        tax = self.env.ref('clickerp_l10n_id_tax.group_tax_user', raise_if_not_found=False)      # melekat pada peran Akuntan
        accountant = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Akuntan DP', 'login': 'akuntan_dp', 'group_ids': [Command.set([self.env.ref('base.group_user').id, self.env.ref('account.group_account_invoice').id, *(tax.ids if tax else [])])]})
        with Form(bill.with_user(accountant)) as form:
            self.assertEqual(len(form.vendor_dp_line_ids), 1)
        dp.invoice_line_ids.with_user(accountant).with_context(vendor_dp_bill_id=bill.id).action_vendor_dp_deduct()
        self.assertAlmostEqual(bill.amount_total, 4000)

    def test_account_comes_from_the_chart(self):
        self.company.vendor_dp_account_id = False
        self.assertFalse(self._simple(5000, post=False).vendor_dp_line_ids)
        self.env['ir.model.data'].create({'module': 'account', 'name': f'{self.company.id}_l10n_id_11800000', 'model': 'account.account', 'res_id': self.advance.id})
        self.company._compute_vendor_dp_account()
        self.assertEqual(self.company.vendor_dp_account_id, self.advance)
