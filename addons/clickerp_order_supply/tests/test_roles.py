from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyRoles(SupplyCase):
    """Siapa mengatur alokasi, dan apa yang tidak pernah sampai ke sales."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.people = {name: cls.person(f'Uji {name}', name) for name in (
            'role_supply', 'role_supply_manager', 'role_admin', 'role_warehouse', 'role_director', 'role_sales', 'role_sales_admin', 'role_sales_manager')}

    def setUp(self):
        super().setUp()
        self.company.supply_link_origin = False
        self.sale = self.sell({self.goods: 5})
        self.purchase_order = self.buy({self.goods: 5}, origin=self.sale.name)
        self.incoming, self.outgoing = self.purchase_order.picking_ids.move_ids, self.sale.order_line.move_ids

    def report(self, name):
        return self.env['stock.allocation.report'].with_user(self.people[name])

    def opened(self, name):
        return self.report(name).get_report_data({'context': {'active_model': 'stock.picking', 'active_ids': self.incoming.picking_id.ids}})

    def test_role_matrix(self):
        allowed = {'role_supply', 'role_supply_manager', 'role_admin'}
        for name in self.people:
            with self.subTest(role=name):
                args = (self.incoming.ids, self.outgoing.ids, 5)
                if name in allowed:
                    self.report(name).action_assign(*args)
                    self.assertEqual(self.outgoing.move_orig_ids, self.incoming)
                    self.report(name).action_unassign(*args)
                    self.assertFalse(self.outgoing.move_orig_ids)
                    continue
                for method in ('action_assign', 'action_unassign'):
                    with self.assertRaises(AccessError):
                        getattr(self.report(name), method)(*args)

    def test_who_opens_the_screen(self):
        for name in self.people:
            with self.subTest(role=name):
                if name in ('role_sales', 'role_sales_admin', 'role_sales_manager'):
                    with self.assertRaises(AccessError):
                        self.opened(name)
                else:
                    self.assertEqual(self.opened(name)['product_lines'][0]['free_qty'], 5)

    def test_warehouse_allocates_when_the_company_says_so(self):
        self.company.supply_stock_allocates = True
        self.report('role_warehouse').action_assign(self.incoming.ids, self.outgoing.ids, 5)
        self.assertEqual(self.outgoing.move_orig_ids, self.incoming)

    def test_other_company_goods_are_out_of_reach(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain'})
        user = self.people['role_supply']
        user.sudo().write({'company_ids': [(6, 0, other.ids)], 'company_id': other.id})
        with self.assertRaises(AccessError):
            self.report('role_supply').action_assign(self.incoming.ids, self.outgoing.ids, 5)

    def test_buyer_sees_the_order_number(self):
        need = self.opened('role_supply')['product_lines'][0]['needs'][0]
        self.assertEqual(need['source']['display_name'], self.sale.display_name)
        self.report('role_supply').action_assign(self.incoming.ids, self.outgoing.ids, 5)
        line = self.purchase_order.order_line.with_user(self.people['role_supply'])
        self.env.invalidate_all()
        self.assertEqual(line.supply_for, f'{self.sale.name} (5)')
        action = line.order_id.action_supply_allocate()
        self.assertEqual((action['tag'], action['context']['active_ids']), ('allocation_report', self.incoming.picking_id.ids))

    def test_linking_gives_no_extra_rights(self):
        buyer = self.people['role_supply']
        self.report('role_supply').action_assign(self.incoming.ids, self.outgoing.ids, 5)
        with self.assertRaises(AccessError):
            self.sale.with_user(buyer).write({'note': 'x'})
        with self.assertRaises(AccessError):
            self.sale.order_line.with_user(buyer).write({'product_uom_qty': 9})

    def test_sales_cannot_reach_vendor_data(self):
        self.report('role_supply').action_assign(self.incoming.ids, self.outgoing.ids, 5)
        self.sync()
        self.sales.sudo().group_ids = [(4, self.env.ref('base.group_allow_export').id)]
        lines = self.sale.order_line.with_user(self.sales)
        fields = [name for name in lines._fields if name.startswith('supply_')]
        seen = f"{lines.read(fields)} {lines.export_data(fields)['datas']} {lines.search_read([('id', 'in', lines.ids)], fields)}"
        self.assertIn('Dipesan', seen)
        for secret in (self.vendor.name, self.purchase_order.name, '54321'):
            self.assertNotIn(secret, seen)
        for model in ('clickerp.supply.need', 'clickerp.supply.release', 'purchase.order.line'):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.sales).search_read([], ['product_id'])
