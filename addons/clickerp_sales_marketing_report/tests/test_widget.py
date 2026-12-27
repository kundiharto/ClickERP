from types import SimpleNamespace

from odoo import Command
from odoo.tests import tagged

from odoo.addons.clickerp_dashboard.models.registry import WIDGETS, usable

from .common import SalesReportCommon


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestWidget(SalesReportCommon):

    def setUp(self):
        super().setUp()
        self.enterContext(self.registry_test_mode())     # hasil siap pakai dibaca lewat koneksi terpisah

    def gauge(self, user):
        env = self.env(user=user, su=False, context={**self.env.context, 'allowed_company_ids': self.company.ids})
        self.assertTrue(usable(env, 'sales_target'))
        return WIDGETS['sales_target']['fn'](env, SimpleNamespace(today=self.today))

    def goal(self, value, **scope):
        self.env['clickerp.sales.target'].create({'year': 2026, 'month': False, **scope, 'line_ids': [Command.create({'metric_key': 'net_sales', 'target_value': value, 'weight_pct': 100})]})

    def test_01_scope_follows_the_viewer(self):
        self.goal(12000, scope_type='user', user_id=self.ani.id)
        self.goal(50000, scope_type='org')
        boss, ani, leader = self.gauge(self.boss), self.gauge(self.ani), self.gauge(self.leader)
        self.assertEqual((boss['target'], boss['scope']), (50000, 'Seluruh perusahaan'))
        self.assertEqual((ani['target'], ani['scope']), (12000, 'Penjualan Anda'))
        self.assertEqual((ani['value'], ani['percent'], ani['left'], ani['year']), (0, 0, 12000, 2026))
        self.assertEqual(ani['elapsed'], 55, '20 Juli = hari ke-201 dari 365')
        self.assertEqual(leader['action']['params']['scope'], f'team:{self.north.id}')

    def test_02_missing_target_says_so(self):
        out = self.gauge(self.budi)
        self.assertTrue(out['empty'])
        self.assertIn('2026', out['empty_text'])

    def test_03_outsiders_do_not_get_the_card(self):
        clerk = self.person('gudang_uji', 'base.group_user')
        self.assertFalse(usable(self.env(user=clerk, su=False), 'sales_target'))
