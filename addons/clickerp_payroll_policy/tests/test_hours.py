from datetime import datetime

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..lib import hours as H


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestHours(BaseCase):
    def test_government_tiers(self):
        cases = [('workday', 5, 1, 1.5), ('workday', 5, 3, 5.5), ('rest', 5, 8, 16), ('rest', 5, 9, 19), ('rest', 5, 11, 27), ('rest', 6, 7, 14), ('rest', 6, 8, 17), ('rest', 6, 10, 25)]
        for kind, days, hours, expected in cases:
            self.assertAlmostEqual(H.weighted_hours(hours, H.government_tiers(kind, days)), expected, msg=f'{kind} {days} hari, {hours} jam')
        self.assertAlmostEqual(H.weighted_hours(7, H.government_tiers('holiday', 6, True)), 17)     # 5×2 + 1×3 + 1×4

    def test_second_request_of_the_day_continues_the_tiers(self):
        tiers = H.government_tiers('workday')
        self.assertAlmostEqual(H.weighted_hours(1, tiers) + H.weighted_hours(2, tiers, offset=1), H.weighted_hours(3, tiers))

    def test_own_tiers_and_rounding(self):
        tiers = H.tiers_from_starts([(2, 2.0), (0, 1.0)])
        self.assertAlmostEqual(H.weighted_hours(3, tiers), 4.0)
        self.assertEqual(H.round_down(1 + 50 / 60, 30), 1.5)
        self.assertEqual(H.round_down(2.0, 30), 2.0)
        self.assertEqual(H.clock(8 + 20 / 60), '08.20')

    def test_split_attendance_is_one_presence(self):
        at = lambda h, m=0: datetime(2025, 6, 2, h, m)
        merged = H.union([(at(16), at(18)), (at(8), at(16))])
        self.assertEqual(merged, [(at(8), at(18))])
        self.assertAlmostEqual(H.overlap_hours(merged, at(17), at(20)), 1.0)
