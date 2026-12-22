from datetime import date

from freezegun import freeze_time

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.clickerp_dashboard.models.period import Period, change


@tagged('post_install', '-at_install')
class TestPeriod(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Asia/Jakarta'

    def test_01_month_compares_the_same_number_of_days(self):
        with freeze_time('2026-12-22 05:00:00'):
            p = Period(self.env, 'month')
        self.assertEqual((p.start, p.end, p.prev_start, p.prev_end), (date(2026, 12, 1), date(2026, 12, 22), date(2026, 11, 1), date(2026, 11, 22)))
        self.assertEqual((p.bucket, p.size, len(p.labels())), ('day', 22, 22))

    def test_02_previous_never_overlaps_current(self):
        with freeze_time('2026-03-31 05:00:00'):
            p = Period(self.env, 'month')
        self.assertEqual((p.prev_start, p.prev_end), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(p.labels()[-1]['prev_title'], '', 'Februari tidak punya hari ke-31')
        with freeze_time('2026-05-31 05:00:00'):
            p = Period(self.env, 'quarter')
        self.assertLess(p.prev_end, p.start)

    def test_03_today_follows_the_user_timezone(self):
        with freeze_time('2026-12-21 18:00:00'):  # sudah 22 Desember pukul 01.00 di Jakarta
            p = Period(self.env, '7d')
        self.assertEqual(p.end, date(2026, 12, 22))
        self.assertEqual(p.between('res.partner', 'create_date', p.end, p.end),
                         [('create_date', '>=', '2026-12-21 17:00:00'), ('create_date', '<', '2026-12-22 17:00:00')])

    def test_04_custom_range(self):
        p = Period(self.env, 'custom', '2026-11-01', '2026-11-30')
        self.assertEqual((p.prev_start, p.prev_end), (date(2026, 10, 2), date(2026, 10, 31)))
        self.assertEqual(Period(self.env, 'custom', '2026-01-01', '2026-03-31').bucket, 'week')
        self.assertEqual(Period(self.env, 'custom', '2024-01-01', '2026-12-31').size, 36)
        for a, b in ((None, None), ('2026-02-01', '2026-01-01'), ('2020-01-01', '2026-01-01'), ('bukan', 'tanggal')):
            with self.assertRaises(UserError):
                Period(self.env, 'custom', a, b)
        with self.assertRaises(UserError):
            Period(self.env, 'selamanya')

    def test_05_change_has_no_fake_number_without_a_base(self):
        self.assertEqual(change(150, 100), 50.0)
        self.assertEqual(change(50, -100), 150.0)
        self.assertIsNone(change(10, 0))

    def test_06_series_puts_each_record_on_its_local_day(self):
        partners = self.env['res.partner'].create([{'name': 'Titik A'}, {'name': 'Titik B'}, {'name': 'Titik C'}])
        self.env.flush_all()
        for rec, at in zip(partners, ('2026-12-21 18:00:00', '2026-12-20 03:00:00', '2026-12-15 10:00:00')):
            self.env.cr.execute('UPDATE res_partner SET create_date = %s WHERE id = %s', (at, rec.id))
        self.env.invalidate_all()
        with freeze_time('2026-12-22 05:00:00'):
            p = Period(self.env, '7d')
        cur, prev, total, prev_total = p.series('res.partner', [('id', 'in', partners.ids)], 'create_date')
        self.assertEqual(cur, [0, 0, 0, 0, 1, 0, 1])
        self.assertEqual(prev, [0, 0, 0, 0, 0, 0, 1])
        self.assertEqual((total, prev_total), (2, 1))
