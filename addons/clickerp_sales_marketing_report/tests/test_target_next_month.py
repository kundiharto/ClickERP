"""Target bulan depan: salinannya menuju bulan yang benar, dan Manajer Penjualan diingatkan sebelum bulannya mulai."""
from freezegun import freeze_time

from odoo import Command
from odoo.tests import tagged

from .common import GROUP, SalesReportCommon


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestTargetNextMonth(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.head = cls.person('manajer_uji', 'sales_team.group_sale_manager', GROUP + 'org', GROUP + 'targets')
        cls.env['clickerp.sales.target'].search([('company_id', '=', cls.company.id)]).unlink()

    def target(self, year, month, user=None, **vals):
        return self.env['clickerp.sales.target'].create({'year': year, 'month': month and str(month), 'user_id': (user or self.ani).id, 'line_ids': [Command.create({'metric_key': 'so_value', 'target_value': 2000, 'weight_pct': 100})], **vals})

    def window(self, user):
        wizard = self.env['clickerp.sales.target.copy'].with_user(user).create({})
        return (wizard.from_year, wizard.from_month), (wizard.to_year, wizard.to_month)

    def reminder(self, user):
        return [i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items'] if i['origin'] == 'Target Penjualan']

    # ------------------------------------------------------------------ salin target
    @freeze_time('2036-11-10 04:00:00')
    def test_copy_fills_this_month_while_it_is_empty(self):
        self.target(2036, 9)
        self.assertEqual(self.window(self.head), ((2036, '9'), (2036, '11')))

    @freeze_time('2036-12-10 04:00:00')
    def test_copy_moves_on_once_this_month_has_targets(self):
        self.target(2036, 11)
        self.target(2036, 12)
        self.assertEqual(self.window(self.head), ((2036, '12'), (2037, '1')), 'Desember disalin ke Januari tahun berikutnya')
        made = self.env['clickerp.sales.target'].search(self.env['clickerp.sales.target.copy'].with_user(self.head).create({}).action_copy()['domain'])
        self.assertEqual((made.year, made.month, made.user_id), (2037, '1', self.ani), 'cukup klik Salin')

    @freeze_time('2036-11-10 04:00:00')
    def test_yearly_and_inactive_targets_do_not_count(self):
        self.target(2036, 10)
        self.target(2036, False)
        self.target(2036, 11, is_active=False)
        self.assertEqual(self.window(self.head)[1], (2036, '11'))

    @freeze_time('2036-11-10 04:00:00')
    def test_leader_follows_the_targets_of_the_team(self):
        self.leader.group_ids += self.env.ref(GROUP + 'targets')
        self.target(2036, 11, self.budi)
        self.target(2036, 11, self.leader)
        self.assertEqual(self.window(self.leader)[1], (2036, '11'), 'target tim lain dan target dirinya sendiri bukan urusannya')
        self.target(2036, 11)
        self.assertEqual(self.window(self.leader), ((2036, '11'), (2036, '12')))

    # ------------------------------------------------------------------ pengingat
    def test_reminder_starts_on_the_chosen_day(self):
        with freeze_time('2036-11-24 04:00:00'):
            self.target(2036, 11)
            self.assertFalse(self.reminder(self.head))
        with freeze_time('2036-11-25 04:00:00'):
            [row] = self.reminder(self.head)
            self.assertIn('Desember 2036', row['title'])
            self.assertEqual((row['date'], row['action']['res_model'], row['action']['target']), ('2036-11-30', 'clickerp.sales.target.copy', 'new'))
            for user in (self.ani, self.leader, self.boss):
                self.assertFalse(self.reminder(user), user.login)
            self.policy.target_remind_day = 28
            self.assertFalse(self.reminder(self.head))
            self.policy.target_remind_day = 31
        with freeze_time('2036-11-30 04:00:00'):
            self.assertTrue(self.reminder(self.head), 'bulan yang lebih pendek tetap diingatkan di hari terakhirnya')
            self.policy.target_remind_day = 0
            self.assertFalse(self.reminder(self.head), '0 mematikan pengingatnya')

    @freeze_time('2036-12-27 04:00:00')
    def test_reminder_leaves_once_next_month_has_a_target(self):
        self.target(2036, 12)
        self.assertTrue(self.reminder(self.head))
        made = self.target(2037, 1)
        self.assertFalse(self.reminder(self.head))
        made.is_active = False
        self.assertTrue(self.reminder(self.head))
        self.target(2037, False)
        self.assertFalse(self.reminder(self.head), 'target setahun sudah mencakup Januari')

    @freeze_time('2036-12-27 04:00:00')
    def test_companies_that_never_set_targets_are_left_alone(self):
        self.assertFalse(self.reminder(self.head))
        self.target(2036, 7)
        [row] = self.reminder(self.head)
        wizard = self.env['clickerp.sales.target.copy'].with_user(self.head).with_context(**row['action']['context']).create({})
        self.assertEqual((wizard.from_month, wizard.to_year, wizard.to_month), ('7', 2037, '1'), 'dari pengingat, tujuannya selalu bulan depan')
