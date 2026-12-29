import io
import json
import zipfile
from datetime import date, datetime, timedelta

from freezegun import freeze_time
from lxml import etree, html

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import Form, HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools import BinaryBytes

DESIGNER, SALES = 'base.group_user,website.group_website_designer', 'base.group_user,sales_team.group_sale_salesman_all_leads'


class PageCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.website = cls.env.ref('base.default_website')
        cls.env['website.track'].search([]).unlink()
        cls.env['crm.lead'].with_context(active_test=False).search([]).visitor_ids = [Command.clear()]
        cls.markom = new_test_user(cls.env, 'halaman.markom', groups=DESIGNER, tz='Asia/Jakarta')
        cls.sales = new_test_user(cls.env, 'halaman.sales', groups=SALES, tz='Asia/Jakarta')
        cls.token = 0

    def visitor(self, *pages, at=None, website=None):
        """Pengunjung yang membuka `pages` berurutan, satu menit satu halaman, berakhir pada `at`."""
        type(self).token += 1
        at = at or datetime.now()
        visitor = self.env['website.visitor'].create({'access_token': f'{self.token:032d}', 'website_id': (website or self.website).id})
        self.env['website.track'].create([{'visitor_id': visitor.id, 'url': url, 'visit_datetime': at - timedelta(minutes=len(pages) - i)} for i, url in enumerate(pages)])
        return visitor

    def lead(self, visitor, page=None, at=None, **vals):
        lead = self.env['crm.lead'].create({'name': 'Permintaan uji', 'type': 'opportunity', 'company_id': self.env.company.id, 'visitor_ids': [Command.set(visitor.ids)],
                                            'web_form_path': page, 'web_form_website_id': self.website.id if page else False, **vals})
        if at:
            self.env.cr.execute('UPDATE crm_lead SET create_date = %s WHERE id = %s', [at, lead.id])
            lead.invalidate_recordset(['create_date'])
        return lead

    def report(self, who=None, **vals):
        return self.env['clickerp.web.page.report'].with_user(who or self.markom).create(vals)

    def rows(self, report):
        return {line.path: line for line in report.line_ids}


@tagged('post_install', '-at_install')
class TestPageReport(PageCase):
    """Rekap halaman: jumlah per halaman saja, dua kolom permintaan yang berbeda arti, tanpa data pengunjung."""

    def test_paths_are_cleaned(self):
        clean = self.website._page_path
        code = self.env['res.lang']._get_data(code='id_ID').url_code
        for url, path in (('https://contoh.test/produk/?token=abc#atas', '/produk'), (f'/{code}/kontak', '/kontak'), ('https://contoh.test', '/'), ('//jahat.test/x', '/x'),
                          ('/my/orders/12?access_token=rahasia', '/my'), ('', False), (None, False), ('http://[rusak', False)):
            self.assertEqual(clean(url), path, url)

    def test_form_page_and_viewed_pages_are_apart(self):
        self.lead(self.visitor('/', '/alat?utm_source=iklan', '/contactus'), '/contactus')
        self.visitor('/alat')
        rows = self.rows(self.report())
        self.assertEqual({p: (r.visitor_count, r.lead_count, r.viewed_count) for p, r in rows.items() if p},
                         {'/': (1, 0, 1), '/alat': (2, 0, 1), '/contactus': (1, 1, 1)})

    def test_pages_seen_after_the_request_do_not_count(self):
        now = datetime.now()
        visitor = self.visitor('/contactus', at=now - timedelta(hours=1))
        self.lead(visitor, '/contactus', at=now - timedelta(minutes=30))
        self.env['website.track'].create({'visitor_id': visitor.id, 'url': '/sesudah', 'visit_datetime': now})
        self.assertEqual(self.rows(self.report())['/sesudah'].viewed_count, 0)

    def test_one_visitor_is_counted_once(self):
        self.visitor('/alat', '/alat?warna=merah', '/alat/')
        self.assertEqual(self.rows(self.report())['/alat'].visitor_count, 1)

    def test_old_requests_have_an_unknown_page(self):
        self.lead(self.visitor('/contactus'))
        report = self.report()
        unknown = report.line_ids.filtered(lambda l: not l.path)
        self.assertEqual((unknown.name, unknown.lead_count), ('Halaman tidak diketahui', 1))
        self.assertEqual(self.rows(report)['/contactus'].lead_count, 0)

    def test_requests_from_elsewhere_are_left_out(self):
        self.env['crm.lead'].create({'name': 'Dari telepon', 'type': 'opportunity'})
        self.assertFalse(self.report().line_ids.filtered('lead_count'))

    def test_lost_request_still_counts(self):
        self.lead(self.visitor('/contactus'), '/contactus', active=False)
        self.assertEqual(self.rows(self.report())['/contactus'].lead_count, 1)

    def test_period_follows_the_user_clock(self):
        self.lead(self.visitor('/contactus', at=datetime(2026, 11, 1, 18, 0)), '/contactus', at=datetime(2026, 11, 1, 18, 0))   # 2 November pukul 01.00 di Jakarta
        self.assertFalse(self.report(date_from=date(2026, 11, 1), date_to=date(2026, 11, 1)).line_ids.filtered('lead_count'))
        report = self.report(date_from=date(2026, 11, 2), date_to=date(2026, 11, 2))
        self.assertEqual((self.rows(report)['/contactus'].lead_count, self.rows(report)['/contactus'].visitor_count), (1, 1))

    def test_changing_the_period_recounts(self):
        self.lead(self.visitor('/contactus'), '/contactus')
        with Form(self.report()) as form:
            self.assertTrue(len(form.line_ids))
            form.date_from = date(2020, 1, 1)
            form.date_to = date(2020, 1, 31)
        self.assertFalse(form.record.line_ids.filtered('lead_count'))
        with self.assertRaises(UserError):
            self.report(date_from=date(2026, 2, 1), date_to=date(2026, 1, 1))

    def test_quotes_orders_and_value(self):
        if 'order_ids' not in self.env['crm.lead']._fields:
            self.skipTest('sale_crm tidak terpasang')
        partner = self.env['res.partner'].create({'name': 'Pabrik Contoh'})
        product = self.env['product.product'].create({'name': 'Alat Uji', 'type': 'consu', 'list_price': 500, 'taxes_id': [Command.clear()]})
        source = self.env['utm.source'].create({'name': 'Iklan Pencarian'})
        lead = self.lead(self.visitor('/contactus'), '/contactus', partner_id=partner.id, source_id=source.id)
        self.lead(self.visitor('/contactus'), '/contactus')

        def order(price):
            return self.env['sale.order'].create({'partner_id': partner.id, 'opportunity_id': lead.id, 'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1, 'price_unit': price})]})
        order(500).action_confirm()
        order(300)
        order(200)._action_cancel()
        report = self.report(self.sales)
        row = self.rows(report)['/contactus']
        self.assertTrue(report.show_revenue)
        self.assertEqual((row.lead_count, row.quote_count, row.order_count, row.revenue), (2, 2, 1, 500))
        by_source = {(l.source, l.path): (l.lead_count, l.quote_count, l.order_count, l.revenue) for l in report.source_line_ids}
        self.assertEqual(by_source, {('Iklan Pencarian', '/contactus'): (1, 2, 1, 500), ('Tanpa sumber', '/contactus'): (1, 0, 0, 0)})
        hidden = self.report(self.markom)
        self.assertFalse(hidden.show_revenue)
        self.assertEqual((self.rows(hidden)['/contactus'].order_count, self.rows(hidden)['/contactus'].revenue), (1, 0))

    def test_other_companies_are_left_out(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        self.lead(self.visitor('/contactus'), '/contactus', company_id=other.id, user_id=False, team_id=False)
        self.assertFalse(self.report().line_ids.filtered('lead_count'))

    def test_who_may_open_it(self):
        for groups in ('base.group_user', 'base.group_user,sales_team.group_sale_salesman'):
            user = new_test_user(self.env, f'halaman.{len(groups)}', groups=groups)
            with self.assertRaises(AccessError):
                self.report(user)
        mine = self.report(self.markom)
        with self.assertRaises(AccessError):
            mine.with_user(self.sales).line_ids.mapped('path')

    def test_no_visitor_or_customer_in_the_report(self):
        """Tidak ada kolom yang menunjuk pengunjung, peluang, atau kontak, di layar maupun di datanya."""
        for name in ('clickerp.web.page.report', 'clickerp.web.page.line', 'clickerp.web.source.line'):
            related = {f.comodel_name for f in self.env[name]._fields.values() if f.relational}
            self.assertFalse(related & {'website.visitor', 'website.track', 'crm.lead', 'res.partner', 'sale.order'}, name)

    def test_page_of_another_website_is_left_out(self):
        other = self.env['website'].create({'name': 'Situs Kedua Uji'})
        self.lead(self.visitor('/khusus', website=other), '/khusus', web_form_website_id=other.id)
        self.assertNotIn('/khusus', self.rows(self.report()))
        self.assertEqual(self.rows(self.report(website_id=other.id))['/khusus'].lead_count, 1)

    # ------------------------------------------------------------------ formulir yang masih mengirim email
    def edited_contact_page(self):
        page = self.env.ref('website.contactus')
        page.with_context(website_id=self.website.id).write({'arch': page.arch_db.replace('data-model_name="crm.lead"', 'data-model_name="mail.mail"')})

    def test_page_that_still_sends_email_is_flagged(self):
        self.assertFalse(self.report().mail_note)
        self.edited_contact_page()
        report = self.report()
        row = self.rows(report)['/contactus']
        self.assertTrue(row.sends_email)
        self.assertIn('/contactus', report.mail_note)
        self.assertEqual((row.action_open_page()['type'], row.action_open_page()['url'][-10:]), ('ir.actions.act_url', '/contactus'))
        self.assertEqual(report.line_ids.sorted('sequence')[0], row, 'yang perlu dibetulkan tampil paling atas')

    def test_other_website_keeps_its_own_page(self):
        self.edited_contact_page()
        other = self.env['website'].create({'name': 'Situs Kedua Uji'})
        self.assertFalse(self.report(website_id=other.id).mail_note)

    def test_hidden_page_is_not_flagged(self):
        self.edited_contact_page()
        self.env['website.page'].search([('url', '=', '/contactus')]).is_published = False
        self.assertFalse(self.report().mail_note)

    # ------------------------------------------------------------------ layar
    def test_screen_opens_for_both(self):
        for user in (self.markom, self.sales):
            action = self.env['clickerp.web.page.report'].with_user(user).action_open()
            arch = etree.fromstring(self.env[action['res_model']].with_user(user).get_view(view_type='form')['arch'])
            self.assertTrue(arch.xpath("//field[@name='line_ids']"))
            self.env[action['res_model']].with_user(user).browse(action['res_id']).web_read({'line_ids': {'fields': {'path': {}}}, 'website_id': {'fields': {'display_name': {}}}})
            menus = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()
            self.assertIn(self.env.ref('clickerp_website_crm.menu_page_report').id, menus)


@tagged('post_install', '-at_install')
class TestSearchConsole(PageCase):
    """Berkas ekspor Search Console: dua bahasa, tidak dobel, dan aman dibaca."""

    PAGES = 'Top pages,Clicks,Impressions,CTR,Position\nhttps://contoh.test/alat,30,1000,3%,4.5\nhttps://contoh.test/alat?ref=x,10,1000,1%,8.5\nhttps://contoh.test/,5,50,10%,2\n'
    QUERIES = 'Top queries,Clicks,Impressions,CTR,Position\nalat ukur,20,400,5%,3.2\nmesin uji,4,90,4.4%,11\n'
    DATES = 'Date,Clicks,Impressions,CTR,Position\n2026-11-01,1,2,3%,4\n2026-11-30,1,2,3%,4\n'

    def pack(self, **files):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, text in files.items():
                archive.writestr(f'{name}.csv', text)
        return out.getvalue()

    def load(self, content, name='ekspor.zip', who=None, **vals):
        wizard = self.env['clickerp.web.search.import'].with_user(who or self.markom).create({'file': BinaryBytes(content if isinstance(content, bytes) else content.encode()), 'file_name': name, **vals})
        return wizard.action_import()

    def november(self, who=None):
        return self.report(who, date_from=date(2026, 11, 1), date_to=date(2026, 11, 30))

    def test_zip_fills_the_report(self):
        action = self.load(self.pack(Pages=self.PAGES, Queries=self.QUERIES, Chart=self.DATES))
        report = self.env[action['res_model']].with_user(self.markom).browse(action['res_id'])
        self.assertEqual((report.date_from, report.date_to), (date(2026, 11, 1), date(2026, 11, 30)))
        row = self.rows(report)['/alat']
        self.assertEqual((row.clicks, row.impressions, row.position), (40, 2000, 6.5), 'alamat yang sama digabung, posisinya ditimbang menurut tayangan')
        self.assertEqual([(q.name, q.clicks, q.position) for q in report.query_ids], [('alat ukur', 20, 3.2), ('mesin uji', 4, 11)])
        self.assertIn('30', report.search_note)

    def test_indonesian_headers(self):
        self.load(self.pack(Halaman='Halaman teratas;Klik;Tayangan;CTR;Posisi\nhttps://contoh.test/alat;1.234;20.000;6,2%;4,5\n', Diagram='Tanggal;Klik\n2026-11-01;1\n2026-11-30;1\n'))
        row = self.rows(self.november())['/alat']
        self.assertEqual((row.clicks, row.impressions, row.position), (1234, 20000, 4.5))

    def test_same_file_twice_is_not_doubled(self):
        content = self.pack(Pages=self.PAGES, Queries=self.QUERIES, Chart=self.DATES)
        self.load(content)
        self.load(content)
        self.assertEqual(self.env['clickerp.web.search.batch'].search_count([]), 2)   # satu halaman, satu kueri
        report = self.november()
        self.assertEqual((self.rows(report)['/alat'].clicks, len(report.query_ids)), (40, 2))

    def test_overlapping_files_are_not_added_up(self):
        self.load(self.PAGES, 'Pages.csv', date_from=date(2026, 9, 1), date_to=date(2026, 11, 30))
        self.load(self.PAGES.replace(',30,', ',50,'), 'Pages.csv', date_from=date(2026, 11, 1), date_to=date(2026, 12, 5))
        self.assertEqual(self.rows(self.november())['/alat'].clicks, 60, 'dipakai berkas dengan tanggal terakhir')

    def test_queries_of_one_page(self):
        self.load(self.pack(Queries=self.QUERIES, Chart=self.DATES, Filters='Filter,Value\nSearch type,Web\nPage,https://contoh.test/alat\n'))
        self.assertEqual(set(self.november().query_ids.mapped('page_path')), {'/alat'})

    def test_period_must_be_known(self):
        with self.assertRaisesRegex(UserError, 'tanggal'):
            self.load(self.PAGES, 'Pages.csv', date_from=False, date_to=False)

    def test_other_addresses_are_skipped(self):
        self.website.domain = 'https://contoh.test'
        self.load(self.PAGES + 'https://toko-lain.test/alat,900,900,1%,1\n', 'Pages.csv', date_from=date(2026, 11, 1), date_to=date(2026, 11, 30))
        self.assertEqual(self.rows(self.november())['/alat'].clicks, 40)

    def test_unsafe_or_wrong_files(self):
        bomb = self.pack(Pages='Top pages,Clicks,Impressions,CTR,Position\n' + 'a' * 60_000_000)
        many = self.pack(**{f'Pages{i}': self.PAGES for i in range(60)})
        for content, name in ((bomb, 'a.zip'), (many, 'b.zip'), (b'PK\x03\x04rusak', 'c.zip'), ('Nama,Umur\nBudi,3\n', 'd.csv'), (b'MZ\x00\x00', 'e.exe'), (self.pack(Lain='x,y\n1,2\n'), 'f.zip')):
            with self.assertRaises(UserError, msg=name):
                self.load(content, name)
        self.assertFalse(self.env['clickerp.web.search.batch'].search_count([]))

    def test_marketing_without_website_rights_may_import(self):
        self.load(self.pack(Pages=self.PAGES, Chart=self.DATES), who=self.sales)
        self.assertEqual(self.rows(self.november(self.sales))['/alat'].clicks, 40)
        with self.assertRaises(AccessError):
            self.load(self.pack(Pages=self.PAGES, Chart=self.DATES), who=new_test_user(self.env, 'halaman.biasa', groups='base.group_user'))

    def test_today_follows_the_local_day_before_seven_in_the_morning(self):
        self.env.user.tz = False
        with freeze_time('2026-11-10 20:00:00'):      # 03.00 WIB tanggal 11
            self.assertEqual(self.env['clickerp.web.page.report'].create({}).date_to, date(2026, 11, 11))

    def test_wrong_import_can_be_deleted(self):
        self.load(self.pack(Pages=self.PAGES, Chart=self.DATES))
        self.env['clickerp.web.search.batch'].with_user(self.markom).search([]).unlink()
        self.assertNotIn('/alat', self.rows(self.november()))


@tagged('post_install', '-at_install')
class TestFormPage(HttpCase):
    """Halaman pengirim formulir dicatat dari alamat yang dikirim peramban, tanpa ekor alamatnya."""

    def send(self, referer, **extra):
        self.authenticate(None, None)
        form = html.fromstring(self.url_open('/contactus').text).get_element_by_id('contactus_form')
        data = {form.get_element_by_id('contact1').get('name'): 'Budi Contoh', form.get_element_by_id('contact3').get('name'): 'budi@contoh.test',
                form.get_element_by_id('contact5').get('name'): 'Alat uji', form.get_element_by_id('contact6').get('name'): 'Butuh dua unit'}
        res = self.url_open('/website/form/crm.lead', data={**data, **extra}, headers={'Referer': referer} if referer else {})
        return self.env['crm.lead'].browse(json.loads(res.text)['id'])

    def test_page_is_recorded(self):
        lead = self.send(f'{self.base_url()}/contactus?subject=Rahasia&email=budi@contoh.test')
        self.assertEqual((lead.web_form_path, lead.web_form_website_id), ('/contactus', self.env.ref('base.default_website')))
        report = self.env['clickerp.web.page.report'].create({})
        self.assertGreaterEqual(report.line_ids.filtered(lambda l: l.path == '/contactus').lead_count, 1)

    def test_foreign_or_missing_address_is_unknown(self):
        self.assertFalse(self.send('https://jahat.test/contactus').web_form_path)
        self.assertFalse(self.send(None).web_form_path)

    def test_visitor_cannot_choose_the_page(self):
        self.assertEqual(self.send(f'{self.base_url()}/contactus', web_form_path='/karangan').web_form_path, '/contactus')
