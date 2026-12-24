from datetime import date, datetime
from decimal import Decimal as Dec

from odoo.tests import TransactionCase, tagged

from ..lib import analytics, present, scoring
from ..lib.metrics import M, PRESETS
from ..lib.numbers import percent, ratio, rupiah, short_money
from ..lib.periods import Period, local_date
from ..models.export import safe


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestLib(TransactionCase):

    def test_01_day_and_month_follow_jakarta(self):
        self.assertEqual(local_date(datetime(2026, 5, 31, 17, 0)), date(2026, 6, 1), 'pukul 00.00 WIB sudah masuk Juni')
        self.assertEqual(local_date(datetime(2026, 5, 31, 16, 59)), date(2026, 5, 31))
        self.assertEqual(Period('month', 2026, 6).bounds_utc(), (datetime(2026, 5, 31, 17), datetime(2026, 6, 30, 17)))

    def test_02_periods(self):
        quarter = Period('quarter', 2026, 1)
        self.assertEqual((quarter.start, quarter.last_day, quarter.previous().label), (date(2026, 1, 1), date(2026, 3, 31), 'Kuartal 4 2025'))
        self.assertEqual(Period('year', 2026).last_year().label, 'Tahun 2025')
        part = Period('month', 2026, 6).cut(20)
        self.assertEqual((part.last_day, part.label), (date(2026, 6, 20), '1–20 Jun 2026'))
        for wrong in (('month', 2026, 13), ('week', 2026, 1), ('quarter', 2026, 0.5), ('month', 1, 1)):
            with self.assertRaises(ValueError):
                Period(*wrong)

    def test_03_numbers_are_exact(self):
        self.assertEqual(sum([Dec('0.1')] * 3), Dec('0.3'))
        self.assertIsNone(ratio(5, 0), 'pembagian nol bukan nol, melainkan tidak tersedia')
        self.assertEqual((rupiah('1234567.5'), rupiah(-2000), short_money(1_500_000_000), percent('0.1234')), ('Rp 1.234.568', '-Rp 2.000', 'Rp 1,5 M', '12,3%'))

    def test_04_presets_are_complete(self):
        for lines in PRESETS.values():
            self.assertEqual(sum(w for _k, w in lines), 100)
            self.assertTrue(all(M[k].target for k, _w in lines))

    def test_05_attainment_rules(self):
        reach = scoring.attainment
        self.assertEqual(reach(50, 100), Dec('0.5'))
        self.assertEqual(reach(500, 100), Dec('1.2'), 'dibatasi 120%')
        self.assertEqual(reach(-10, 100), 0)
        self.assertIsNone(reach(10, 0), 'target nol tidak dinilai')
        self.assertEqual(reach(5, 10, higher=False), 1)
        self.assertEqual(reach(20, 10, higher=False), Dec('0.5'))
        self.assertEqual((reach(0, 0, higher=False), reach(3, 0, higher=False)), (1, 0))

    def test_06_missing_metrics_are_not_zero(self):
        lines = [{'key': 'a', 'weight': 60, 'attainment': Dec('0.5')}, {'key': 'b', 'weight': 40, 'attainment': None}]
        self.assertEqual(scoring.weighted(lines), {'score': Dec('0.5'), 'coverage': Dec('0.6'), 'status': 'partial'})
        lines[0]['weight'], lines[1]['weight'] = 50, 50
        self.assertEqual(scoring.weighted(lines)['status'], 'withheld')
        self.assertIsNone(scoring.weighted(lines)['score'])
        self.assertEqual(scoring.weighted([])['status'], 'no_target')

    def test_07_cohort_ignores_immature_quotes(self):
        today = date(2026, 7, 20)
        items = [(date(2026, 6, 1), date(2026, 6, 10)), (date(2026, 6, 1), date(2026, 7, 15)), (date(2026, 6, 1), None), (date(2026, 7, 10), date(2026, 7, 11))]
        row = analytics.cohort(items, today, 30)
        self.assertEqual((row['won'], row['mature'], row['immature']), (1, 3, 1), 'SQ 10 Juli belum matang walau sudah menjadi SO')

    def test_08_cycle_needs_three_dates(self):
        today = date(2026, 6, 30)
        self.assertIsNone(analytics.cycle([date(2026, 1, 1), date(2026, 2, 1), date(2026, 2, 1)], today, Dec('1.5'))['risk'])
        dates = [date(2026, 1, 1), date(2026, 1, 31), date(2026, 3, 2)]
        self.assertEqual(analytics.cycle(dates, date(2026, 4, 1), Dec('1.5'))['risk'], 'ok')
        self.assertEqual(analytics.cycle(dates, date(2026, 4, 20), Dec('1.5'))['risk'], 'watch')
        self.assertEqual(analytics.cycle(dates, date(2026, 6, 30), Dec('1.5'))['risk'], 'high')

    def test_09_buckets(self):
        cut = date(2026, 6, 30)
        days = {date(2026, 6, 30): 'current', date(2026, 6, 29): 'd1_30', date(2026, 5, 31): 'd1_30', date(2026, 5, 30): 'd31_60', date(2026, 4, 1): 'd61_90', date(2026, 3, 31): 'd90_plus'}
        for due, bucket in days.items():
            self.assertEqual(analytics.bucket(due, cut), bucket, due)

    def test_10_change_text(self):
        self.assertEqual(present.change('so_value', '150', '100'), (1, '50,0%'))
        self.assertEqual(present.change('win_rate', '0.4', '0.5'), (-1, '10,0 poin'))
        self.assertIsNone(present.change('so_value', '150', '0'))
        self.assertIsNone(present.change('so_value', None, '1'))

    def test_11_formula_text_is_neutralised(self):
        for bad in ('=1+1', '+62812', '-5', '@SUM(A1)', '\t=1', '\r=1', ' =1'):
            self.assertTrue(safe(bad).startswith("'"), bad)
        self.assertEqual((safe('PT Aman = Baik'), safe(None)), ('PT Aman = Baik', ''))
