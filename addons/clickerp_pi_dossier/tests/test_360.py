from datetime import date, datetime, timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools.misc import formatLang

from .common import DossierCommon


def texts(sections):
    out = []
    for sec in sections:
        out.append(sec.get('title', ''))
        for row in sec.get('rows', []):
            out.extend((c.get('text') if isinstance(c, dict) else c) or '' for c in (row if isinstance(row, list) else [row.get('label'), row.get('value')]))
        out.extend(sec.get('columns', []))
    return out


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class Test360(DossierCommon):

    def svc(self, user=None):
        return self.env['pi.product.360'].with_user(user or self.buyer)

    def test_header_and_every_tab_render_for_purchasing(self):
        product, _version = self.ready('Produk 360')
        self.spec(product, self.attr_ip, value_enum='IP65')
        header = self.svc().get_header(product.id)
        self.assertEqual(header['name'], 'Produk 360')
        self.assertEqual([t['id'] for t in header['tabs']],
                         ['summary', 'technical', 'sourcing', 'commercial', 'marketing', 'digital', 'operational', 'timeline'])
        for tab in header['tabs']:
            data = self.svc().get_tab(product.id, tab['id'])
            self.assertTrue(data['sections'], tab['id'])

    def test_timeline_opens_with_an_empty_message(self):
        product, _version = self.ready('Produk Pesan Kosong')
        self.env['mail.message'].sudo().create({'model': 'product.template', 'res_id': product.id, 'message_type': 'comment', 'body': False})
        product.message_post(body='Sudah dicek')
        self.assertIn('Sudah dicek', str(self.env['pi.product.360'].sudo()._tab_timeline(product)))

    def test_360_reads_sources_and_stores_nothing_duplicate(self):
        product = self.make_air_product('Sumber Tunggal')
        spec = self.spec(product, self.attr_ip, value_enum='IP65')
        self.assertIn('IP65', texts(self.svc().get_tab(product.id, 'technical')['sections']))
        spec.write({'value_enum': 'IP54'})
        again = texts(self.svc().get_tab(product.id, 'technical')['sections'])
        self.assertIn('IP54', again)
        self.assertNotIn('IP65', again, 'tidak ada salinan lama: setiap bagian membaca sumbernya')
        self.assertTrue(self.env.registry['pi.product.360']._abstract, '360° adalah layanan abstrak, tanpa tabel sendiri')
        stored = [n for n in self.env.registry if n.startswith('pi.') and not self.env.registry[n]._abstract
                  and any(s in n for s in ('360', 'dossier.cache', 'snapshot'))]
        self.assertEqual(stored, [])

    def test_360_is_read_only(self):
        product, _ = self.ready('Baca Saja')
        counts = lambda: [self.env[m].sudo().search_count([]) for m in ('pi.decision', 'clickerp.domain.event', 'pi.eligibility.log', 'pi.validity', 'pi.spec.impact')]
        before = counts()
        header = self.svc().get_header(product.id)
        for tab in header['tabs']:
            self.svc().get_tab(product.id, tab['id'])
        self.assertEqual(counts(), before, 'membuka Product 360° tidak boleh menulis apa pun')

    def test_sales_never_receives_cost_or_margin(self):
        product = self.make_product('Rahasia Biaya')
        self.verify(product)
        version = self.make_version(product, price=2000.0, approve=True)   # biaya beli 1200.0
        self.assertEqual(version.sudo().purchase_cost, 1200.0)
        service = self.svc(self.sales)
        header = service.get_header(product.id)
        self.assertNotIn('sourcing', [t['id'] for t in header['tabs']])
        with self.assertRaises(AccessError):
            service.get_tab(product.id, 'sourcing')
        commercial = service.get_tab(product.id, 'commercial')['sections']
        self.assertNotIn('Margin %', texts(commercial))
        everything = str(header) + ''.join(str(service.get_tab(product.id, t['id'])) for t in header['tabs'])
        forms = lambda value: [str(value), formatLang(self.env, value, digits=2), service._number(value)]
        self.assertIn(formatLang(service.env, 2000.0, digits=2), everything, 'harga jual terlihat')
        for form in forms(1200.0) + ['1.200', '1,200', '1200']:
            self.assertNotIn(form, everything, 'harga beli tidak boleh bocor ke Sales')
        self.assertIn('Margin %', texts(self.svc(self.buyer).get_tab(product.id, 'commercial')['sections']))

    def test_sales_sees_selling_price_warranty_and_lead_time(self):
        product, version = self.ready('Harga Jual Terlihat')
        cols = texts(self.svc(self.sales).get_tab(product.id, 'commercial')['sections'])
        for label in ('Harga jual', 'Garansi (bln)', 'Waktu kirim (hr)'):
            self.assertIn(label, cols)

    def test_non_pi_user_is_refused(self):
        plain = self.env['res.users'].create({'name': 'plain_internal', 'login': 'plain_internal', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        product = self.make_air_product()
        with self.assertRaises(AccessError):
            self.svc(plain).get_header(product.id)

    def test_validity_timeline_marks_missing_and_today(self):
        product, _ = self.ready('Linimasa')
        items = {i['label']: i for i in self.svc().get_tab(product.id, 'commercial')['sections'][1]['items']}
        self.assertEqual(len(items), 8, 'delapan jenis masa berlaku selalu tampil')
        self.assertEqual(items['Harga Jual']['status'], 'valid')
        self.assertEqual(items['Ketentuan Khusus']['status'], 'missing')
        today = self.svc().get_tab(product.id, 'commercial')['sections'][1]['today']
        self.assertTrue(0 <= today <= 100)

    def test_timeline_lists_decisions_and_spec_revisions(self):
        product, _ = self.ready('Riwayat')
        self.spec(product, self.attr_ip, value_enum='IP65')
        rows = self.svc().get_tab(product.id, 'timeline')['sections'][0]['rows']
        kinds = {r[1] for r in rows}
        self.assertIn('Keputusan', kinds)
        self.assertTrue(any('revisi spesifikasi' in str(r[2]) for r in rows))

    def test_summary_explains_blockers_and_dossier_causes(self):
        product = self.make_air_product('Belum Siap')
        header = self.svc().get_header(product.id)
        self.assertIn(header['eligibility'], ('no_offer', 'blocked'))
        self.assertTrue(header['suggestions'])
        summary = self.svc().get_tab(product.id, 'summary')['sections']
        self.assertIn('Kelayakan penawaran: alasan', texts(summary))

    def test_open_quotation_impact_appears_in_commercial_tab(self):
        product, _ = self.ready('Dampak')
        self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': 1000})]})
        self.spec(product, self.attr_ip, value_enum='IP65')
        self.process_events()
        section = [s for s in self.svc().get_tab(product.id, 'commercial')['sections'] if s['title'].startswith('Penawaran pelanggan terdampak')][0]
        self.assertEqual(len(section['rows']), 1)

    def test_sourcing_tab_lists_quotations_when_module_present(self):
        if 'pi.supplier.quotation' not in self.env:
            self.skipTest('Sourcing belum dipasang')
        product = self.make_air_product('Dengan Kutipan')
        supplier = self.env['res.partner'].create({'name': 'PT Pemasok 360'})
        usd = self.env.ref('base.USD')
        self.env['pi.supplier.quotation'].with_user(self.buyer).create({
            'partner_id': supplier.id, 'supplier_reference': 'Q-360', 'valid_from_date': self.now.date(),
            'valid_until_date': (self.now + timedelta(days=30)).date(), 'currency_id': usd.id,
            'line_ids': [(0, 0, {'product_tmpl_id': product.id, 'min_qty': 1.0, 'unit_price': 55.0})]})
        rows = self.svc().get_tab(product.id, 'sourcing')['sections'][0]['rows']
        self.assertEqual(len(rows), 1)

    def test_numbers_and_dates_follow_the_user_language(self):
        self.env['res.lang']._activate_lang('id_ID')
        self.buyer.lang = 'id_ID'
        product, version = self.ready('Format Indonesia')
        service = self.svc().with_context(lang='id_ID')
        self.assertEqual([service._number(v) for v in (13.3, 5.0, 1234.5)], ['13,3', '5', '1.234,5'])
        header = service.get_header(product.id)
        self.assertEqual(header['score_display'], service._number(header['score']))
        sections = service.get_tab(product.id, 'commercial')['sections']
        price = sections[0]['rows'][0][2]
        self.assertTrue(price.endswith(' ' + version.currency_id.name), price)
        self.assertRegex(price, r'^[\d.]+(,\d+)? ')
        self.assertRegex(sections[1]['from'], r'^\d{2}/\d{2}/\d{4}$')

    def test_datetime_is_shown_as_local_date(self):
        """22:00 UTC tanggal 1 sudah tanggal 2 di Jakarta."""
        self.env.company.tz = 'Asia/Jakarta'
        self.assertEqual(self.svc()._day(datetime(2026, 3, 1, 22, 0)), self.svc()._day(date(2026, 3, 2)))
