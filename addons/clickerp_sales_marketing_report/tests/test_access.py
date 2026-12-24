from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import COST, GROUP, SalesReportCommon

PERIOD = {'kind': 'month', 'year': 2026, 'number': 6}


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestAccess(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mine = cls.full()
        cls.theirs = cls.full(user=cls.budi, partner=cls.pabrik, lines=[(cls.tool, 5, 1000)])

    def page(self, user, page='user', **params):
        return self.env['clickerp.sales.report.page'].with_user(user).with_context(allowed_company_ids=self.company.ids).get_page(page, {**PERIOD, **params})

    def test_01_salesperson_sees_only_own_data(self):
        page = self.page(self.ani)
        self.assertEqual(page['scope'], f'user:{self.ani.id}')
        self.assertFalse(page['scopes'])
        self.assertNotIn(self.pabrik.name, str(page))
        for name, params in (('user', {'scope': f'user:{self.budi.id}'}), ('user', {'id': self.budi.id, 'scope': 'user'}), ('team', {}), ('team', {'scope': 'org:0'}), ('team', {'scope': f'team:{self.north.id}'}),
                             ('executive', {'scope': 'org'}), ('documents', {'metric': 'so_value', 'scope': 'org:0'}), ('documents', {'metric': 'so_value', 'scope': f'user:{self.budi.id}'})):
            with self.assertRaises(AccessError, msg=(name, params)):
                self.page(self.ani, name, **params)

    def test_02_leader_sees_the_team(self):
        self.assertEqual(self.page(self.leader, 'team')['scope'], f'team:{self.north.id}')
        self.page(self.leader, 'user', scope=f'user:{self.ani.id}')
        for name, scope in (('user', f'user:{self.budi.id}'), ('team', f'team:{self.south.id}'), ('team', 'org')):
            with self.assertRaises(AccessError):
                self.page(self.leader, name, scope=scope)

    def test_03_structure_manager_sees_staff(self):
        manager = self.person('atasan_uji', 'sales_team.group_sale_salesman')
        head = self.env['hr.employee'].sudo().create({'name': 'Atasan Uji', 'user_id': manager.id, 'company_id': self.company.id})
        self.env['hr.employee'].sudo().create({'name': 'Budi Uji', 'user_id': self.budi.id, 'company_id': self.company.id, 'parent_id': head.id, 'barcode': '990011'})
        page = self.page(manager, 'user', scope=f'user:{self.budi.id}')
        self.assertIn('Hanya untuk SDM', str(page))
        self.assertNotIn('990011', str(page))
        self.assertIn('990011', str(self.page(self.budi)))
        with self.assertRaises(AccessError):
            self.page(manager, 'user', scope=f'user:{self.ani.id}')

    def test_04_company_wide_right(self):
        page = self.page(self.boss, 'team')
        self.assertEqual(page['scope'], 'org:0')
        self.assertFalse(page['can_export'] or page['can_lock'])
        self.page(self.boss, 'user', scope=f'user:{self.budi.id}')
        self.assertIn(self.page(self.boss)['scope'], (f'user:{self.ani.id}', f'user:{self.budi.id}'), 'pimpinan yang tidak berjualan langsung melihat salesnya')
        trend = next(s for s in self.page(self.boss, 'executive')['sections'] if s.get('component') == 'trend')
        self.assertIsNone(trend['previous'][-1], 'bulan tanpa riwayat bukan nol')

    def test_05_profit_needs_cost_right(self):
        page = str(self.page(self.boss, 'team'))
        self.assertIn('Perlu hak lihat biaya', page)
        self.assertNotIn('Asal HPP', page)
        with self.assertRaises(AccessError):
            self.page(self.boss, 'documents', metric='gross_profit', scope='org:0')
        self.boss.group_ids += self.env.ref(COST)
        page = str(self.page(self.boss, 'team'))
        self.assertNotIn('Perlu hak lihat biaya', page)
        self.assertIn('Asal HPP', page)

    def test_06_outsiders(self):
        nobody = self.person('orang_luar_uji', 'base.group_user')
        with self.assertRaises(AccessError):
            self.page(nobody)
        other = self.env['res.company'].create({'name': 'PT Seberang Uji'})
        with self.assertRaises(AccessError):
            self.env['clickerp.sales.report.page'].with_user(self.boss).with_context(allowed_company_ids=other.ids).get_page('team', PERIOD)

    def test_07_bad_parameters(self):
        for name, params in (('user', {'kind': 'minggu'}), ('user', {'number': 99}), ('user', {'year': 'x'}), ('user', {'scope': 'user:abc'}), ('rahasia', {}), ('documents', {'metric': 'password'})):
            with self.assertRaises(UserError, msg=params):
                self.page(self.ani, name, **params)

    def test_08_private_services_are_not_callable(self):
        """Semua pintu selain get_page dan lock_period bersifat privat, jadi tidak bisa dipanggil lewat RPC."""
        for model in ('facts', 'engine', 'builder', 'access', 'export'):
            Model = self.env[f'clickerp.sales.report.{model}']
            own = [n for cls in type(Model).__mro__ if cls.__module__.startswith('odoo.addons.clickerp_sales_marketing_report') for n in vars(cls) if not n.startswith('_')]
            self.assertEqual([n for n in own if callable(getattr(Model, n, None))], [], model)

    def test_09_documents_respect_record_rights(self):
        page = self.page(self.boss, 'documents', metric='so_value', scope='org:0')
        table = page['sections'][0]
        self.assertEqual(len(table['rows']), 2)
        self.assertIsInstance(table['rows'][0][0], str, 'tanpa hak atas pesanan tidak ada tombol buka')
        self.assertIn('Rp 6.000', page['title'])
        mine = self.page(self.ani, 'documents', metric='so_value', scope=f'user:{self.ani.id}')['sections'][0]
        self.assertEqual(mine['rows'][0][0]['action']['window']['res_id'], self.mine.id)

    def test_10_every_page_renders_without_history(self):
        for name in ('team', 'user', 'executive'):
            for period in (PERIOD, {'kind': 'year', 'year': 2024}, {'kind': 'quarter', 'year': 2026, 'number': 4}):
                page = self.env['clickerp.sales.report.page'].get_page(name, period)
                self.assertTrue(page['sections'])
        self.assertIn('Belum ada kegiatan penjualan', str(self.env['clickerp.sales.report.page'].get_page('team', {'kind': 'year', 'year': 2024})))
