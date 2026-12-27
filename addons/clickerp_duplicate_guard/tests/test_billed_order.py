from odoo.exceptions import RedirectWarning
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestBilledOrder(TransactionCase):
    """Tombol Buat Tagihan pada order yang sudah ditagih penuh tidak lagi menghasilkan tagihan bernilai nol."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'PT Pemasok Tagihan', 'is_company': True})
        cls.product = cls.env['product.product'].create({'name': 'Kabel Tagihan', 'type': 'consu', 'purchase_method': 'purchase'})

    def order(self, method='purchase'):
        self.product.purchase_method = method
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': self.product.id, 'product_qty': 4, 'price_unit': 100_000, 'tax_ids': [(5,)]})]})
        order.sudo().write({'state': 'purchase'})
        return order

    def test_second_click_names_the_bill(self):
        order = self.order()
        order.action_create_invoice()
        bill = order.invoice_ids
        self.assertEqual(bill.amount_total, 400_000)
        with self.assertRaises(RedirectWarning) as caught:
            order.action_create_invoice()
        message, action = caught.exception.args[:2]
        self.assertIn(order.name, message)
        self.assertIn('400', message)
        self.assertEqual(action['res_id'], bill.id)
        self.assertEqual(order.invoice_ids, bill)

    def test_rest_and_new_orders_are_still_billed(self):
        order = self.order()
        order.action_create_invoice()
        order.invoice_ids.invoice_line_ids.quantity = 3
        order.action_create_invoice()
        self.assertEqual(sorted(order.invoice_ids.mapped('amount_total')), [100_000, 300_000])
        fresh = self.order()
        (order | fresh).action_create_invoice()
        self.assertEqual((len(order.invoice_ids), fresh.invoice_ids.amount_total), (2, 400_000))

    def test_cancelled_or_missing_bill_does_not_stop_it(self):
        order = self.order()
        order.action_create_invoice()
        order.invoice_ids.button_cancel()
        order.action_create_invoice()
        self.assertEqual(len(order.invoice_ids), 2)
        waiting = self.order('receive')
        waiting.action_create_invoice()
        self.assertEqual(len(waiting.invoice_ids), 1, 'Belum pernah ditagih: tetap boleh, mis. bayar di muka')
