from odoo.exceptions import AccessError
from odoo.tests import Form, tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyBackfill(SupplyCase):
    """PO yang sudah berjalan sebelum modul ini ada dikaitkan sekali, setelah usulannya diperiksa Administrator."""

    def setUp(self):
        super().setUp()
        self.company.supply_link_origin = False        # seperti PO dari sebelum modul dipasang
        self.chief = self.person('Admin Uji', 'role_admin')

    def wizard(self, *orders):
        """Usulan untuk pesanan di tes ini saja; database uji bisa berisi PO lain."""
        wizard = self.env['clickerp.supply.backfill'].with_user(self.chief).create({})
        wizard.line_ids.filtered(lambda l: l.order_name not in [o.name for o in orders]).unlink()
        return wizard

    def test_only_open_purchases(self):
        order, done = self.sell({self.goods: 5}), self.sell({self.cable: 2})
        purchase = self.buy({self.goods: 3}, origin=order.name)
        self.receive(self.buy({self.cable: 2}, origin=done.name))
        wizard = self.wizard(order, done)
        self.assertEqual([(l.purchase_name, l.order_name, l.product_id, l.qty, l.selected) for l in wizard.line_ids], [(purchase.name, order.name, self.goods, 3, True)])
        self.assertEqual(wizard._apply(), 1)
        self.assertEqual(self.state(order), 'open')
        self.assertEqual(order.order_line.supply_text, f'3 dipesan, 2 belum diproses · tiba {self.short(5)}')

    def test_suggestions_never_exceed_the_purchase(self):
        later, sooner = self.sell({self.goods: 5}, days=40), self.sell({self.goods: 5}, days=20)
        self.buy({self.goods: 7}, origin=f'{later.name}, {sooner.name}')
        lines = self.wizard(later, sooner).line_ids
        self.assertEqual({l.order_name: l.qty for l in lines}, {sooner.name: 5, later.name: 2})

    def test_unselected_rows_stay(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        action = self.env.ref('clickerp_order_supply.server_supply_backfill').with_user(self.chief).run()
        wizard = self.env[action['res_model']].with_user(self.chief).browse(action['res_id'])
        row = wizard.line_ids.filtered(lambda l: l.order_name == order.name)
        (wizard.line_ids - row).unlink()
        with Form(wizard) as form, form.line_ids.edit(0) as line:
            line.selected = False
        self.assertEqual(wizard._apply(), 0)
        self.assertFalse(purchase.order_line.move_ids.move_dest_ids)

    def test_twice_adds_nothing(self):
        order = self.sell({self.goods: 5})
        self.buy({self.goods: 5}, origin=order.name)
        first, second = self.wizard(order), self.wizard(order)
        self.assertEqual(first._apply(), 1)
        self.assertEqual(second._apply(), 0, 'jendela lain yang masih terbuka')
        self.assertFalse(self.wizard(order).line_ids)

    def test_only_the_administrator(self):
        with self.assertRaises(AccessError):
            self.env['clickerp.supply.backfill'].with_user(self.supply).create({})

    def test_settings_defaults(self):
        company = self.env['res.company'].create({'name': 'Perusahaan Baru'})
        names = ('supply_link_origin', 'supply_link_waiting', 'supply_release_auto', 'supply_stock_allocates')
        self.assertEqual([company[name] for name in names], [True, False, False, False])
        settings = self.env['res.config.settings'].with_company(company).create({'supply_stock_allocates': True})
        settings.execute()
        self.assertTrue(company.supply_stock_allocates)
