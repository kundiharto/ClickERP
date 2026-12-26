from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import COST, SalesReportCommon
from .test_access import PERIOD


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestCache(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mine = cls.full()

    def view(self, user, page='team', fresh=False, **params):
        return self.env['clickerp.sales.report.page'].with_user(user).with_context(allowed_company_ids=self.company.ids).view_page(page, {**PERIOD, **params}, fresh)

    def quiet(self):
        """Hitungan ulang selama blok ini dianggap kesalahan."""
        return patch.object(type(self.env['clickerp.sales.report.page']), 'get_page', side_effect=AssertionError('tidak boleh menghitung ulang'))

    def test_01_second_visit_does_not_compute(self):
        first = self.view(self.boss)
        self.assertFalse(first['stale'])
        with self.quiet():
            self.assertEqual(self.view(self.boss), first)
            self.view(self.boss, kind='month', scope='org:0')

    def test_02_old_result_is_shown_then_replaced(self):
        before = self.view(self.boss)
        self.full(lines=[(self.tool, 7, 1000)])
        self.env['clickerp.sales.report.cache'].sudo().search([]).at = fields.Datetime.now() - timedelta(minutes=30)
        with self.quiet():
            old = self.view(self.boss)
        self.assertTrue(old['stale'])
        self.assertEqual(old['sections'], before['sections'])
        new = self.view(self.boss, fresh=True)
        self.assertFalse(new['stale'])
        self.assertNotEqual(new['sections'], before['sections'])
        self.assertGreater(new['updated_at'], old['updated_at'])
        with self.quiet():
            self.assertEqual(self.view(self.boss), new)

    def test_03_never_crosses_users_or_rights(self):
        self.view(self.boss)
        with self.assertRaises(AccessError):
            self.view(self.ani)
        plain = str(self.view(self.boss))
        self.assertIn('Perlu hak lihat biaya', plain)
        self.boss.sudo().group_ids += self.env.ref(COST)
        self.assertNotIn('Perlu hak lihat biaya', str(self.view(self.boss)), 'hak baru langsung berlaku')
        self.view(self.leader)
        self.north.user_id = self.ani
        with self.assertRaises(AccessError):
            self.view(self.leader)

    def test_04_settings_apply_at_once(self):
        policy = self.env['clickerp.sales.report.policy']._for(self.company)
        self.env.flush_all()
        # jam ubah dalam satu transaksi selalu sama, jadi pengaturan awalnya dimundurkan dulu
        self.env.cr.execute("UPDATE clickerp_sales_report_policy SET write_date = write_date - interval '1 day' WHERE id = %s", [policy.id])
        self.env.invalidate_all()
        self.view(self.boss)
        with self.quiet():
            self.view(self.boss)
        policy.retention_months = 6
        self.env.flush_all()
        with self.assertRaises(AssertionError), self.quiet():
            self.view(self.boss)

    def test_05_old_results_are_removed(self):
        self.view(self.boss)
        cache = self.env['clickerp.sales.report.cache'].sudo()
        cache.search([]).at = fields.Datetime.now() - timedelta(days=30)
        cache._gc()
        self.assertFalse(cache.search([]))
