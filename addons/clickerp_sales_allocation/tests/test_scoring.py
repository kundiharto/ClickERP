from odoo.tests import BaseCase, tagged

from ..lib import scoring


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestScoring(BaseCase):

    def test_small_samples_do_not_win(self):
        """Contoh di spesifikasi: 7 dari 10 dibanding 90 dari 200."""
        few, many = scoring.smooth(7, 10, 0.4, 20), scoring.smooth(90, 200, 0.4, 20)
        self.assertLess(few - many, 0.06)
        self.assertGreater(0.7 - 0.45, 0.2)
        self.assertIsNone(scoring.smooth(0, 0, 0.4, 0))

    def test_equal_to_the_team_is_par(self):
        self.assertEqual(scoring.relative(0.2, 0.2, 70), 70)
        self.assertEqual(scoring.relative(0.9, 0.2, 70), 100)
        self.assertIsNone(scoring.relative(0.2, 0, 70))

    def test_windows(self):
        self.assertEqual(scoring.blend(80, 60, 0.6, True), 72)
        self.assertEqual(scoring.blend(80, 60, 0.6, False), 60, 'sampel 30 harinya kurang')
        self.assertEqual(scoring.blend(None, 60, 0.6, True), 60)
        self.assertIsNone(scoring.blend(None, None, 0.6, True))

    def test_missing_parts_are_not_zero(self):
        self.assertEqual(scoring.total([(60, 80), (40, None)], 0.6), (80, 0.6))
        self.assertEqual(scoring.total([(50, 80), (50, None)], 0.6), (None, 0.5))
        self.assertEqual(scoring.total([(0, 80)], 0.6), (None, 0.0))

    def test_curve(self):
        curve = [(50, 100), (60, 90), (70, 80), (80, 60), (90, 30), (95, 10), (100, 0)]
        self.assertEqual([scoring.on_curve(curve, v) for v in (0, 50, 55, 75, 100, 180)], [100, 100, 95, 70, 0, 0])
        self.assertEqual(scoring.on_curve([], 80), 1)

    def test_confidence(self):
        self.assertEqual([scoring.confidence(*a) for a in ((0.9, 40, 10), (0.7, 12, 10), (0.9, 5, 10), (0.4, 90, 10))], ['high', 'medium', 'low', 'low'])
        self.assertEqual((scoring.middle([]), scoring.middle([3, 1, 2]), scoring.middle([4, 1])), (0, 2, 2.5))
