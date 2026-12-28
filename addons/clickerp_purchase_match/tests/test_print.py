from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_purchase_match')
class TestPurchasePrint(TransactionCase):

    def test_total_in_words(self):
        order = self.env['purchase.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Pemasok Cetak'}).id, 'order_line': [
            (0, 0, {'product_id': self.env['product.product'].create({'name': 'Barang Cetak', 'type': 'consu'}).id, 'product_qty': 1, 'price_unit': 1500000, 'tax_ids': [(5,)]})]})
        for on in (True, False):
            self.env.company.display_invoice_amount_total_words = on
            text = str(self.env['ir.actions.report']._render_qweb_html('purchase.report_purchaseorder', order.ids)[0], 'utf-8')
            self.assertEqual('Terbilang' in text, on)
