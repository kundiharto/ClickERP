from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSalesConfirmWithQuality(TransactionCase):
    """Regresi: peran Staf Penjualan harus bisa mengonfirmasi pesanan barang walau ada titik mutu di pengiriman."""

    def test_sales_role_confirms_goods_order_with_quality_point(self):
        env = self.env
        product = env['product.product'].create({'name': 'Barang QC Jual', 'type': 'consu', 'is_storable': True})
        out_type = env['stock.picking.type'].search([('code', '=', 'outgoing')], limit=1)
        point = env['clickerp.quality.point'].create({
            'title': 'Periksa kemasan keluar', 'picking_type_ids': [(6, 0, out_type.ids)], 'product_ids': [(6, 0, product.ids)]})
        sales = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Staf Jual QC', 'login': 'u_sales_qc', 'email': 'sales_qc@example.com',
            'group_ids': [(6, 0, [env.ref('clickerp_roles.role_sales').id])]})
        order = env['sale.order'].with_user(sales).create({
            'partner_id': env['res.partner'].create({'name': 'Pelanggan QC'}).id,
            'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 2})]})
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        checks = env['clickerp.quality.check'].search([('point_id', '=', point.id), ('picking_id', 'in', order.picking_ids.ids)])
        self.assertTrue(checks, 'Pemeriksaan mutu pengiriman harus tetap terbentuk')
