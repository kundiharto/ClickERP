"""Kontrak yang masanya hampir habis muncul sendiri di Pekerjaan Saya milik salesnya, lalu hilang setelah diurus."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_subscriptions')
class TestTermReminder(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.today = cls.env.company._clickerp_local_day()
        cls.monthly, cls.yearly = cls.env.ref('clickerp_subscriptions.plan_monthly'), cls.env.ref('clickerp_subscriptions.plan_yearly')
        (cls.monthly | cls.yearly).send_invoice_email = False
        user = lambda login, groups: new_test_user(cls.env, login, groups, tz='Asia/Jakarta', email=f'{login}@example.com')
        cls.sales, cls.mate = user('kontrak_sales', 'sales_team.group_sale_salesman'), user('kontrak_rekan', 'sales_team.group_sale_salesman_all_leads')
        cls.boss = user('kontrak_manajer', 'sales_team.group_sale_manager')
        cls.admin = user('kontrak_admin', 'clickerp_subscriptions.group_subscription_manager')
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Kontrak Uji', 'email': 'kontrak@example.com'})
        cls.service = cls.env['product.product'].create({'name': 'Layanan Uji', 'type': 'service', 'list_price': 100000, 'clickerp_recurring': True, 'invoice_policy': 'order', 'taxes_id': False})
        cls.policy = cls.env['clickerp.subscription.policy']._for(cls.env.company)

    def contract(self, ends_in=35, plan=None, user=None, bill=True):
        """Kontrak yang masa satu tahunnya berakhir sekian hari lagi."""
        order = self.env['sale.order'].create({
            'partner_id': self.customer.id, 'plan_id': (plan or self.yearly).id, 'sub_start_date': self.today + timedelta(days=ends_in) - relativedelta(years=1),
            'user_id': (self.sales if user is None else user).id, 'order_line': [(0, 0, {'product_id': self.service.id, 'product_uom_qty': 1, 'price_unit': 100000})]})
        order.action_confirm()
        while bill and order.sub_next_invoice_date <= self.today:
            order._sub_create_invoice()
        return order

    def work(self, user):
        return [i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items'] if i['origin'] in ('Kontrak hampir berakhir', 'Kontrak tanpa sales')]

    def test_appears_once_for_its_salesperson(self):
        near, _far = self.contract(), self.contract(ends_in=200)
        mails = self.env['mail.mail'].search_count([])
        items = self.work(self.sales)
        self.assertEqual([i['res_id'] for i in items], [near.id])
        self.assertEqual((items[0]['date'], near.sub_term_end), (str(self.today + timedelta(days=35)), self.today + timedelta(days=35)))
        self.assertIn(self.customer.name, items[0]['title'])
        self.assertIn('Perpanjang', items[0]['sub'])
        self.assertFalse(self.work(self.mate) or self.work(self.boss), 'kontrak orang lain tidak menumpuk di daftar rekan atau manajernya')
        self.assertEqual(self.env['mail.mail'].search_count([]), mails, 'tidak ada pesan ke pelanggan')
        near.activity_schedule('mail.mail_activity_data_todo', summary='Telepon tahun depan', user_id=self.sales.id, date_deadline=self.today + timedelta(days=300))
        self.assertEqual(len(self.work(self.sales)), 1, 'aktivitas lain di kontraknya tidak menyembunyikan pengingatnya')

    def test_days_follow_the_setting(self):
        self.contract()
        self.policy.ahead_days = 30
        self.assertFalse(self.work(self.sales))
        self.policy.ahead_days = 35
        self.assertTrue(self.work(self.sales))
        self.policy.remind = False
        self.assertFalse(self.work(self.sales), 'bisa dimatikan')

    def test_leaves_once_the_renewal_is_offered(self):
        order = self.contract()
        renewal = self.env['sale.order'].browse(order.with_user(self.sales).action_sub_renew()['res_id'])
        self.assertFalse(self.work(self.sales))
        renewal.user_id = self.boss
        self.assertFalse(self.work(self.sales), 'penawaran yang dipegang orang lain tetap terhitung')
        renewal.validity_date = self.today - timedelta(days=1)
        self.assertTrue(self.work(self.sales), 'penawarannya kedaluwarsa tanpa jawaban')
        renewal.validity_date = self.today + timedelta(days=9)
        self.assertFalse(self.work(self.sales))
        renewal._action_cancel()
        self.assertTrue(self.work(self.sales), 'penawarannya batal, jadi kontraknya perlu diurus lagi')

    def test_an_offer_from_last_year_does_not_hide_this_year(self):
        order = self.contract()
        renewal = self.env['sale.order'].browse(order.action_sub_renew()['res_id'])
        renewal.validity_date = False
        self.env.flush_all()
        self.env.cr.execute('UPDATE sale_order SET create_date = %s WHERE id = %s', (fields.Datetime.now() - timedelta(days=400), renewal.id))
        self.env.invalidate_all()
        self.assertTrue(self.work(self.sales))

    def test_leaves_when_closed_or_scheduled_to_close(self):
        closed, planned = self.contract(), self.contract(ends_in=40)
        reason = self.env.ref('clickerp_subscriptions.reason_other')
        closed.with_user(self.sales).action_sub_close(reason)      # fakturnya bukan atas nama sales, tetapi kontraknya tetap bisa ia urus
        self.assertEqual([i['res_id'] for i in self.work(self.sales)], [planned.id])
        planned.action_sub_close(reason, planned.sub_next_invoice_date)
        self.assertFalse(self.work(self.sales), 'sudah diputuskan berhenti')

    def test_next_period_starts_clean(self):
        order = self.contract(ends_in=0, bill=False)
        order._sub_create_invoice()
        self.assertEqual(order.sub_term_end, self.today)
        self.assertTrue(self.work(self.sales))
        order._sub_create_invoice()
        self.assertEqual(order.sub_term_end, self.today + relativedelta(years=1))
        self.assertFalse(self.work(self.sales), 'periode barunya baru diingatkan tahun depan')

    def test_monthly_contract_is_reminded_once_a_year(self):
        """Penagihannya bulanan, tetapi harganya ditinjau per masa kontrak, bukan tiap bulan."""
        near, young = self.contract(plan=self.monthly), self.contract(ends_in=200, plan=self.monthly)
        self.assertEqual(near.sub_term_end, self.today + timedelta(days=35))
        self.assertEqual([i['res_id'] for i in self.work(self.sales)], [near.id])
        self.assertLess(young.sub_next_invoice_date, self.today + timedelta(days=35), 'tagihan bulanannya dekat, masanya belum')
        self.policy.term_months = 6
        self.assertEqual(young.sub_term_end, young.sub_start_date + relativedelta(months=6))

    def test_contract_without_salesperson_reaches_the_manager(self):
        self.contract(user=self.env['res.users'])
        gone = self.contract()
        gone.user_id = leaver = new_test_user(self.env, 'kontrak_keluar', 'sales_team.group_sale_salesman')
        leaver.active = False
        items = self.work(self.boss)
        self.assertEqual([(i['origin'], i['title']) for i in items], [('Kontrak tanpa sales', '2 kontrak hampir berakhir belum punya sales')])
        self.assertEqual(self.env['sale.order'].with_user(self.boss).search(items[0]['action']['domain']), self.env['sale.order'].search([('partner_id', '=', self.customer.id)]))
        self.assertFalse(self.work(self.sales) or self.work(self.mate))

    def test_many_contracts_do_not_flood_the_list(self):
        for day in range(7):
            self.contract(ends_in=20 + day)
        items = self.work(self.sales)
        self.assertEqual(len(items), 6, 'lima yang terdekat dan satu ringkasan')
        self.assertIn('2 kontrak lain', items[-1]['title'])

    def test_filter_matches_the_reminder(self):
        near, far = self.contract(), self.contract(ends_in=200)
        self.assertEqual((near | far).with_user(self.sales).search([('id', 'in', (near | far).ids), ('sub_term_due', '=', True)]), near)
        self.assertEqual((near.sub_term_due, far.sub_term_due), (True, False))

    def test_setting_belongs_to_the_manager(self):
        self.assertEqual((self.policy.remind, self.policy.ahead_days, self.policy.term_months), (True, 60, 12))
        self.policy.with_user(self.admin).ahead_days = 45
        with self.assertRaises(AccessError):
            self.policy.with_user(self.sales).ahead_days = 5
        self.assertEqual(self.env['clickerp.subscription.policy'].with_user(self.admin)._open()['res_id'], self.policy.id)
