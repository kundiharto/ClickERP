from odoo.tests.common import BaseCase, tagged

from odoo.addons.clickerp_ai_native.services import stats


@tagged('post_install', '-at_install', 'clickerp_ai_native')
class TestStats(BaseCase):

    def test_robust_z_flags_outlier_only(self):
        hist = [100, 102, 98, 101, 99, 103, 97, 100]
        self.assertGreater(stats.robust_z(160, hist), 3.5)
        self.assertLess(abs(stats.robust_z(101, hist)), 1.5)

    def test_robust_z_needs_history_and_handles_zero_spread(self):
        self.assertIsNone(stats.robust_z(10, [1, 2]))
        self.assertEqual(stats.robust_z(100, [100] * 6), 0.0)
        self.assertGreater(stats.robust_z(300, [100] * 6), 3.5)

    def test_linear_forecast_follows_trend(self):
        fc, meta = stats.forecast([10, 20, 30, 40, 50], 2)
        self.assertAlmostEqual(fc[0], 60, delta=0.01)
        self.assertAlmostEqual(fc[1], 70, delta=0.01)
        self.assertEqual(meta['method'], 'tren_linear')

    def test_seasonal_forecast_repeats_pattern(self):
        ys = [10, 20, 30, 10, 20, 30, 10, 20, 30, 10, 20, 30]
        fc, meta = stats.forecast(ys, 3, season=3)
        self.assertTrue(meta['seasonal'])
        self.assertLess(fc[0], fc[1])
        self.assertLess(fc[1], fc[2])

    def test_forecast_never_negative_and_small_samples(self):
        fc, _ = stats.forecast([50, 30, 10], 5)
        self.assertTrue(all(v >= 0 for v in fc))
        self.assertEqual(stats.forecast([], 2)[0], [0.0, 0.0])
        self.assertEqual(stats.forecast([7, 8], 2)[0], [8.0, 8.0])

    def test_days_of_cover(self):
        self.assertEqual(stats.days_of_cover(100, 5), 20)
        self.assertEqual(stats.days_of_cover(100, 0), float('inf'))
        self.assertEqual(stats.days_of_cover(-5, 5), 0)

    def test_ewma_weights_recent(self):
        self.assertGreater(stats.ewma([0] * 10 + [100]), stats.ewma([100] + [0] * 10))
