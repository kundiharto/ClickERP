from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CapabilityCommon


@tagged('post_install', '-at_install')
class TestSearch(CapabilityCommon):

    def test_units_are_converted_before_comparing(self):
        gauge = self.make_product('Gauge Contoh')
        self.cap(gauge, 'pressure', 0, 10, 'bar')
        for low, high, unit, expected in ((0, 1000, 'kpa', True), (0, 1001, 'kpa', False), (0, 145, 'psi', True), (0, 146, 'psi', False)):
            self.assertEqual(bool(self.search_range('pressure', low, high, unit)['results']), expected, (high, unit))

    def test_edge_of_range_survives_rounding(self):
        thermometer = self.make_product('Termometer Contoh')
        self.cap(thermometer, 'temperature', -58, 572, 'fahrenheit')
        self.assertTrue(self.search_range('temperature', -50, 300, 'celsius')['results'])

    def test_empty_answer_says_why(self):
        gauge = self.make_product('Gauge Contoh')
        self.cap(gauge, 'pressure', 0, 10, 'bar')
        pressure = self.cap(self.make_product('Gauge Lain'), 'pressure', 0, 20, 'bar').parameter_id
        empty = self.env['pi.measurement.parameter'].create({'name_id': 'Besaran Tanpa Produk', 'code': 'uji_tanpa_produk'})
        search = self.env['pi.capability.search'].create({'parameter_id': pressure.id, 'range_min': 500, 'range_max': 600, 'unit_id': pressure.default_unit_id.id})
        search.action_search()
        self.assertFalse(search.line_ids)
        self.assertGreaterEqual(search.filled_count, 2)
        search.parameter_id = empty
        search.action_search()
        self.assertEqual((len(search.line_ids), search.filled_count), (0, 0))

    def test_overlap_and_open_ended(self):
        balance = self.make_product('Timbangan Contoh')
        self.cap(balance, 'mass', None, 220, 'g', min_unbounded=True)
        self.assertTrue(self.search_range('mass', 0, 200, 'g')['results'])
        self.assertFalse(self.search_range('mass', 0, 1, 'kg')['results'])
        self.assertTrue(self.search_range('mass', 0, 1, 'kg', match='overlaps')['results'])

    def test_moisture_without_basis_shows_every_basis_with_a_badge(self):
        products = {}
        for unit in ('mc', 'wb', 'db'):
            products[unit] = self.make_product(f'Moisture Meter {unit}')
            self.cap(products[unit], 'moisture_content', 5, 40, unit)
        for unit in (None, 'mc'):
            answer = self.search_range('moisture_content', 10, 20, unit)
            self.assertEqual({r['basis'] for r in answer['results']}, {'%MC', '%WB', '%DB'}, unit)
        answer = self.search_range('moisture_content', 10, 20, 'wb')
        self.assertEqual(self.found(answer), products['wb'].product_variant_id)
        self.assertIn('basis', ' '.join(answer['notes']).lower())

    def test_hardness_per_scale_works_without_a_table(self):
        tester = self.make_product('Hardness Tester Contoh', categ_id=self.category('portable_hardness_tester').id)
        self.cap(tester, 'hardness_rockwell', 20, 70, 'hrc', is_primary=True)
        self.cap(tester, 'hardness_vickers', 80, 940, 'hv')
        self.cap(tester, 'hardness_leeb', 170, 960, 'hld')
        self.assertEqual(self.found(self.search_range('hardness_rockwell', 30, 60, 'hrc')), tester.product_variant_id)
        answer = self.search_range('hardness_rockwell', 80, 95, 'hrb')
        self.assertFalse(answer['results'])
        self.assertIn('salinan berlisensi', ' '.join(answer['notes']))

    def test_gauge_versus_absolute_is_flagged(self):
        self.cap(self.make_product('Sensor Absolut'), 'pressure', 0, 11, 'bar_a')
        answer = self.search_range('pressure', 0, 9, 'bar_g')
        self.assertTrue(answer['results'][0]['is_approximate'])
        self.assertIn('atmosfer', ' '.join(answer['notes']))

    def test_filters(self):
        inside, outside = self.make_product('Di Dalam', categ_id=self.category('thermometer').id), self.make_product('Di Luar')
        side = self.make_product('Sekunder', pi_secondary_categ_ids=[(6, 0, self.category('thermometer').ids)])
        for product in (inside, outside, side):
            self.cap(product, 'temperature', 0, 100, source_document_ref='Datasheet hal. 1')
        answer = self.search_range('temperature', 0, 50, 'celsius', category_id=self.category('temperature_humidity').id)
        self.assertEqual(self.found(answer), (inside | side).product_variant_ids)
        inside.pi_capability_ids.with_user(self.tech).action_verify()
        self.assertEqual(self.found(self.search_range('temperature', 0, 50, 'celsius', verified_only=True)), inside.product_variant_id)

    def test_search_window(self):
        self.cap(self.make_product('Gauge Contoh'), 'pressure', 0, 10, 'bar')
        window = self.env['pi.capability.search'].with_user(self.sales).create({
            'parameter_id': self.parameter('pressure').id, 'use_range': True, 'range_min': 0, 'range_max': 100, 'unit_id': self.unit('psi').id})
        self.assertEqual(window.display_name, 'Cari Alat Menurut Kemampuan')
        window.action_search()
        self.assertEqual((window.line_ids.product_id.name, window.line_ids.range_text), ('Gauge Contoh', '0–10 bar'))
        window.write({'range_max': 1000})
        window.action_search()
        self.assertFalse(window.line_ids)
        window.parameter_id = False
        with self.assertRaisesRegex(UserError, 'Yang Diukur'):
            window.action_search()

    def test_query_count_does_not_grow_with_products(self):
        def rows(count):
            for number in range(count):
                self.cap(self.make_product(f'Termometer {self.env.cr.now()} {number} {count}'), 'temperature', 0, 100 + number, 'celsius')

        def cost():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.search_range('temperature', 0, 50, 'celsius')
            return self.env.cr.sql_log_count - before
        rows(3)
        cost()
        small = cost()
        rows(15)
        cost()   # hangatkan lagi cache hak akses yang dikosongkan oleh pembuatan produk
        self.assertLessEqual(cost(), small + 2)
