"""Dashboard utama dengan semua modul terpasang: angka sama dengan laporan sumbernya, dan tiap peran hanya melihat haknya."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.clickerp_dashboard.models.dashboard import VIEWS
from odoo.addons.clickerp_dashboard.models.registry import WIDGETS

ROLES = {
    'role_sales': {'sales', 'me'},
    'role_supply': {'purchase', 'me'},
    'role_warehouse': {'warehouse', 'me'},
    'role_director': {'company', 'sales', 'finance', 'purchase', 'warehouse', 'me'},
    'role_accountant': {'finance', 'me'},
    'role_hr': {'hr', 'me'},
    'role_admin': {v['id'] for v in VIEWS},
}


@tagged('post_install', '-at_install')
class TestDashboardRoles(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {role: new_test_user(cls.env, f'dash_{role}', groups=f'clickerp_roles.{role}', tz='Asia/Jakarta') for role in ROLES}
        cls.today = fields.Date.context_today(cls.users['role_admin'])
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Dashboard', 'customer_rank': 1})
        cls.product = cls.env['product.product'].create({'name': 'Produk Dashboard', 'list_price': 1000.0, 'type': 'service', 'taxes_id': [Command.clear()]})
        cls.other = cls.env['res.company'].create({'name': 'Perusahaan Lain Dashboard'})

    def _data(self, role, code, period='7d', **options):
        return self.env['clickerp.dashboard'].with_user(self.users[role]).get_data([{'code': code, 'options': options}], period)['widgets'][code]

    def _order(self, qty, user, days_ago=0):
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'user_id': user.id,
                                               'order_line': [Command.create({'product_id': self.product.id, 'product_uom_qty': qty, 'tax_ids': [Command.clear()]})]})
        order.action_confirm()
        order.date_order = fields.Datetime.now() - timedelta(days=days_ago)
        self.env.flush_all()
        return order

    def _invoice(self, move_type, amount, days_ago=0):
        day = self.today - timedelta(days=days_ago)
        move = self.env['account.move'].create({'move_type': move_type, 'partner_id': self.partner.id, 'invoice_date': day, 'invoice_date_due': day,
                                                'invoice_line_ids': [Command.create({'name': 'Jasa', 'quantity': 1, 'price_unit': amount, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        self.env.flush_all()
        return move

    def test_01_each_role_sees_only_its_views(self):
        for role, expected in ROLES.items():
            layout = self.env['clickerp.dashboard'].with_user(self.users[role]).get_layout()
            self.assertEqual({v['id'] for v in layout['views']}, expected, role)

    def test_02_every_widget_of_every_view_loads_for_every_role(self):
        for role, views in ROLES.items():
            Dash = self.env['clickerp.dashboard'].with_user(self.users[role])
            for view in views:
                layout = Dash.get_layout(view)
                specs = [{'code': c} for c in [*layout['kpis'], *layout['lists'], *layout['focus'], 'activity']]
                for code, res in Dash.get_data(specs)['widgets'].items():
                    self.assertIn(res['status'], ('ok', 'empty'), f'{role}/{view}/{code}')
                for option, key, code in (('series', 'series', 'trend'), ('splits', 'by', 'split')):
                    for choice in layout[option]:
                        res = Dash.get_data([{'code': code, 'options': {key: choice['id']}}])['widgets'][code]
                        self.assertIn(res['status'], ('ok', 'empty'), f'{role}/{view}/{code}/{choice["id"]}')

    def test_03_confidential_numbers_stay_closed(self):
        closed = {'role_sales': ['kpi_payable', 'kpi_net_payment', 'kpi_purchase_value', 'creditors'],
                  'role_hr': ['kpi_revenue', 'kpi_receivable', 'kpi_sales_value', 'kpi_net_payment', 'top_customers'],
                  'role_supply': ['kpi_net_payment', 'kpi_sales_value', 'top_customers'],
                  'role_warehouse': ['kpi_net_payment', 'kpi_payable', 'kpi_purchase_value', 'top_vendors', 'creditors'],
                  'role_accountant': ['kpi_leave_requests', 'leave_requests']}
        for role, codes in closed.items():
            for code in codes:
                self.assertIn(code, WIDGETS)
                self.assertEqual(self._data(role, code)['status'], 'unavailable', f'{code} terbuka untuk {role}')

    def test_03b_activity_without_prices_for_the_warehouse(self):
        """Order pembelian di umpan aktivitas tidak boleh menjatuhkan kartunya bagi yang tidak melihat harga."""
        product = self.env['product.product'].create({'name': 'Barang Aktivitas', 'type': 'consu'})
        order = self.env['purchase.order'].create({'partner_id': self.partner.id, 'order_line': [Command.create({'product_id': product.id, 'product_qty': 1, 'price_unit': 987654, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        order.message_post(body='', subtype_xmlid='purchase.mt_rfq_approved')
        self.env.flush_all()
        for role, sees_price in (('role_warehouse', False), ('role_supply', True)):
            data = self._data(role, 'activity')
            self.assertEqual(data['status'], 'ok', role)
            line = next(i for i in data['items'] if (i['model'], i['id']) == ('purchase.order', order.id))
            self.assertEqual('987' in line['detail'], sees_price, line)

    def test_04_revenue_equals_the_invoice_report_and_nets_credit_notes(self):
        before = self._data('role_admin', 'kpi_revenue')['value']
        self._invoice('out_invoice', 5000)
        self._invoice('out_refund', 1200)
        self._invoice('out_invoice', 9000, days_ago=30)  # di luar rentang
        self._invoice('in_invoice', 7000)                # tagihan pemasok bukan pendapatan
        now = self._data('role_admin', 'kpi_revenue')
        self.assertAlmostEqual(now['value'] - before, 3800, places=2)
        chart = self._data('role_admin', 'trend', series='revenue')
        self.assertAlmostEqual(chart['total'], now['value'], places=2)
        self.assertAlmostEqual(sum(chart['points']), chart['total'], places=2)
        action = now['action']
        report = self.env[action['res_model']].with_user(self.users['role_admin'])._read_group(action['domain'], [], ['price_subtotal:sum_currency'])[0][0]
        self.assertAlmostEqual(report, now['value'], places=2, msg='laporan yang dibuka dari kartu harus memuat angka yang sama')

    def test_05_sales_numbers_agree_with_each_other(self):
        self._order(3_000_000, self.users['role_admin'])
        self._order(2_000_000, self.users['role_admin'], days_ago=1)
        value = self._data('role_admin', 'kpi_sales_value')['value']
        self.assertAlmostEqual(self._data('role_admin', 'trend', series='sales')['total'], value, places=2)
        split = self._data('role_admin', 'split', by='team')
        self.assertAlmostEqual(sum(i['value'] for i in split['items']), split['total'], places=2)
        self.assertAlmostEqual(split['total'], value, places=2)
        self.assertEqual({i['action']['context']['graph_measure'] for i in split['items']}, {'price_subtotal'}, 'laporan dibuka dengan ukuran yang sama seperti di kartu')
        mine = next(i for i in self._data('role_admin', 'top_customers')['items'] if i['id'] == self.partner.id)
        self.assertAlmostEqual(mine['value'], 5_000_000_000, places=2)
        self.assertEqual(mine['sub'], '2 pesanan')

    def test_06_sales_staff_only_counts_their_own_orders(self):
        # Staf Penjualan ClickERP melihat semua dokumen; grup standar Odoo "Dokumen Sendiri" tidak
        seller = self.users['seller'] = new_test_user(self.env, 'dash_seller', groups='sales_team.group_sale_salesman', tz='Asia/Jakarta')
        self._order(4, self.users['role_admin'])
        self._order(1, seller)
        self.assertAlmostEqual(self._data('seller', 'kpi_sales_value')['value'], 1000, places=2)
        layout = self.env['clickerp.dashboard'].with_user(seller).get_layout('sales')
        self.assertEqual(layout['scope'], 'Hanya dokumen yang Anda tangani')

    def test_07_receivable_ignores_drafts_and_flags_overdue(self):
        before = self._data('role_accountant', 'kpi_receivable')['value']
        self._invoice('out_invoice', 2500, days_ago=5)
        self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id,
                                         'invoice_line_ids': [Command.create({'name': 'Draf', 'quantity': 1, 'price_unit': 999, 'tax_ids': [Command.clear()]})]})
        res = self._data('role_accountant', 'kpi_receivable')
        self.assertAlmostEqual(res['value'] - before, 2500, places=2)
        self.assertTrue(res['alert_bad'])

    def test_08_other_companies_never_leak(self):
        admin = self.users['role_admin']
        self.env['crm.lead'].create({'name': 'Peluang lain', 'type': 'opportunity', 'expected_revenue': 777777, 'company_id': self.other.id, 'user_id': False, 'team_id': False})
        before = self._data('role_admin', 'kpi_pipeline')['value']
        admin.company_ids += self.other
        env = self.env(user=admin, context={'allowed_company_ids': [self.other.id]})
        only_other = env['clickerp.dashboard'].get_data([{'code': 'kpi_pipeline'}])['widgets']['kpi_pipeline']['value']
        own = self.env(user=admin, context={'allowed_company_ids': [self.env.company.id]})
        only_own = own['clickerp.dashboard'].get_data([{'code': 'kpi_pipeline'}])['widgets']['kpi_pipeline']['value']
        self.assertAlmostEqual(only_own, before, places=2)
        self.assertAlmostEqual(only_other, 777777 + sum(self.env['crm.lead'].search([('company_id', '=', False), ('type', '=', 'opportunity'), ('probability', '<', 100)]).mapped('expected_revenue')), places=2)
        both = self.env(user=admin, context={'allowed_company_ids': [self.env.company.id, self.other.id]})['clickerp.dashboard'].get_layout()
        self.assertIn(self.other.name, both['scope'])

    def test_09_search_respects_rights_and_skips_journal_entries(self):
        invoice = self._invoice('out_invoice', 100)
        entry = self.env['account.move'].create({'move_type': 'entry', 'ref': invoice.name})
        find = lambda role: {(r['model'], r['id']) for r in self.env['clickerp.dashboard'].with_user(self.users[role]).search_records(invoice.name)}  # noqa: E731
        self.assertIn(('account.move', invoice.id), find('role_accountant'))
        self.assertNotIn(('account.move', entry.id), find('role_accountant'))
        self.assertNotIn(('account.move', invoice.id), find('role_hr'))

    def test_10_sidebar_map_points_to_real_menus(self):
        """Peta ikon sidebar tidak boleh menyebut menu modul ClickERP yang sudah berganti nama."""
        import re
        from odoo.tools import file_open
        with file_open('clickerp_dashboard/static/src/sidebar/menu_map.js') as f:
            xmlids = re.findall(r'"([a-z_0-9]+\.[a-z_0-9]+)":', f.read())
        installed = set(self.env['ir.module.module'].search([('state', '=', 'installed')]).mapped('name'))
        missing = [x for x in xmlids if x.split('.')[0] in installed and not self.env.ref(x, raise_if_not_found=False)]
        self.assertEqual(missing, [])
        icons = set(re.findall(r'\["([a-z0-9-]+)"', file_open('clickerp_dashboard/static/src/sidebar/menu_map.js').read()))
        with file_open('clickerp_theme/static/src/icons/lucide.js') as f:
            known = f.read()
        self.assertEqual([i for i in icons if f'"{i}"' not in known], [])
