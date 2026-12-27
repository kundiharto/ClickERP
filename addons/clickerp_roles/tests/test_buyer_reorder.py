import ast

from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_insights_operation import OperationCase

KEY = 'clickerp_roles.buyer_reorder'


@tagged('post_install', '-at_install', 'clickerp_roles', 'buyer_reorder')
class TestBuyerReorder(OperationCase):
    """Staf Pembelian membuka daftar barang yang perlu dipesan ulang dan membuat permintaan pembeliannya sendiri."""

    def point(self, product=None, **vals):
        buy = self.env['stock.rule'].search([('action', '=', 'buy'), ('company_id', '=', self.company.id)], limit=1).route_id
        point = self.env['stock.warehouse.orderpoint'].with_user(self.warehouse_head).create({
            'product_id': (product or self.goods).id, 'location_id': self.warehouse.lot_stock_id.id, 'warehouse_id': self.warehouse.id, 'trigger': 'manual',
            'product_min_qty': 5, 'product_max_qty': 20, 'route_id': buy.id, **vals})
        self.env.flush_all()
        return point.sudo(False).with_user(self.env.user)

    def lines(self, points):
        return self.env['purchase.order.line'].sudo().search([('orderpoint_id', 'in', points.ids)])

    def test_buyer_orders_the_suggested_quantity(self):
        point = self.point()
        point.with_user(self.supply).action_buyer_reorder()
        line = self.lines(point)
        self.assertEqual((line.product_qty, line.order_id.state, line.order_id.user_id), (20, 'draft', self.supply))
        self.assertEqual((point.product_min_qty, point.product_max_qty, point.trigger), (5, 20, 'manual'))

    def test_second_click_adds_nothing(self):
        point = self.point()
        point.with_user(self.supply).action_buyer_reorder()
        with self.assertRaisesRegex(UserError, 'sudah'):
            point.with_user(self.supply).action_buyer_reorder()
        self.assertEqual(self.lines(point).product_qty, 20)

    def test_several_items_from_one_vendor_become_one_draft(self):
        other = self.env['product.product'].create({'name': 'Barang Lain', 'is_storable': True, 'seller_ids': [(0, 0, {'partner_id': self.vendor.id, 'price': 10})]})
        points = self.point() | self.point(other)
        result = points.with_user(self.supply).action_buyer_reorder()
        order = self.lines(points).order_id
        self.assertEqual((len(order), len(order.order_line)), (1, 2))
        self.assertEqual([link['label'] for link in result['params']['links']], [order.display_name])

    def test_points_made_by_the_system_still_name_the_order(self):
        point = self.point()
        self.env.cr.execute('UPDATE stock_warehouse_orderpoint SET create_uid = 1 WHERE id = %s', [point.id])
        self.env.invalidate_all()
        result = point.with_user(self.supply).action_buyer_reorder()
        self.assertFalse(point.exists())
        order = self.env['purchase.order.line'].sudo().search([('product_id', '=', self.goods.id), ('order_id.state', '=', 'draft')]).order_id
        self.assertEqual([link['label'] for link in result['params']['links']], [order.display_name])

    def test_limits_and_vendor_stay_locked(self):
        point = self.point().with_user(self.supply)
        for vals in ({'product_min_qty': 1}, {'product_max_qty': 99}, {'supplier_id': False}, {'trigger': 'auto'}):
            with self.assertRaises(AccessError):
                point.write(vals)
        with self.assertRaises(AccessError):
            point.action_replenish_auto()

    def test_only_items_that_are_bought(self):
        point = self.point(route_id=False)
        self.goods.route_ids = False
        self.env['stock.rule'].search([('action', '=', 'buy'), ('company_id', '=', self.company.id)]).active = False
        self.env.invalidate_all()
        with self.assertRaises(UserError):
            point.with_user(self.supply).action_buyer_reorder()
        self.assertFalse(self.lines(point))

    def test_item_without_a_vendor_is_named(self):
        self.goods.seller_ids.unlink()
        with self.assertRaisesRegex(UserError, 'Barang Insight'):
            self.point().with_user(self.supply).action_buyer_reorder()

    def test_the_company_can_switch_it_off(self):
        self.env['ir.config_parameter'].sudo().set_str(KEY, '0')
        point = self.point()
        self.assertFalse(point.with_user(self.supply).can_buyer_reorder)
        with self.assertRaises(AccessError):
            point.with_user(self.supply).action_buyer_reorder()
        self.assertTrue(point.with_user(self.warehouse_head).can_buyer_reorder, 'pengelola stok tidak terpengaruh')

    def test_setting_is_on_by_default_and_saved(self):
        self.env['ir.config_parameter'].sudo().search([('key', '=', KEY)]).unlink()
        settings = self.env['res.config.settings'].create({})
        self.assertTrue(settings.clickerp_buyer_reorder)
        settings.clickerp_buyer_reorder = False
        settings.execute()
        self.assertFalse(self.env['res.config.settings'].create({}).clickerp_buyer_reorder)
        self.assertFalse(self.point().with_user(self.supply).can_buyer_reorder)

    def test_people_outside_purchasing_are_refused(self):
        point = self.point()
        for user in (self.sales, self.accountant):
            with self.assertRaises(AccessError):
                point.with_user(user).action_buyer_reorder()

    def test_other_companies_stay_hidden(self):
        company = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1) or self.env['stock.warehouse'].create({'name': 'Gudang Lain', 'code': 'GLU', 'company_id': company.id})
        other = self.env['stock.warehouse.orderpoint'].create({'product_id': self.goods.id, 'location_id': warehouse.lot_stock_id.id, 'warehouse_id': warehouse.id, 'company_id': company.id, 'product_min_qty': 5, 'product_max_qty': 20})
        self.assertNotIn(other, self.env['stock.warehouse.orderpoint'].with_user(self.supply).search([]))
        with self.assertRaises(AccessError):
            other.with_user(self.supply).action_buyer_reorder()

    def test_menu_and_list_for_purchasing(self):
        menu = self.env.ref('clickerp_roles.menu_buyer_reorder')
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.supply)._visible_menu_ids())
        self.assertNotIn(menu.id, self.env['ir.ui.menu'].with_user(self.sales)._visible_menu_ids())
        view = self.env.ref('clickerp_roles.view_buyer_reorder_list')
        arch = etree.fromstring(self.env['stock.warehouse.orderpoint'].with_user(self.supply).get_views([(view.id, 'list')])['views']['list']['arch'])
        self.assertEqual((arch.get('create'), arch.get('edit'), arch.get('delete')), ('0', '0', '0'))
        self.assertTrue(arch.xpath("//header/button[@name='action_buyer_reorder']"))
        self.assertFalse(arch.xpath("//button[@name='action_replenish_auto']"))
        point, enough = self.point(), self.point(self.env['product.product'].create({'name': 'Stok Cukup', 'is_storable': True}), product_min_qty=0, product_max_qty=0)
        found = self.env['stock.warehouse.orderpoint'].with_user(self.supply).search(ast.literal_eval(self.env.ref('clickerp_roles.action_buyer_reorder').domain))
        self.assertIn(point, found)
        self.assertNotIn(enough, found)
