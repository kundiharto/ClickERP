"""Scorecard: sisa target dan penawaran yang bisa menutupnya."""
from datetime import date, timedelta

from odoo import Command
from odoo.tests import Form, tagged

from .common import GROUP, SalesReportCommon

JULY = {'kind': 'month', 'year': 2026, 'number': 7}
JUNE_PARAMS = {'kind': 'month', 'year': 2026, 'number': 6}
CHASE = 'Penawaran untuk Dikejar'


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestChase(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ready = cls.make_item('Barang Gudang Uji', 1000, is_storable=True)
        cls.empty = cls.make_item('Barang Kosong Uji', 1000, is_storable=True)
        warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.env['stock.quant'].with_context(inventory_mode=True).create({'product_id': cls.ready.id, 'location_id': warehouse.lot_stock_id.id, 'inventory_quantity': 500}).action_apply_inventory()

    def target(self, month='7', lines=(('so_value', 5000, 100),), user=None):
        return self.env['clickerp.sales.target'].create({'year': 2026, 'month': month, 'scope_type': 'user', 'user_id': (user or self.ani).id, 'line_ids': [
            Command.create({'metric_key': k, 'target_value': v, 'weight_pct': w}) for k, v, w in lines]})

    def page(self, user=None, period=JULY, person=None, **params):
        scope = {'scope': f'user:{(person or self.ani).id}'}
        return self.env['clickerp.sales.report.page'].with_user(user or self.ani).with_context(allowed_company_ids=self.company.ids).get_page('user', {**period, **scope, **params})

    def section(self, page, title):
        return next((s for s in page['sections'] if s.get('title') == title), None)

    def offer(self, value, left=20, item=None, day=date(2026, 7, 10), user=None, **vals):
        order = self.quote(day, user=user, lines=[(item or self.tool, 1, value)], **vals)
        self.stamp(order, validity_date=self.today + timedelta(days=left) if left is not None else None)
        return order

    def names(self, page):
        return [row[0]['text'] for row in self.section(page, CHASE)['rows']]

    # ------------------------------------------------------------------ sisa target
    def test_01_what_is_left(self):
        self.target(lines=[('so_value', 5000, 50), ('so_count', 1, 20), ('win_rate', 100, 20), ('discount_rate', 5, 10)])
        self.sell(date(2026, 7, 10), lines=[(self.tool, 1, 2000)])
        table = self.section(self.page(), 'Target dan Pencapaian')
        place = table['columns'].index('Sisa')
        self.assertEqual([row[place] for row in table['rows']], ['Rp 3.000', '0', '0 poin', '0 poin'])
        self.assertTrue(all(len(row) == len(table['columns']) for row in table['rows']))

    def test_02_left_without_data_is_not_zero(self):
        self.target(lines=[('so_value', 5000, 50), ('win_rate', 50, 50)])
        table = self.section(self.page(), 'Target dan Pencapaian')
        place = table['columns'].index('Sisa')
        self.assertEqual([row[place] for row in table['rows']], ['Rp 5.000', '–'])

    # ------------------------------------------------------------------ kapan daftarnya tampil
    def test_10_only_while_it_can_still_help(self):
        self.offer(1000)
        self.assertIsNone(self.section(self.page(), CHASE), 'belum ada target')
        self.target('6')
        self.assertIsNone(self.section(self.page(period=JUNE_PARAMS), CHASE), 'bulan yang sudah lewat')
        self.target('8')
        self.assertIsNone(self.section(self.page(period={**JULY, 'number': 8}), CHASE), 'bulan depan')
        self.target()
        self.assertIsNone(self.section(self.page(period={'kind': 'year', 'year': 2026, 'number': 1}), CHASE))
        self.assertEqual(len(self.section(self.page(), CHASE)['rows']), 1)
        self.sell(date(2026, 7, 12), lines=[(self.tool, 1, 5000)])
        self.assertIsNone(self.section(self.page(), CHASE), 'targetnya sudah tercapai')

    def test_11_count_targets_do_not_ask_for_quotes(self):
        self.offer(1000)
        self.target(lines=[('so_count', 9, 100)])
        self.assertIsNone(self.section(self.page(), CHASE))

    def test_12_nothing_to_chase(self):
        self.target()
        self.quote(date(2026, 7, 10), sent=False)
        section = self.section(self.page(), CHASE)
        self.assertEqual(section['rows'], [])
        self.assertTrue(section['empty'])

    # ------------------------------------------------------------------ urutan dan alasannya
    def test_20_order_and_reasons(self):
        self.target()
        small = self.offer(300, item=self.ready)
        big = self.offer(900, item=self.ready)
        indent = self.offer(4000, item=self.empty)
        ending = self.offer(100, left=2, item=self.empty)
        expired = self.offer(9000, left=-5, item=self.ready)
        endless = self.offer(50, left=None, item=self.ready)
        page = self.page()
        self.assertEqual(self.names(page), [o.name for o in (ending, big, small, endless, indent, expired)])
        rows = {row[0]['text']: ' '.join(str(x['text'] if isinstance(x, dict) else x) for x in row) for row in self.section(page, CHASE)['rows']}
        self.assertIn('2 hari lagi', rows[ending.name])
        self.assertIn('Barang siap', rows[big.name])
        self.assertIn('indent', rows[indent.name].lower())
        self.assertIn('lewat 5 hari', rows[expired.name])
        self.assertIn('Terkirim 10 hari lalu', rows[big.name])
        self.assertIn('Rp\N{NO-BREAK SPACE}900', rows[big.name])
        self.assertIn('menutup sisa target', rows[expired.name])
        self.assertNotIn('skor', str(self.section(page, CHASE)).lower())

    def test_21_at_most_ten(self):
        self.target()
        for value in range(1, 13):
            self.offer(value * 10)
        section = self.section(self.page(), CHASE)
        self.assertEqual(len(section['rows']), 10)
        self.assertIn('12', section['hint'])

    # ------------------------------------------------------------------ hak
    def test_30_rights_do_not_widen(self):
        mine, theirs = self.offer(100), self.offer(700, user=self.budi)
        self.target()
        self.target(user=self.budi)
        self.assertEqual(self.names(self.page()), [mine.name])
        self.assertEqual(self.names(self.page(self.budi, person=self.budi)), [theirs.name])
        # Direktur melihat scorecard, tetapi tidak punya hak membuka penawaran.
        page = self.page(self.boss)
        self.assertNotIn(mine.name, str(page))
        self.assertIsNone(self.section(page, CHASE))
        # Ketua tim tanpa hak atas dokumen anggotanya: angkanya tampil, penawarannya tidak.
        self.assertNotIn(mine.name, str(self.page(self.leader)))
        self.boss.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')
        self.assertEqual(self.names(self.page(self.boss)), [mine.name])

    # ------------------------------------------------------------------ menjadwalkan
    def test_40_schedule_from_the_row(self):
        self.target()
        order = self.offer(100)
        cell = self.section(self.page(), CHASE)['rows'][0][-1]
        self.assertEqual(cell['text'], 'Jadwalkan Tindak Lanjut')
        window = cell['action']['window']
        self.assertEqual((window['res_model'], window['target']), ('mail.activity.schedule', 'new'))
        with Form(self.env[window['res_model']].with_user(self.ani).with_context(**window['context'])) as form:
            form.summary = 'Telepon pelanggan'
            form.date_deadline = date(2026, 7, 23)
        form.record.action_schedule_activities()
        activity = order.activity_ids
        self.assertEqual((activity.summary, activity.user_id), ('Telepon pelanggan', self.ani))
        cell = self.section(self.page(), CHASE)['rows'][0][-1]
        self.assertIn('23 Jul 2026', cell['text'])

    def test_41_list_is_never_stored(self):
        """Daftarnya dibaca saat layar dibuka, jadi tetap segar dan tidak bocor lewat rekapan bersama."""
        self.enterContext(self.registry_test_mode())
        self.target()
        order = self.offer(100)
        Page = self.env['clickerp.sales.report.page'].with_user(self.ani).with_context(allowed_company_ids=self.company.ids)
        params = {**JULY, 'scope': f'user:{self.ani.id}'}
        self.assertEqual(self.names(Page.view_page('user', params)), [order.name])
        self.assertNotIn('chase', str(self.env['clickerp.sales.report.ready']._of(Page._period(params), 'user', self.ani.id)['payload']))
        later = self.offer(500)
        self.assertEqual(self.names(Page.view_page('user', params)), [later.name, order.name])

    # ------------------------------------------------------------------ yang tidak berubah
    def test_50_locked_report_and_export_stay_the_same(self):
        self.target('6')
        self.full()
        admin = self.env.user
        params = {**JUNE_PARAMS, 'scope': f'user:{self.ani.id}'}
        export = self.env['clickerp.sales.report.export'].with_context(allowed_company_ids=self.company.ids)
        self.assertNotIn('Sisa', export._export('csv', 'user', params)[0].decode('utf-8-sig'))
        report = self.env['clickerp.sales.report']._prepare(self.env['clickerp.sales.report.page']._period(JUNE_PARAMS))
        report.company_code = 'ABC'
        report.action_lock()
        page = self.page(admin, period=JUNE_PARAMS)
        self.assertTrue(page['locked'])
        self.assertNotIn('Sisa', self.section(page, 'Target dan Pencapaian')['columns'])
        self.assertIsNone(self.section(page, CHASE))

    def test_51_team_page_keeps_its_table(self):
        self.target()
        page = self.env['clickerp.sales.report.page'].with_user(self.boss).with_context(allowed_company_ids=self.company.ids).get_page('team', {**JULY, 'scope': 'org:0'})
        self.assertNotIn('Sisa', self.section(page, 'Target dan Pencapaian')['columns'])
        self.assertTrue(self.boss.has_group(GROUP + 'org'))
