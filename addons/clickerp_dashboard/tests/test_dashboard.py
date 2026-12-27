from unittest.mock import patch

from psycopg2.errors import SerializationFailure

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.clickerp_dashboard.models import dashboard as service
from odoo.addons.clickerp_dashboard.models.registry import WIDGETS


@tagged('post_install', '-at_install')
class TestDashboard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.staff = new_test_user(cls.env, 'dash_staf', groups='base.group_user', tz='Asia/Jakarta')
        cls.Dash = cls.env['clickerp.dashboard']

    def _data(self, user, codes, **kw):
        return self.Dash.with_user(user).get_data([c if isinstance(c, dict) else {'code': c} for c in codes], **kw)['widgets']

    def test_01_every_configured_widget_exists(self):
        used = {c for v in service.VIEWS for k in ('kpis', 'charts', 'lists', 'focus') for c in v[k]} | {'trend', 'split', 'activity'}
        self.assertEqual(used - set(WIDGETS), set(), 'sudut pandang menyebut widget yang tidak terdaftar')
        for code, meta in WIDGETS.items():
            self.assertTrue(meta['label'] and meta['source'], f'{code} wajib punya judul dan keterangan sumber')

    def test_02_staff_only_gets_the_personal_workspace(self):
        layout = self.Dash.with_user(self.staff).get_layout('company')
        self.assertEqual([v['id'] for v in layout['views']], ['me'])
        self.assertEqual(layout['view'], 'me')

    def test_03_unreadable_widgets_are_unavailable_not_empty(self):
        codes = [c for c in ('kpi_revenue', 'kpi_receivable', 'kpi_payable', 'kpi_net_payment', 'kpi_sales_value', 'kpi_purchase_value', 'kpi_operations', 'debtors')
                 if WIDGETS[c]['requires'][0] in self.env]
        for code, res in self._data(self.staff, codes).items():
            self.assertEqual(res, {'status': 'unavailable'}, code)
        for series in ('revenue', 'sales', 'purchase', 'payment', 'transfer'):
            res = self._data(self.staff, [{'code': 'trend', 'options': {'series': series}}])['trend']
            self.assertNotEqual(res['status'], 'ok', f'seri {series} bocor ke staf')

    def test_04_portal_and_public_are_rejected(self):
        portal = new_test_user(self.env, 'dash_portal', groups='base.group_portal')
        for call in (lambda d: d.get_layout(), lambda d: d.get_data([{'code': 'kpi_tasks'}]), lambda d: d.get_badges(), lambda d: d.search_records('abc')):
            with self.assertRaises(AccessError):
                call(self.Dash.with_user(portal))

    def test_05_one_broken_widget_does_not_break_the_others(self):
        def broken(env, ctx):
            env.cr.execute('SELECT kolom_yang_tidak_ada FROM res_users')
        with patch.dict(WIDGETS, {'kpi_tasks': {**WIDGETS['kpi_tasks'], 'fn': broken}}), mute_logger('odoo.sql_db', 'odoo.addons.clickerp_dashboard.models.dashboard'):
            out = self._data(self.staff, ['kpi_tasks', 'deadlines', 'tidak_ada'])
        self.assertEqual(out['kpi_tasks']['status'], 'error')
        self.assertNotIn('kolom', str(out['kpi_tasks']), 'rincian teknis tidak boleh dikirim ke peramban')
        self.assertEqual(out['deadlines']['status'], 'ok')
        self.assertEqual(out['tidak_ada']['status'], 'unavailable')

    def test_06_concurrency_errors_are_left_to_odoo_to_retry(self):
        def busy(env, ctx):
            raise SerializationFailure()
        with patch.dict(WIDGETS, {'kpi_tasks': {**WIDGETS['kpi_tasks'], 'fn': busy}}), self.assertRaises(SerializationFailure):
            self._data(self.staff, ['kpi_tasks'])

    def test_07_tasks_and_deadlines_belong_to_the_user(self):
        partner = self.env['res.partner'].create({'name': 'Klien Uji Dashboard'})
        for user, name in ((self.staff, 'Tugas saya'), (self.env.user, 'Tugas orang lain')):
            partner.activity_schedule('mail.mail_activity_data_todo', summary=name, user_id=user.id)
        out = self._data(self.staff, ['kpi_tasks', 'deadlines'])
        self.assertEqual(out['kpi_tasks']['value'], 1)
        self.assertEqual(len(out['deadlines']['items']), 1)
        self.assertIn('Tugas saya', str(out['deadlines']['items'][0]))
        self.assertEqual(self.Dash.with_user(self.staff).get_badges().get('clickerp_dashboard.menu_root'), 1)

    def test_08_search(self):
        partner = self.env['res.partner'].create({'name': 'Zirkonia Makmur Uji'})
        found = self.Dash.with_user(self.staff).search_records('zirkonia')
        self.assertIn(('res.partner', partner.id), [(r['model'], r['id']) for r in found])
        self.assertEqual(self.Dash.with_user(self.staff).search_records(' z '), [])
        self.assertFalse([r for r in self.Dash.with_user(self.staff).search_records('a' * 3) if r['model'] == 'account.move'])

    def test_09_invalid_input(self):
        with self.assertRaises(UserError):
            self._data(self.staff, ['kpi_tasks'], period='custom', date_from='2026-02-01', date_to='2026-01-01')

    def test_10_compact_activity_is_not_flooded_by_one_kind(self):
        partner = self.env['res.partner'].create({'name': 'Klien Aktivitas'})
        out = self._data(self.staff, [{'code': 'activity', 'options': {'limit': 6}}])['activity']
        titles = [i['title'] for i in out.get('items', [])]
        self.assertFalse([1 for a, b, c in zip(titles, titles[1:], titles[2:]) if a == b == c])
        self.assertTrue(partner)


@tagged('post_install', '-at_install')
class TestDashboardWeb(HttpCase):

    def test_01_first_page_after_login_is_the_dashboard(self):
        user = new_test_user(self.env, 'dash_web', groups='base.group_user', password='dash_web_pw')
        menus = self.env['ir.ui.menu'].with_user(user).load_web_menus(False)
        self.assertEqual(menus['root']['children'][0], self.env.ref('clickerp_dashboard.menu_root').id)

    def test_02_page_renders_without_javascript_errors(self):
        self.browser_js('/odoo/ringkasan', """
            const wait = setInterval(() => {
                const ready = document.querySelectorAll('.ck-kpi .ck-kpi-value, .ck-kpi .ck-kpi-state').length;
                if (ready && document.querySelector('.ck-sidebar .ck-nav-item.ck-active') && document.querySelector('.ck-activity .ck-list, .ck-activity .ck-state')) {
                    clearInterval(wait);
                    const bad = document.querySelectorAll('.ck-tile.ck-rose + p').length;
                    console[bad ? 'error' : 'log'](bad ? 'ada kartu gagal dimuat' : 'test successful');
                }
            }, 200);
        """, login='admin', timeout=90)
