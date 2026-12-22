from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_barcode', 'zf1')
class TestGtinVariants(TransactionCase):
    """UPC-12 yang dipindai sebagai EAN-13 (nol di depan) tetap menemukan produk (ZF-009)."""

    def test_leading_zero_variants(self):
        p = self.env['product.product'].create({'name': 'Produk GTIN ZF', 'barcode': '036000291452'})
        S = self.env['clickerp.barcode.service']
        self.assertEqual(S._find_product('0036000291452')[0], p)
        self.assertFalse(S._find_product('0036000291453')[0])
        self.assertFalse(S._find_product('36000291452')[0], 'bukan panjang GTIN yang sah')
