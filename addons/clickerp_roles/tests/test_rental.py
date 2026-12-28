"""Sewa alat dijalankan sebagai peran sebenarnya: siapa memesan, menyerahkan, memegang uang, dan hanya melihat."""
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_rental.tests.common import RentalCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestRentalRoles(RentalCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        person = lambda role: new_test_user(cls.env, f'peran_{role}', groups=f'clickerp_roles.role_{role}', email=f'peran_{role}@example.com')      # noqa: E731
        cls.sales, cls.keeper, cls.finance, cls.boss, cls.director = (person(role) for role in ('sales', 'warehouse', 'accountant', 'sales_manager', 'director'))

    def menus(self, user):
        """Menu yang benar-benar tampil: seluruh induknya juga terlihat."""
        visible = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()

        def shown(menu):
            return not menu or menu.id in visible and shown(menu.parent_id)
        return {name for name in ('menu_rental', 'menu_rental_calendar', 'menu_rental_equipment', 'menu_rental_rule', 'menu_rental_stock') if shown(self.env.ref(f'clickerp_rental.{name}'))}

    def test_01_whole_flow_with_real_roles(self):
        self.company.money_deposit_account_id = self.env['account.account'].create({'code': '998812', 'name': 'Titipan Sewa Peran', 'account_type': 'liability_payable', 'reconcile': True, 'non_trade': True})
        rental = self.book(0, 2)
        wizard = self.env['clickerp.rental.deposit'].with_user(self.finance).browse(rental.with_user(self.finance).action_receive_deposit()['res_id'])
        wizard.action_confirm()
        self.assertEqual(rental.deposit_state, 'held')
        self.step(rental, 'out')
        self.move_dates(rental, -4, -2)
        self.step(rental, 'back')
        self.assertTrue(rental.back_photo_ids.with_user(self.sales).raw)      # foto dari gudang terbaca sales
        rental.with_user(self.sales).action_bill_late()
        self.assertEqual((rental.state, rental.late_state, rental.deposit_state), ('returned', 'billed', 'due'))

    def test_02_menus_follow_the_work(self):
        self.assertEqual(self.menus(self.sales), {'menu_rental', 'menu_rental_calendar'})
        self.assertEqual(self.menus(self.keeper), {'menu_rental_stock'})
        self.assertTrue(self.menus(self.boss) >= {'menu_rental', 'menu_rental_calendar', 'menu_rental_equipment', 'menu_rental_rule'})
        self.assertTrue(self.menus(self.director) >= {'menu_rental', 'menu_rental_calendar'})

    def test_03_director_reads_and_changes_nothing(self):
        rental = self.book(0, 2).with_user(self.director)
        self.assertEqual(rental.price, 300000)
        for call in (rental.action_hand_over, rental.action_bill_late, rental.action_extend, rental.action_receive_deposit, rental.action_cancel_rental):
            with self.assertRaises(AccessError):
                call()

    def test_04_colleague_does_not_decide(self):
        mate = new_test_user(self.env, 'sewa_rekan', groups='clickerp_roles.role_sales', email='sewa_rekan@example.com')
        rental = self.book(0, 2).with_user(mate)
        self.assertEqual(rental.state, 'reserved')      # jadwalnya terbaca, supaya tidak menjanjikan alat yang sama
        with self.assertRaises(AccessError):
            rental.action_cancel_rental()

    def test_05_screens_open_for_each_role(self):
        rental = self.book(0, 2)
        for user in (self.sales, self.keeper, self.finance, self.boss, self.director):
            view = self.env['clickerp.rental'].with_user(user).get_view(view_type='form')
            self.assertIn('equipment_id', view['arch'])
            rental.with_user(user).web_read({'equipment_id': {'fields': {'display_name': {}}}, 'partner_id': {'fields': {'display_name': {}}}, 'state': {}, 'activity_ids': {}})
        self.assertNotIn('"price"', self.env['clickerp.rental'].with_user(self.keeper).get_view(view_type='form')['arch'])

    def test_06_deposit_is_not_in_sales_reports(self):
        order = self.book(0, 2).order_id
        self.env.flush_all()
        rows = self.env['sale.report'].search([('order_reference', '=', f'sale.order,{order.id}')])
        self.assertEqual(sum(rows.mapped('price_subtotal')), 300000)
