"""K1, K2, K4, K5: rumus murni."""
from datetime import datetime as dt
from datetime import timedelta

from odoo.tests import BaseCase, tagged

from ..lib import calendar_spec, intervals, scoring, stats

HOUR = 3600
OFFICE = [[8 * HOUR, 12 * HOUR], [13 * HOUR, 17 * HOUR]]


def spec(tz='Asia/Jakarta', weekly=None, **kw):
    return {'tz': tz, 'weekly': weekly or {str(d): OFFICE for d in range(5)}, 'dated': {}, 'leaves': [], **kw}


def wib(*args):
    return dt(*args) - timedelta(hours=7)


def business(data, start, end):
    return intervals.seconds(calendar_spec.windows(data, start, end))


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestLib(BaseCase):

    # 2026-01-05 adalah Senin
    def test_k1_business_hours(self):
        self.assertEqual(business(spec(), wib(2026, 1, 3, 22), wib(2026, 1, 5, 8, 15)), 900)
        self.assertEqual(business(spec(), wib(2026, 1, 5, 11, 30), wib(2026, 1, 5, 13, 45)), 4500)
        holiday = [[wib(2026, 1, 9).isoformat(), wib(2026, 1, 10).isoformat()]]
        self.assertEqual(business(spec(leaves=holiday), wib(2026, 1, 8, 16), wib(2026, 1, 12, 9)), 7200)

    def test_k1_timezones_give_different_results(self):
        start, end = dt(2026, 1, 5, 0), dt(2026, 1, 5, 6)
        self.assertEqual(business(spec(), start, end), 4 * HOUR)            # 07.00–13.00 WIB → 08–12
        self.assertEqual(business(spec('UTC'), start, end), 0)
        self.assertEqual(business(spec('Asia/Jayapura'), start, end), 5 * HOUR)

    def test_k1_dst(self):
        night = {str(d): [[0, 6 * HOUR]] for d in range(7)}
        # New York: 8 Maret 2026 kehilangan satu jam, 1 November 2026 bertambah satu jam
        self.assertEqual(business(spec('America/New_York', night), dt(2026, 3, 8, 5), dt(2026, 3, 8, 12)), 5 * HOUR)
        self.assertEqual(business(spec('America/New_York', night), dt(2026, 11, 1, 4), dt(2026, 11, 1, 12)), 7 * HOUR)

    def test_k1_multi_shift_and_midnight(self):
        shifts = {'0': [[6 * HOUR, 14 * HOUR], [14 * HOUR, 22 * HOUR], [22 * HOUR, 24 * HOUR]], '1': [[0, 6 * HOUR]]}
        self.assertEqual(business(spec(weekly=shifts), wib(2026, 1, 5), wib(2026, 1, 7)), 24 * HOUR)

    def test_k1_versions_keep_history(self):
        series = [(dt(1970, 1, 1), spec()), (wib(2026, 1, 6), spec(weekly={'1': [[8 * HOUR, 10 * HOUR]]}))]
        total = intervals.seconds(calendar_spec.series_windows(series, wib(2026, 1, 5), wib(2026, 1, 7)))
        self.assertEqual(total, 10 * HOUR)

    def test_add_seconds(self):
        series = [(dt(1970, 1, 1), spec())]
        self.assertEqual(calendar_spec.add_seconds(series, wib(2026, 1, 9, 16), 2 * HOUR), wib(2026, 1, 12, 9))
        self.assertIsNone(calendar_spec.add_seconds([(dt(1970, 1, 1), {'tz': 'UTC'})], dt(2026, 1, 1), 60))

    def test_k2_pauses(self):
        day = [(wib(2026, 1, 5, 8), wib(2026, 1, 5, 17))]
        work = calendar_spec.windows(spec(), *day[0])
        external = [(wib(2026, 1, 5, 9), wib(2026, 1, 5, 11))]
        approval = [(wib(2026, 1, 5, 10), wib(2026, 1, 5, 12, 30))]
        self.assertEqual(intervals.seconds(intervals.intersect(work, external)), 2 * HOUR)
        self.assertEqual(intervals.seconds(intervals.intersect(work, approval)), 2 * HOUR)
        self.assertEqual(intervals.seconds(intervals.subtract(work, external + approval)), 5 * HOUR)
        # di luar jam kerja tidak mengurangi apa pun
        self.assertEqual(intervals.seconds(intervals.subtract(work, [(wib(2026, 1, 5, 17), wib(2026, 1, 6, 8))])), 8 * HOUR)

    def test_k4_percentiles(self):
        data = [600, 900, 1200, 1500, 1800, 2400, 3000, 3600, 7200, 14400]
        self.assertEqual(stats.summary(data), {'count': 10, 'median': 2100, 'p90': 7920, 'sufficient': True})
        self.assertIsNone(stats.percentile([], .5))
        self.assertEqual(stats.percentile([7, 7, 7], .9), 7)
        self.assertEqual((stats.percentile(data, 0), stats.percentile(data, 1)), (600, 14400))
        self.assertIsNone(stats.summary([1, 2, 3, 4])['median'])
        self.assertEqual(stats.summary([1, 2, 3, 4, 5])['median'], 3)
        self.assertEqual(stats.summary([None, 1], minimum=1)['count'], 1)

    def test_k5_classification(self):
        limits = {'min_sample': 5, 'wpi': 1.25, 'speed': 80, 'waiting': .5}
        base = {'sample': 10, 'wpi': .9, 'wpi_status': 'ok', 'speed': 95, 'waiting_ratio': .1}
        self.assertEqual(scoring.classify({**base, 'wpi': 1.4, 'speed': 65}, limits)[:2], ('overload_risk', ['coaching_needed']))
        self.assertEqual(scoring.classify({**base, 'speed': 60}, limits)[0], 'coaching_needed')
        self.assertEqual(scoring.classify({**base, 'speed': 60, 'waiting_ratio': .55}, limits)[:2], ('process_wait', ['coaching_needed']))
        self.assertEqual(scoring.classify({**base, 'waiting_ratio': .5}, limits)[0], 'healthy')
        self.assertEqual(scoring.classify({**base, 'sample': 2, 'wpi': 2}, limits)[:2], ('insufficient_sample', ['overload_risk']))
        self.assertEqual(scoring.classify({**base, 'wpi': None, 'wpi_status': 'no_capacity'}, limits)[0], 'overload_risk')
        self.assertEqual(scoring.classify({**base, 'wpi': 1.4, 'waiting_ratio': .6}, limits, ['process_wait'])[0], 'process_wait')

    def test_k5_missing_is_never_zero(self):
        weights = {'speed': 40, 'throughput': 30, 'quality': 30}
        self.assertEqual(scoring.pressure(100, 0), (None, 'no_capacity'))
        self.assertEqual(scoring.pressure(0, 0), (None, 'idle'))
        self.assertEqual(scoring.throughput(100, 0, .7), (None, None))
        self.assertIsNone(scoring.speed([]))
        self.assertEqual(scoring.composite({'speed': 80, 'throughput': 90, 'quality': 100}, weights)[0], 89)
        score, _used, missing = scoring.composite({'speed': 80, 'throughput': None, 'quality': 100}, weights)
        self.assertEqual((score, missing), (None, ['throughput']))
        score, used, _missing = scoring.composite({'speed': 80, 'throughput': None, 'quality': 100}, weights, 'renormalize')
        self.assertAlmostEqual(score, (80 * 40 + 100 * 30) / 70)
        self.assertAlmostEqual(sum(used.values()), 100)
        with self.assertRaises(ValueError):
            scoring.composite({}, {'speed': 50})

    def test_k5_quality_direction(self):
        self.assertEqual(scoring.quality_line(0, 'lower', .2), 100)
        self.assertEqual(scoring.quality_line(.3, 'lower', .2), 0)
        self.assertEqual(scoring.quality_line(.45, 'higher', .9), 50)
        self.assertIsNone(scoring.quality_line(None, 'lower', .2))
        self.assertEqual(scoring.quality([{'code': 'a', 'score': 50, 'weight': 1}, {'code': 'b', 'score': None, 'weight': 3}]), (50, ['b']))
