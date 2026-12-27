"""Konversi memakai data seed. Angka acuan berasal dari definisi satuan (SI/NIST SP 811), bukan dari berkas seed."""
import re

from odoo.tests import tagged
from odoo.tools import file_open

from odoo.addons.clickerp_pi_measure.lib.engine import ConversionError

from .common import MeasureCommon

# (nilai, satuan, hasil, satuan) — ditulis terpisah supaya salah ketik faktor di seed tertangkap
REFERENCE = [
    (1, 'inch', 25.4, 'mm'), (1, 'ft', 12, 'inch'), (1, 'mil', 25.4, 'um'), (1, 'mile', 1.609344, 'km'), (1, 'yd', 3, 'ft'), (1, 'ft2', 144, 'in2'),
    (1, 'ha', 10000, 'm2'), (1, 'gal_us', 3.785411784, 'l'), (1, 'ft3', 28.316846592, 'l'), (128, 'fl_oz_us', 1, 'gal_us'), (1, 'lb', 453.59237, 'g'),
    (16, 'oz', 1, 'lb'), (5, 'ct', 1, 'g'), (1, 'kgf', 9.80665, 'n'), (1, 'lbf', 4.4482216152605, 'n'), (1, 'lbf_ft', 12, 'lbf_in'),
    (1, 'lbf_ft', 1.3558179483314, 'n_m'), (1, 'kgf_m', 100, 'kgf_cm'), (1, 'bar', 14.503773773, 'psi'), (1, 'atm', 760, 'torr'), (1, 'atm', 101.325, 'kpa'),
    (1, 'kgf_cm2', 0.980665, 'bar'), (1, 'inhg', 33.86388640341, 'hpa'), (1, 'inh2o', 249.08891, 'pa'), (1, 'ksi', 6.894757293168, 'mpa_s'),
    (1, 'kgf_mm2', 9.80665, 'mpa_s'), (1, 'n_mm2', 1, 'mpa_s'), (1, 'm3_h', 16.6666666667, 'l_min'), (1, 'cfm', 1.69901079552, 'm3_h'),
    (1, 'gpm_us', 3.785411784, 'l_min'), (1, 't_h', 1000, 'kg_h'), (1, 'g_cm3', 62.4279605761, 'lb_ft3'), (1, 'hp', 745.699871582, 'w'),
    (1, 'ps', 735.49875, 'w'), (1, 'kw', 3412.14163313, 'btu_h'), (1, 'kva', 1000, 'va'), (1, 'megohm', 1000, 'kohm'), (1, 'kv', 1000, 'v'),
    (4.7, 'uf', 4700, 'nf'), (3000, 'rpm', 50, 'hz'), (1, 'kwh', 3.6, 'mj_mega'), (1, 'kcal', 4.184, 'kj'), (1, 'btu', 1055.05585262, 'j'),
    (36, 'km_h', 10, 'm_s'), (1, 'knot', 1.852, 'km_h'), (100, 'ft_min', 0.508, 'm_s'), (1, 'mph', 1.609344, 'km_h'), (1, 'g_accel', 9.80665, 'm_s2'),
    (1, 'fc', 10.7639104167, 'lx'), (1, 'ftl', 3.42625909964, 'cd_m2'), (180, 'deg', 3.14159265359, 'rad'), (1, 'deg', 60, 'arcmin'), (1, 'arcmin', 60, 'arcsec'),
    (100, 'gon', 90, 'deg'), (1, 'hour', 60, 'minute'), (1, 'day', 24, 'hour'), (1, 'mw_cm2', 10, 'w_m2'), (1, 'pct_conc', 10000, 'ppm'), (1, 'ppm', 1000, 'ppb'),
    (1, 'mg_l', 1000, 'ug_l'), (1, 'ms_cm', 1000, 'us_cm'), (1, 's_m', 10, 'ms_cm'), (100, 'iacs', 58, 'ms_m_cond'), (1, 'pa_s_visc', 1000, 'cp'),
    (1, 'stokes', 100, 'cst'), (1, 'usv_h', 0.1, 'mrem_h'), (1, 'mt', 10, 'gauss'), (1, 'dh_german', 17.848, 'mg_caco3'), (1, 'pct_vol', 10000, 'ppm_v'),
    (1, 'mg_m3', 1000, 'ug_m3'), (1, 'count_ft3', 35.3146667215, 'count_m3'), (1, 'oz_yd2', 33.9057474749, 'g_m2'), (1, 'ci', 3.7e10, 'bq'),
    (4, 'ma', 0.004, 'a'), (1, 'ka', 1000, 'a'), (50, 'ua', 0.05, 'ma'), (1, 'msv', 1000, 'usv'), (1, 'kv_m', 1000, 'v_m'), (1, 'nm3_h', 16.6666666667, 'nl_min'),
    (1, 'mh', 1000, 'uh'), (1, 'mohm_cm', 10000, 'ohm_m'),
    # titik nol
    (100, 'celsius', 212, 'fahrenheit'), (0, 'celsius', 273.15, 'k'), (-40, 'fahrenheit', -40, 'celsius'), (0, 'k', 0, 'rankine'), (0, 'celsius', 491.67, 'rankine'),
    (0, 'bar_g', 1.01325, 'bar_a'), (0, 'psi_g', 14.6959487755, 'psi_a'), (2, 'bar_a', 0.98675, 'bar_g'),
    # rumus bernama
    (0, 'dbm', 1, 'mw_milli'), (30, 'dbm', 0, 'dbw'), (3, 'dbw', 1.99526231497, 'w'), (20, 'db_gain', 100, 'ratio_power'), (7, 'ph_unit', 1e-7, 'mol_h'),
    (0.65, 'aw', 65, 'erh'), (10, 'api', 1, 'sg'), (35, 'api', 0.84984984985, 'sg'),
]


@tagged('post_install', '-at_install')
class TestConversion(MeasureCommon):

    def assertClose(self, value, expected, message):
        self.assertLessEqual(abs(value - expected), 1e-9 * max(1.0, abs(expected)), f'{message}: {value} seharusnya {expected}')

    def test_known_equivalences(self):
        for value, source, expected, target in REFERENCE:
            self.assertClose(self.convert(value, source, target)['value'], expected, f'{value} {source} → {target}')

    def test_round_trip_for_every_open_pair(self):
        """Setiap satuan ke setiap satuan lain dalam skala yang sama, lalu kembali."""
        pairs = 0
        for scale in self.env['pi.measurement.scale'].search([]):
            self.assertTrue(scale.base_unit_id, scale.code)
            for source in scale.unit_ids:
                for target in scale.unit_ids - source:
                    for value in ((0.4, 7.25) if source.strategy == 'named_formula' or target.strategy == 'named_formula' else (0.0, 1.0, 123.456)):
                        back = target._convert(source._convert(value, target)['value'], source)['value']
                        # hasil disimpan 12 angka penting, jadi selisih wajar sebanding dengan angka terbesar yang dilewati
                        shift = max(abs(source.offset), abs(target.offset)) / abs(source.factor or 1)
                        tolerance = 1e-9 * max(1.0, abs(value), shift)
                        self.assertLessEqual(abs(back - value), tolerance, f'{value} {source.code} → {target.code} → {back}')
                        pairs += 1
        self.assertGreater(pairs, 2000)

    def test_every_reference_scale_is_covered(self):
        """Skala dengan lebih dari satu satuan wajib punya angka acuan di atas; round-trip saja tidak menangkap faktor yang salah."""
        covered = {code for row in REFERENCE for code in (row[1], row[3])}
        missing = [s.code for s in self.env['pi.measurement.scale'].search([]) if len(s.unit_ids) > 1 and not covered & set(s.unit_ids.mapped('code'))]
        self.assertEqual(sorted(missing), [])

    def test_accuracy_ignores_the_zero_point(self):
        self.assertEqual(self.convert(1.8, 'fahrenheit', 'celsius', delta=True)['value'], 1.0)
        self.assertFalse(self.convert(1, 'bar_g', 'bar_a', delta=True)['is_approximate'])

    def test_assumptions_are_flagged(self):
        self.assertFalse(self.convert(1, 'bar_g', 'psi_g')['is_approximate'])
        crossing = self.convert(1, 'bar_g', 'bar_a')
        self.assertTrue(crossing['is_approximate'])
        self.assertIn('atmosfer', crossing['note'])
        self.assertTrue(self.convert(5, 'ppm', 'mg_l')['is_approximate'])
        self.assertFalse(self.convert(5, 'ppm', 'ppb')['is_approximate'])

    def test_condition_dependent_conversions_are_locked_with_a_reason(self):
        for source, target, word in [('wb', 'db', 'basis'), ('mc', 'wb', 'basis'), ('us_cm', 'mg_l', 'tds'), ('cp', 'cst', 'massa jenis'), ('m3_h', 'kg_h', 'densitas'),
                                     ('dba', 'dbc', 'pembobotan'), ('dba', 'dbz', 'pembobotan'), ('dbc', 'dbz', 'pembobotan'), ('ppm_v', 'mg_m3', 'molekul'),
                                     ('bar', 'bar_a', 'gauge')]:
            for a, b in ((source, target), (target, source)):
                with self.assertRaises(ConversionError) as ctx:
                    self.convert(10, a, b)
                self.assertEqual(ctx.exception.code, 'locked', f'{a} → {b}')
                self.assertIn(word, str(ctx.exception).lower())

    def test_different_quantities_do_not_convert(self):
        with self.assertRaises(ConversionError) as ctx:
            self.convert(1, 'bar', 'celsius')
        self.assertEqual(ctx.exception.code, 'incompatible')

    def test_screen_call_returns_the_reason_instead_of_failing(self):
        Unit = self.env['pi.measurement.unit'].with_user(self.sales)
        self.assertEqual(Unit.convert(120, self.unit('psi').id, self.unit('bar').id)['value'], 8.27370875180)
        refused = Unit.convert(20, self.unit('wb').id, self.unit('db').id)
        self.assertFalse(refused['ok'])
        self.assertEqual(refused['reason_code'], 'locked')
        self.assertFalse(Unit.convert(20, self.unit('wb').id, 0)['ok'])

    def test_converter_window_shows_result_or_reason(self):
        window = self.env['pi.unit.converter'].with_user(self.sales).create({'value': 1, 'from_unit_id': self.unit('bar').id, 'to_unit_id': self.unit('psi').id})
        self.assertEqual((window.result, window.note), ('14,503774 psi', False))
        window.write({'value': 45, 'from_unit_id': self.unit('hrc').id, 'to_unit_id': self.unit('hv').id})
        self.assertFalse(window.result)
        self.assertIn('salinan berlisensi', window.note)

    def test_typing_a_symbol_offers_that_unit_first(self):
        Unit = self.env['pi.measurement.unit'].with_user(self.sales)
        self.assertEqual(Unit.name_search('bar', limit=5)[0][0], self.unit('bar').id, 'bukan mbar')
        self.assertEqual(Unit.name_search('BAR', limit=1)[0][0], self.unit('bar').id)
        self.assertEqual(len(Unit.name_search('bar', limit=2)), 2)

    def test_converter_tells_two_units_with_the_same_symbol_apart(self):
        """psi untuk tekanan dan psi untuk tegangan bahan tertulis sama."""
        pressure, stress = self.unit('psi'), self.unit('psi_s')
        self.assertEqual((pressure.display_name, stress.display_name), ('psi', 'psi'))
        Unit = self.env['pi.measurement.unit'].with_user(self.sales).with_context(pi_unit_show_scale=True)
        for source, expected in ((self.unit('bar'), pressure), (self.unit('mpa_s'), stress)):
            offered = Unit.with_context(pi_unit_near=source.id).name_search('psi')
            self.assertEqual(offered[0], (expected.id, f'psi — {expected.scale_id.name_id}'))
            self.assertIn((pressure | stress) - expected, Unit.browse([i for i, _n in offered]))

    def test_symbols_are_read_case_sensitively_first(self):
        Unit, power = self.env['pi.measurement.unit'], self.scale('power')
        self.assertEqual(Unit._find_symbol('mW', power).code, 'mw_milli')
        self.assertEqual(Unit._find_symbol('MW', power).code, 'mw_mega')
        self.assertFalse(Unit._find_symbol('mw', power), 'ambigu, jadi tidak ditebak')
        self.assertEqual(Unit._find_symbol('RPM', self.scale('frequency')).code, 'rpm')

    def test_engineering_units_never_touch_transaction_units(self):
        """Tidak ada satu pun UoM transaksi yang dibuat atau diubah oleh seed."""
        fields_ = ['name', 'relative_factor', 'relative_uom_id', 'active']
        before = self.env['uom.uom'].with_context(active_test=False).search([]).read(fields_)
        self.env['pi.catalog.seed']._run()
        self.assertEqual(self.env['uom.uom'].with_context(active_test=False).search([]).read(fields_), before)
        for model in ('product.template', 'stock.move', 'sale.order.line', 'purchase.order.line'):
            if model in self.env:
                self.assertFalse([n for n, f in self.env[model]._fields.items() if getattr(f, 'comodel_name', None) == 'pi.measurement.unit'], model)

    def test_no_dynamic_code_in_the_engine(self):
        for name in ('clickerp_pi_measure/lib/engine.py', 'clickerp_pi_measure/lib/terms.py', 'clickerp_smartfill/lib/tabular.py', 'clickerp_pi_measure/models/unit.py',
                     'clickerp_pi_measure/models/lookup.py', 'clickerp_pi_measure/models/seed.py'):
            with file_open(name) as handle:
                source = re.sub(r'"""[\s\S]*?"""|#.*', '', handle.read())
            self.assertFalse(re.search(r'\b(?:safe_eval|eval|exec|compile|__import__)\s*\(', source), name)
