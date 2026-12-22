from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_mps', 'zf1')
class TestMpsFromReorderRule(TransactionCase):
    def test_safety_stock_from_reorder_rule(self):
        p = self.env['product.product'].create({'name': 'Produk MPS ZF', 'type': 'consu', 'is_storable': True})
        wh = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.env['stock.warehouse.orderpoint'].create({'product_id': p.id, 'warehouse_id': wh.id, 'location_id': wh.lot_stock_id.id, 'product_min_qty': 15, 'product_max_qty': 40})
        line = self.env['clickerp.mps.line'].new({'product_id': p.id, 'warehouse_id': wh.id})
        line._onchange_product_reorder()
        self.assertEqual(line.safety_stock, 15)
        line.safety_stock = 3
        line._onchange_product_reorder()
        self.assertEqual(line.safety_stock, 3)
