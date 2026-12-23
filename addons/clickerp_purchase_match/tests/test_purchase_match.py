from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import MatchCommon


@tagged('post_install', '-at_install', 'clickerp_purchase_match')
class TestPurchaseMatch(MatchCommon):

    # ------------------------------------------------------------------ jumlah
    def test_01_status_follows_the_receipt(self):
        po = self._po((self.goods, 10, 100))
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual(bill.match_state, 'mismatch')
        self.assertIn('Lebih 10', bill.match_issues)
        self.assertIn('dari yang diterima', bill.match_issues)
        self._receive(po, 8)
        self.assertEqual(bill.match_state, 'mismatch', 'baru sebagian yang datang')
        self.assertIn('Lebih 2 ', bill.match_issues)
        self._receive(po)
        self.assertEqual(bill.match_state, 'matched', 'lepas sendiri begitu sisanya diterima')
        self.assertFalse(bill.match_issues)

    def test_02_partial_bills(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po, 6)
        first = self._bill((po.order_line, 4, 100))
        second = self._bill((po.order_line, 2, 100))
        self.assertEqual((first | second).mapped('match_state'), ['matched', 'matched'])
        third = self._bill((po.order_line, 3, 100))
        self.assertEqual((first.match_state, second.match_state, third.match_state), ('matched', 'matched', 'mismatch'))
        self.assertIn('6 sudah ditagih di tagihan lain', third.match_issues)

    def test_03_paid_bill_goes_first(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        first = self._bill((po.order_line, 10, 100))
        second = self._bill((po.order_line, 10, 100))
        self.assertEqual((first.match_state, second.match_state), ('matched', 'mismatch'))
        self._pay(second)
        self.assertEqual((first.match_state, second.match_state), ('mismatch', 'matched'), 'yang sudah dibayar memakai jatah barangnya')

    def test_04_draft_and_cancelled_bills_do_not_count(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        draft = self._bill((po.order_line, 10, 100), post=False)
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual(bill.match_state, 'matched')
        self.assertEqual(draft.match_state, 'mismatch', 'draf diperingatkan bahwa barangnya sudah ditagih')
        bill.button_draft()
        bill.button_cancel()
        self.assertEqual(draft.match_state, 'matched')

    def test_05_return_and_credit_note(self):
        po = self._po((self.goods, 10, 100))
        picking = self._receive(po)
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual(bill.match_state, 'matched')
        self._return(picking, 3)
        self.assertEqual(po.order_line.qty_received, 7)
        self.assertEqual(bill.match_state, 'mismatch')
        refund = self._bill((po.order_line, 2, 100), move_type='in_refund')
        self.assertEqual(bill.match_state, 'mismatch', 'nota kredit masih kurang 1')
        self.assertIn('Lebih 1 ', bill.match_issues)
        self._bill((po.order_line, 1, 100), move_type='in_refund')
        self.assertEqual((bill.match_state, refund.match_state), ('matched', 'matched'))
        self.assertIn('Cocok setelah nota kredit', bill.match_details)

    def test_06_credit_note_larger_than_billed(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        self._bill((po.order_line, 5, 100))
        refund = self._bill((po.order_line, 6, 100), move_type='in_refund')
        self.assertEqual(refund.match_state, 'mismatch')
        self.company.match_policy = 'hold'
        self.assertFalse(refund.match_hold, 'nota kredit tidak pernah ditahan')

    # ------------------------------------------------------------------ harga
    def test_10_price_difference_both_ways(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        high = self._bill((po.order_line, 5, 110))
        low = self._bill((po.order_line, 5, 90))
        self.assertIn('Harga lebih tinggi 10%', high.match_issues)
        self.assertIn('Harga lebih rendah 10%', low.match_issues)
        self.assertEqual((high | low).mapped('match_state'), ['mismatch', 'mismatch'])

    def test_11_price_credit_note_settles_the_difference(self):
        """Nota kredit koreksi harga (jumlah sama, harga selisih) tidak boleh membuka jatah barang baru."""
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        bill = self._bill((po.order_line, 10, 110))
        self._bill((po.order_line, 10, 10), move_type='in_refund')
        self.assertEqual(bill.match_state, 'matched')
        again = self._bill((po.order_line, 10, 100))
        self.assertEqual(again.match_state, 'mismatch', 'barang yang sama ditagih dua kali')

    def test_12_discount(self):
        po = self._po((self.goods, 10, 100, self.unit, 10))
        self._receive(po)
        self.assertEqual(self._bill((po.order_line, 5, 90)).match_state, 'matched')
        self.assertEqual(self._bill((po.order_line, 5, 100, {'discount': 10})).match_state, 'matched')

    def test_13_tolerance(self):
        po = self._po((self.goods, 100, 100))
        self._receive(po, 100)
        bill = self._bill((po.order_line, 102, 103))
        self.assertEqual(bill.match_state, 'mismatch')
        self.company.match_qty_tolerance = 2
        self.assertNotIn('Lebih', bill.match_issues)
        self.company.match_price_tolerance = 3
        self.assertEqual(bill.match_state, 'matched')
        self.company.match_price_tolerance = 2.9
        self.assertEqual(bill.match_state, 'mismatch')
        with self.assertRaises(ValidationError):
            self.company.match_price_tolerance = -1

    def test_14_tax_included_price(self):
        tax = self.env['account.tax'].create({'name': 'PPN 11% termasuk', 'amount': 11, 'type_tax_use': 'purchase', 'price_include_override': 'tax_included'})
        po = self._po((self.goods, 7, 111))
        po.order_line.tax_ids = tax
        self._receive(po)
        self.assertEqual(self._bill((po.order_line, 3, 111, {'tax_ids': [(6, 0, tax.ids)]})).match_state, 'matched')
        self.assertEqual(self._bill((po.order_line, 4, 100)).match_state, 'matched', 'harga tanpa pajak yang setara')

    # ------------------------------------------------------------------ satuan dan mata uang
    def test_20_different_unit(self):
        po = self._po((self.goods, 2, 120, self.dozen))
        self._receive(po)
        self.assertEqual(self._bill((po.order_line, 24, 10, {'product_uom_id': self.unit.id})).match_state, 'matched')
        over = self._bill((po.order_line, 12, 11, {'product_uom_id': self.unit.id}))
        self.assertIn('Lebih 1 ', over.match_issues)
        self.assertIn('Harga lebih tinggi 10%', over.match_issues)

    def test_21_foreign_currency(self):
        foreign = self.env['res.currency'].with_context(active_test=False).search([('id', '!=', self.company.currency_id.id)], limit=1)
        foreign.active = True
        foreign.rate_ids.unlink()
        self.env['res.currency.rate'].create({'name': '2020-01-01', 'currency_id': foreign.id, 'company_id': self.company.id, 'rate': 2})
        po = self._po((self.goods, 10, 100), currency=foreign)
        self._receive(po)
        self.assertEqual(self._bill((po.order_line, 5, 100), currency=foreign).match_state, 'matched')
        self.assertEqual(self._bill((po.order_line, 2, 50)).match_state, 'matched', 'order valas ditagih dalam mata uang perusahaan')
        self.assertIn('lebih tinggi 10%', self._bill((po.order_line, 1, 55)).match_issues)
        local = self._po((self.goods, 10, 100))
        self._receive(local)
        self.assertEqual(self._bill((local.order_line, 5, 200), currency=foreign).match_state, 'matched')
        custom = self._bill((local.order_line, 5, 300), currency=foreign, post=False)
        self.assertEqual(custom.match_state, 'mismatch')
        custom.invoice_currency_rate = 3
        self.assertEqual(custom.match_state, 'matched', 'kurs yang diisi di tagihan dipakai')

    # ------------------------------------------------------------------ jasa, kebijakan, baris lain
    def test_30_service_without_receipt(self):
        po = self._po((self.service, 10, 100))
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual(bill.match_state, 'matched')
        self.assertIn('Jasa tanpa penerimaan', bill.match_details)
        po.order_line.qty_received = 4
        self.assertEqual(bill.match_state, 'mismatch', 'jumlah yang dicatat selesai dipakai bila ada')
        other = self._po((self.service, 10, 100))
        self.assertEqual(self._bill((other.order_line, 11, 100)).match_state, 'mismatch')

    def test_31_billed_on_order(self):
        po = self._po((self.prepaid, 10, 100))
        self.assertEqual(self._bill((po.order_line, 10, 100)).match_state, 'matched')
        over = self._bill((po.order_line, 1, 100))
        self.assertIn('dari order', over.match_issues)

    def test_32_lines_outside_the_order(self):
        po = self._po((self.goods, 10, 100))
        self._receive(po)
        bill = self._bill((po.order_line, 10, 100), (None, 1, 50))
        self.assertIn('Ongkir: Baris ini tidak ada di order pembelian', bill.match_issues)
        self.assertEqual(self._bill((None, 1, 50)).match_state, 'no_order')
        self.assertFalse(self.init_invoice('out_invoice', products=self.goods).match_state, 'faktur pelanggan tidak ikut')

    def test_33_down_payment(self):
        po = self._po((self.goods, 10, 100))
        goods = po.order_line
        down = self.env['purchase.order.line'].create({'order_id': po.id, 'name': 'Uang muka', 'is_downpayment': True, 'product_qty': 0, 'price_unit': 300})
        bill = self._bill((down, 1, 300, {'is_downpayment': True, 'product_uom_id': False}))
        self.assertIn('Uang muka', bill.match_issues)
        self._receive(po)
        final = self._bill((goods, 10, 100), (down, -1, 300, {'is_downpayment': True, 'product_uom_id': False}))
        self.assertEqual(final.match_state, 'matched')

    def test_34_cancelled_order(self):
        po = self._po((self.goods, 10, 100))
        bill = self._bill((po.order_line, 10, 100), post=False)
        po.button_cancel()
        self.assertIn('Order belum dikonfirmasi atau dibatalkan', bill.match_issues)

    def test_35_details_are_escaped(self):
        self.goods.name = '<b>Kertas</b>'
        po = self._po((self.goods, 1, 100))
        self.assertNotIn('<b>Kertas', self._bill((po.order_line, 1, 100)).match_details)

    # ------------------------------------------------------------------ penahanan
    def test_40_flag_only_by_default(self):
        self.assertEqual(self.company.match_policy, 'flag')
        po = self._po((self.goods, 10, 100))
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual((bill.match_state, bill.match_hold), ('mismatch', False))
        self._pay(bill)
        self.assertIn(bill.payment_state, ('paid', 'in_payment'))

    def test_41_hold_blocks_every_way_to_pay(self):
        self.company.match_policy = 'hold'
        po = self._po((self.goods, 10, 100))
        bill = self._bill((po.order_line, 10, 100))
        other = self._bill((None, 1, 50))
        self.assertTrue(bill.match_hold)
        self.assertFalse(other.match_hold)
        with self.assertRaisesRegex(UserError, bill.name):
            bill.action_register_payment()
        with self.assertRaises(UserError):
            (bill | other).action_force_register_payment()
        with self.assertRaises(UserError):
            self._pay(bill | other)
        advance = self.env['account.payment'].create({'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': self.vendor.id, 'amount': 1000})
        advance.action_post()
        payable = advance.move_id.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        if payable:
            with self.assertRaises(UserError):
                bill.js_assign_outstanding_line(payable.id)
        linked = self.env['account.payment'].create({'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': self.vendor.id,
                                                     'amount': 1000, 'invoice_ids': [(6, 0, bill.ids)]})
        with self.assertRaises(UserError):
            linked.action_post()
        self._pay(other)
        self._receive(po)
        self.assertFalse(bill.match_hold)
        self._pay(bill)
        self.assertIn(bill.payment_state, ('paid', 'in_payment'))

    def test_42_hold_without_order_is_optional(self):
        self.company.match_policy = 'hold'
        bill = self._bill((None, 1, 50))
        self.company.match_hold_no_order = True
        self.assertTrue(bill.match_hold)
        with self.assertRaises(UserError):
            self._pay(bill)

    def test_43_credit_note_can_still_be_applied(self):
        self.company.match_policy = 'hold'
        po = self._po((self.goods, 10, 100))
        bill = self._bill((po.order_line, 10, 100))
        refund = self._bill((None, 1, 200), move_type='in_refund')
        line = refund.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        bill.js_assign_outstanding_line(line.id)
        self.assertEqual(bill.amount_residual, 800)

    def test_44_customer_payment_is_untouched(self):
        self.company.match_policy = 'hold'
        self.company.match_hold_no_order = True
        invoice = self.init_invoice('out_invoice', products=self.goods, post=True, amounts=[100])
        self._pay(invoice)
        self.assertIn(invoice.payment_state, ('paid', 'in_payment'))

    # ------------------------------------------------------------------ layar
    def test_50_open_documents_and_search(self):
        po = self._po((self.goods, 10, 100))
        picking = self._receive(po, 4)
        bill = self._bill((po.order_line, 10, 100))
        self.assertEqual(bill.action_match_open_orders()['res_id'], po.id)
        self.assertEqual(bill.match_receipt_count, 2)
        self.assertIn(picking.id, bill.action_match_open_receipts()['domain'][0][2])
        self.assertIn(bill, self.env['account.move'].search([('match_state', '=', 'mismatch')]))

    def test_51_settings(self):
        settings = self.env['res.config.settings'].create({'match_policy': 'hold', 'match_qty_tolerance': 5, 'match_price_tolerance': 1, 'match_hold_no_order': True})
        settings.execute()
        self.assertEqual((self.company.match_policy, self.company.match_qty_tolerance, self.company.match_price_tolerance, self.company.match_hold_no_order),
                         ('hold', 5, 1, True))

    def test_52_new_bill_form_shows_the_comparison(self):
        po = self._po((self.goods, 10, 100))
        action = po.action_create_invoice() if po.order_line.qty_to_invoice else None
        self.assertIsNone(action)
        self._receive(po, 6)
        po.action_create_invoice()
        bill = po.invoice_ids
        bill.invoice_date = fields.Date.today()
        self.assertEqual((bill.invoice_line_ids.quantity, bill.match_state), (6, 'matched'))
