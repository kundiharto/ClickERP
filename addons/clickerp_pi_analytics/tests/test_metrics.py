import json
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_analytics.models.metric import AREAS
from odoo.addons.clickerp_pi_analytics.models.insight_rules import pi_repeated_unmet_demand
from odoo.addons.clickerp_pi_core.models.util import internal

from .common import AnalyticsCommon


@tagged('post_install', '-at_install', 'clickerp_pi_analytics')
class TestMetrics(AnalyticsCommon):

    # ------------------------------------------------------------------ katalog
    def test_every_metric_is_defined_and_computable(self):
        metrics = self.env['pi.metric'].search([])
        self.assertEqual(set(metrics.mapped('area')), {a for a, _l in AREAS})
        service = self.env['pi.analytics']
        for metric in metrics:
            self.assertTrue(metric.definition and metric.formula and metric.source and metric.owner_role, metric.code)
            self.assertEqual(hasattr(service, '_m_' + metric.code), not metric.unavailable_reason, metric.code)
        functions = {n[3:] for n in dir(type(service)) if n.startswith('_m_')}
        self.assertEqual(functions, set(metrics.filtered(lambda m: not m.unavailable_reason).mapped('code')))

    def test_unavailable_metric_never_shows_a_number(self):
        for metric in self.env['pi.metric'].search([('unavailable_reason', '!=', False)]):
            data = self.metric(metric.code)
            self.assertEqual((data['status'], data['value'], data['display']), ('unavailable', None, 'Tidak tersedia'))
            self.assertTrue(data['note'])
        self.assertEqual(self.metric('prs_traffic')['status'], 'unavailable')

    def test_definition_is_locked_but_owner_is_not(self):
        metric = self.env.ref('clickerp_pi_analytics.metric_com_margin').with_user(self.governance)
        metric.owner_id = self.pricer
        with self.assertRaises(AccessError):
            metric.definition = 'Arti lain'
        with self.assertRaises(AccessError):
            metric.with_user(self.sales).write({'sequence': 1})

    def test_every_dashboard_renders_for_every_role(self):
        for user in (self.sales, self.buyer, self.pricer, self.tech, self.writer, self.editor, self.admin_product, self.governance):
            for area, _label in AREAS:
                if not self.service(user)._can_area(area):
                    with self.assertRaises(AccessError):
                        self.service(user).get_dashboard(area)
                    continue
                data = self.service(user).get_dashboard(area)
                json.dumps(data)
                self.assertTrue(data['metrics'] and data['computed_at'])
                for item in data['metrics']:
                    self.assertTrue(item['definition'] and item['source'] and item['display'], item['code'])
                for table in data['tables']:
                    for row in table['rows']:
                        self.assertEqual(len(row), len(table['columns']), table['title'])
        for area, _label in AREAS:
            with self.assertRaises(AccessError):
                self.service(self.outsider).get_dashboard(area)

    def test_metric_actions_open_the_same_records_they_count(self):
        self.ask('Pompa', status='unmatched')
        self.make_version(self.make_product('Hitung'), approve=True)
        checked = 0
        for area, _label in AREAS:
            for item in self.service(self.boss).get_metrics(area):
                if item['status'] == 'ok' and item['action'] and item['unit'] == 'count' and item['code'] != 'com_approval_pending':
                    action = item['action']
                    self.assertEqual(self.env[action['res_model']].with_user(self.boss).search_count(action['domain']), item['value'], item['code'])
                    checked += 1
        self.assertGreater(checked, 10)

    # ------------------------------------------------------------------ akurasi pada data uji
    def test_demand_numbers_split_customer_and_internal(self):
        names = ('demand_requests', 'demand_internal', 'demand_unmet')
        before = {c: self.metric(c)['value'] for c in names}
        product = self.make_product('Anemometer Permintaan')
        self.ask('Anemometer', product)
        self.ask('Pompa Asam', status='unmatched')
        self.ask('Pompa Asam', status='unfulfillable')
        self.ask('Ide tim', origin='internal', status='unmatched')
        self.ask('Pompa Asam', status='unmatched', days_ago=400)
        after = {c: self.metric(c)['value'] for c in names}
        self.assertEqual({c: after[c] - before[c] for c in names}, {'demand_requests': 3, 'demand_internal': 1, 'demand_unmet': 2})

    def test_rates_without_denominator_are_no_data_not_zero(self):
        self.env['pi.inquiry'].search([]).unlink()
        for code in ('demand_match_rate', 'demand_quoted_rate', 'demand_win_rate'):
            data = self.metric(code)
            self.assertEqual((data['status'], data['value'], data['display']), ('no_data', None, 'Belum ada data'), code)
        product = self.make_product('Pembagi')
        self.ask('A', product)
        for i in range(3):
            self.ask(f'B{i}', status='unmatched')
        self.assertEqual(self.metric('demand_match_rate')['value'], 25.0)

    def test_repeated_unmet_request_becomes_a_reasoned_recommendation(self):
        for text in ('Pompa Asam Kimia', 'pompa asam kimia', 'POMPA  ASAM KIMIA'):
            self.ask(text, status='unmatched')
        self.ask('Hanya Sekali', status='unmatched')
        recs = self.service(self.sales).get_dashboard('demand')['recommendations']
        mine = [r for r in recs if 'pompa asam' in r['text'].lower()]
        self.assertEqual(len(mine), 1)
        self.assertIn('3 kali', mine[0]['reason'])
        self.assertFalse([r for r in recs if 'Hanya Sekali' in r['text']])
        for rec in recs:
            self.assertTrue(rec['reason'] and rec['source'])

    def test_supplier_price_change_compares_like_with_like(self):
        product = self.make_product('Harga Naik')
        self.quote(product, 100.0, days_ago=40)
        self.quote(product, 300.0, days_ago=30, partner=self.supplier2)     # pemasok lain: bukan pembanding
        latest = self.quote(product, 120.0, days_ago=2)
        changes = [c for c in self.service(self.buyer)._price_changes(self.service(self.buyer)._ctx(90)) if c[0].product_tmpl_id == product]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][0].quotation_id, latest)
        self.assertAlmostEqual(changes[0][2], 20.0)
        self.assertRegex(str(self.service(self.buyer).get_dashboard('sourcing')['tables']), r'\+20[.,]0%')

    def test_price_expiry_uses_live_time(self):
        before = (self.metric('com_price_expired')['value'], self.metric('com_price_expiring')['value'])
        version = self.make_version(self.make_product('Kedaluwarsa'), approve=True)
        self.shift(version, 'selling_price', -10, 5)
        self.assertEqual((self.metric('com_price_expired')['value'], self.metric('com_price_expiring')['value']), (before[0], before[1] + 1))
        self.shift(version, 'selling_price', -10, -1)
        self.assertEqual((self.metric('com_price_expired')['value'], self.metric('com_price_expiring')['value']), (before[0] + 1, before[1]))

    def test_expiring_quotation_is_counted_once_even_when_used_by_an_offer(self):
        before = self.metric('com_quote_expiring')['value']
        product = self.make_product('Kutipan Habis')
        quotation = self.quote(product, 100.0)
        quotation._get_validity().write({'valid_until': self.now + timedelta(days=10)})
        self.shift(self.make_version(product, approve=True), 'supplier_quotation', -1, 10)
        self.assertEqual(self.metric('com_quote_expiring')['value'], before + 1)
        self.assertIn(quotation.name, str(self.service(self.sales).get_dashboard('commercial')['tables']))

    def test_unchecked_products_are_mentioned(self):
        product = self.make_product('Belum Diperiksa')
        self.env.cr.execute('UPDATE product_template SET pi_eligibility_status = NULL WHERE id = %s', (product.id,))
        product.invalidate_recordset()
        self.assertIn('belum pernah diperiksa', self.metric('com_no_offer')['note'])

    def test_violation_counts_blocked_and_missing_offers(self):
        before = self.metric('com_violations')['value']
        product = self.make_product('Dilanggar')
        Log = self.env['pi.eligibility.log'].sudo()
        for status, would in (('blocked', True), ('no_offer', True), ('eligible', False)):
            internal(Log).create({'product_tmpl_id': product.id, 'result': status, 'would_block': would, 'evaluated_at': self.now})
        self.assertEqual(self.metric('com_violations')['value'], before + 2)

    def test_insight_names_the_repeated_request(self):
        for _i in range(3):
            self.ask('Kompresor Medis Uji', status='unmatched')
        result = pi_repeated_unmet_demand(self.env(user=self.sales))
        self.assertTrue(result)
        self.assertIsNone(pi_repeated_unmet_demand(self.env(user=self.writer)))

    def test_margin_drop_versus_replaced_version(self):
        before = self.metric('com_margin_drop', self.pricer)['value']
        product = self.make_product('Margin Turun')
        self.make_version(product, price=1000.0, purchase_cost=600.0, approve=True)
        self.make_version(product, price=1000.0, purchase_cost=800.0, approve=True)
        self.assertEqual(self.metric('com_margin_drop', self.pricer)['value'], before + 1)

    def test_unapproved_legacy_versions_do_not_distort_margin(self):
        self.make_version(self.make_product('Disetujui'), price=1000.0, purchase_cost=600.0, approve=True)
        before = self.metric('com_margin', self.pricer)
        product = self.make_product('Harga Bawaan', list_price=1.0, standard_price=50000.0)
        self.env['pi.commercial.service']._backfill_legacy()
        legacy = self.env['pi.offer.version'].search([('product_tmpl_id', '=', product.id), ('state', '=', 'active')])
        self.assertTrue(legacy.legacy)
        after = self.metric('com_margin', self.pricer)
        self.assertEqual(after['value'], before['value'])
        self.assertIn('versi otomatis', after['note'])
        margins = [t for t in self.service(self.pricer).get_dashboard('commercial')['tables'] if 'Margin' in t['title']]
        self.assertNotIn('Harga Bawaan', str(margins[0]['rows']))

    def test_presence_coverage(self):
        self.env['pi.product.website'].search([]).unlink()
        self.assertEqual(self.metric('prs_coverage')['status'], 'no_data')
        first, second = self.make_product('Tampil Satu'), self.make_product('Tampil Dua')
        Mapping = self.env['pi.product.website'].with_user(self.writer)
        Mapping.create({'product_tmpl_id': first.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/satu'})
        Mapping.create({'product_tmpl_id': second.id, 'website_id': self.site.id})
        self.assertEqual(self.metric('prs_coverage')['value'], 50.0)

    def test_content_publication_counted_in_period(self):
        before = self.metric('cnt_published', self.writer)['value']
        _version, publication = self.publish(self.content(self.make_product('Terbit')))
        self.assertEqual(self.metric('cnt_published', self.writer)['value'], before + 1)
        self.backdate(publication, self.now - timedelta(days=120), 'published_at')
        self.assertEqual(self.metric('cnt_published', self.writer)['value'], before)

    # ------------------------------------------------------------------ kerahasiaan biaya
    def test_cost_and_margin_never_reach_unprivileged_roles(self):
        product = self.make_product('Rahasia')
        self.make_version(product, price=1000.0, purchase_cost=777.0, approve=True)
        for user in (self.sales, self.writer):
            data = self.service(user).get_dashboard('commercial')
            margin = next(m for m in data['metrics'] if m['code'] == 'com_margin')
            self.assertEqual((margin['status'], margin['value']), ('restricted', None))
            self.assertFalse([t for t in data['tables'] if 'Margin' in t['title']])
            with self.assertRaises(AccessError):
                self.service(user).get_dashboard('sourcing')
        self.assertTrue([t for t in self.service(self.pricer).get_dashboard('commercial')['tables'] if 'Margin' in t['title']])

    def test_product_360_gains_price_trend_and_demand(self):
        product = self.make_product('Tiga Enam Puluh')
        self.quote(product, 100.0, days_ago=20)
        self.quote(product, 90.0, days_ago=1)
        self.assertRegex(str(self.env['pi.product.360'].with_user(self.buyer).get_tab(product.id, 'sourcing')), r'-10[.,]0%')
        self.assertIn('Permintaan produk', str(self.env['pi.product.360'].with_user(self.sales).get_tab(product.id, 'commercial')))
        self.assertNotIn('Permintaan produk', str(self.env['pi.product.360'].with_user(self.writer).get_tab(product.id, 'commercial')))
