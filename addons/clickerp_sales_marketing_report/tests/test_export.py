import io
import re
import zipfile
from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged

from ..lib.numbers import D
from .common import COST, GROUP, SalesReportCommon

PARAMS = {'kind': 'month', 'year': 2026, 'number': 6}


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestExport(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.toko.name = '=HYPERLINK("http://contoh.invalid";"klik")'
        cls.full(lines=[(cls.tool, 2, 1234.5)])
        cls.bill(cls.sell(), due=date(2026, 6, 16))

    def export(self, kind, user=None, page='team', **params):
        return self.env['clickerp.sales.report.export'].with_user(user or self.env.user).with_context(allowed_company_ids=self.company.ids)._export(kind, page, {**PARAMS, **params})

    def cells(self, content):
        """Isi XLSX tanpa pustaka tambahan: teks bersama dan angka tiap lembar."""
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            shared = [re.sub('<[^>]+>', '', s) for s in re.findall(r'<si>(.*?)</si>', book.read('xl/sharedStrings.xml').decode(), re.S)]
            sheets = [book.read(n).decode() for n in sorted(book.namelist()) if n.startswith('xl/worksheets/sheet')]
        return shared, sheets

    def test_01_files_match_the_screen(self):
        page = self.env['clickerp.sales.report.page'].get_page('team', PARAMS)
        table = next(s for s in page['sections'] if s.get('title') == 'Semua Metrik')
        shown = {row[1]: row[2]['text'] if isinstance(row[2], dict) else row[2] for row in table['rows']}
        report = self.env['clickerp.sales.report.builder']._report(self.env['clickerp.sales.report.page']._period(PARAMS), 'org')[0]
        rows = dict((r[1], r[2]) for r in self.env['clickerp.sales.report.export']._tables(report)[0][2])
        self.assertEqual(set(shown), set(rows))
        self.assertEqual((rows['Penjualan Bersih'], shown['Penjualan Bersih']), (('money', D('3469')), 'Rp 3.469'))
        text = self.export('csv')[0].decode('utf-8-sig')
        self.assertIn('Penjualan Bersih;3469,00;', text)
        shared, sheets = self.cells(self.export('xlsx')[0])
        self.assertIn('Penjualan Bersih', shared)
        self.assertIn('<v>3469</v>', sheets[0])
        pdf = [t for t in self.env['clickerp.sales.report.export']._pdf_values(report)['tables'][0]['rows'] if t[0] == 'Penjualan Bersih'][0]
        self.assertEqual(pdf[1], shown['Penjualan Bersih'])

    def test_02_no_formulas(self):
        text = self.export('csv')[0].decode('utf-8-sig')
        self.assertIn("'=HYPERLINK", text)
        self.assertFalse(re.search(r'(^|;|")=HYPERLINK', text))
        shared, sheets = self.cells(self.export('xlsx')[0])
        self.assertFalse([s for s in sheets if '<f>' in s])
        self.assertTrue([s for s in shared if s.startswith(("'=HYPERLINK", '&#39;=HYPERLINK'))])

    def test_03_rights(self):
        for user in (self.ani, self.boss):
            with self.assertRaises(AccessError):
                self.export('csv', user, page='user')
        self.ani.group_ids += self.env.ref(GROUP + 'export')
        self.assertIn(self.ani.name, self.export('csv', self.ani, page='user')[0].decode('utf-8-sig'))
        for page, scope in (('user', f'user:{self.budi.id}'), ('team', 'org'), ('team', f'team:{self.north.id}')):
            with self.assertRaises(AccessError):
                self.export('xlsx', self.ani, page=page, scope=scope)
        self.assertNotIn('Asal HPP', self.export('csv', self.ani, page='user')[0].decode('utf-8-sig'))
        self.ani.group_ids += self.env.ref(COST)
        self.assertIn('Asal HPP', self.export('csv', self.ani, page='user')[0].decode('utf-8-sig'))
        self.assertTrue(self.env['clickerp.sales.report.log'].search([('action', '=', 'export'), ('user_id', '=', self.ani.id)]))

    def test_04_pdf_text(self):
        def html():
            report = self.env['clickerp.sales.report.builder']._report(self.env['clickerp.sales.report.page']._period(PARAMS), 'org')[0]
            values = self.env['clickerp.sales.report.export']._pdf_values(report)
            return self.env['ir.actions.report'].sudo()._render_qweb_html('clickerp_sales_marketing_report.action_report_sales', self.company.ids, data={'report_values': values})[0].decode()
        draft = html()
        self.assertIn('SEMENTARA', draft)
        self.assertIn('Rp 3.469', draft)
        self.policy.director_id = self.boss
        locked = self.env['clickerp.sales.report']._prepare(self.env['clickerp.sales.report.page']._period(PARAMS))
        locked.company_code = 'ABC'
        locked.action_lock()
        final = html()
        self.assertNotIn('SEMENTARA', final)
        for text in ('SM.001/A1/ABC/VI/2026', self.company.name, 'Manajer Penjualan', self.boss.name, 'Juni 2026'):
            self.assertIn(text, final)


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestDownload(HttpCase):

    def test_01_route(self):
        self.authenticate('admin', 'admin')
        response = self.url_open('/clickerp/laporan-penjualan/team.csv?kind=month&year=2026&number=6')
        self.assertEqual((response.status_code, response.headers['Content-Type']), (200, 'text/csv;charset=utf-8'), response.text[:300])
        self.assertIn('attachment', response.headers['Content-Disposition'])
        self.assertEqual(self.url_open('/clickerp/laporan-penjualan/rahasia.csv').status_code, 404)
        self.assertEqual(self.url_open('/clickerp/laporan-penjualan/team.exe').status_code, 400)

    def test_02_route_checks_rights(self):
        self.env['res.users'].create({'name': 'Tamu Uji', 'login': 'tamu_uji', 'password': 'tamu-uji-0001', 'group_ids': [(6, 0, self.env.ref('base.group_user').ids)]})
        self.authenticate('tamu_uji', 'tamu-uji-0001')
        self.assertEqual(self.url_open('/clickerp/laporan-penjualan/team.csv?scope=org').status_code, 403)
        self.logout()
        self.assertNotEqual(self.url_open('/clickerp/laporan-penjualan/team.csv', allow_redirects=False).status_code, 200)
