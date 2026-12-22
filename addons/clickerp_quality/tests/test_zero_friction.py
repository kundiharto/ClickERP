from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_quality', 'zf1')
class TestQualityScope(TransactionCase):
    """Titik kontrol tanpa produk/kategori harus terlihat jelas cakupannya (ZF-040)."""

    def test_scope_warning(self):
        ptype = self.env['stock.picking.type'].search([('code', '=', 'incoming')], limit=1)
        product = self.env['product.product'].create({'name': 'Produk Cakupan'})
        Point = self.env['clickerp.quality.point']
        self.assertIn('SEMUA produk', Point.create({'title': 'a', 'picking_type_ids': [(6, 0, ptype.ids)]}).scope_warning)
        self.assertIn('belum berlaku', Point.create({'title': 'b', 'product_ids': [(6, 0, product.ids)]}).scope_warning)
        self.assertFalse(Point.create({'title': 'c', 'picking_type_ids': [(6, 0, ptype.ids)], 'product_ids': [(6, 0, product.ids)]}).scope_warning)
