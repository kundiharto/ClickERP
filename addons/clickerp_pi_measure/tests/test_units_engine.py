"""Mesin satuan (fungsi murni): nilai acuan ditulis terpisah dari seed, jadi salah ketik faktor tertangkap."""
from odoo.addons.clickerp_pi_measure.lib import engine
from odoo.tests.common import BaseCase

C = engine.UnitSpec('°C', 'affine_offset', 1.0, 273.15)
F = engine.UnitSpec('°F', 'affine_offset', 5 / 9, 459.67 * 5 / 9)
K = engine.UnitSpec('K', 'linear_factor', 1.0)
PSI = engine.UnitSpec('psi', 'linear_factor', 6894.757293168361)
BAR = engine.UnitSpec('bar', 'linear_factor', 100000.0)
W = engine.UnitSpec('W', 'linear_factor', 1.0)
DBM = engine.UnitSpec('dBm', 'named_formula', formula='dbm')
PH = engine.UnitSpec('pH', 'linear_factor', 1.0)
MOL = engine.UnitSpec('mol/L', 'named_formula', formula='hydrogen_ion')


class TestEngine(BaseCase):

    def test_linear(self):
        self.assertAlmostEqual(engine.convert(120, PSI, BAR), 8.27370875, places=8)

    def test_affine(self):
        self.assertEqual(engine.convert(212, F, C), 100.0)
        self.assertEqual(engine.convert(-40, C, F), -40.0)

    def test_difference_ignores_the_offset(self):
        self.assertEqual(engine.convert_delta(1.8, F, C), 1.0)

    def test_named_formula(self):
        self.assertAlmostEqual(engine.convert(30, DBM, W), 1.0, places=12)
        self.assertAlmostEqual(engine.convert(0.001, W, DBM), 0.0, places=12)
        self.assertAlmostEqual(engine.convert(1e-7, MOL, PH), 7.0, places=12)

    def test_range_is_sorted_when_the_formula_decreases(self):
        self.assertEqual(engine.range_to_base(1e-9, 1e-4, MOL), (4.0, 9.0))

    def test_formula_has_no_difference_conversion(self):
        with self.assertRaises(engine.ConversionError) as ctx:
            engine.convert_delta(1, DBM, W)
        self.assertEqual(ctx.exception.code, 'no_delta')

    def test_out_of_domain_is_explained(self):
        with self.assertRaises(engine.ConversionError) as ctx:
            engine.convert(0, W, DBM)
        self.assertEqual(ctx.exception.code, 'domain')

    def test_unknown_strategy_and_formula_are_refused(self):
        with self.assertRaises(engine.ConversionError):
            engine.convert(1, engine.UnitSpec('x', 'python', 1.0), W)
        with self.assertRaises(engine.ConversionError):
            engine.convert(1, engine.UnitSpec('x', 'named_formula', formula='__import__("os")'), W)

    def test_lookup_interpolates_and_never_extrapolates(self):
        points = [(20, 230), (30, 300), (40, 390)]
        self.assertEqual(engine.interpolate(points, 25), 265.0)
        self.assertEqual(engine.interpolate(points, 40), 390.0)
        for outside in (19.9, 40.1):
            with self.assertRaises(engine.ConversionError) as ctx:
                engine.interpolate(points, outside)
            self.assertEqual(ctx.exception.code, 'out_of_range')
