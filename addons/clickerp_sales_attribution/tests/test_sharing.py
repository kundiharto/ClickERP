import random
from datetime import datetime, timedelta

from odoo.tests import BaseCase, tagged

from ..lib import sharing

START = datetime(2026, 6, 1)


@tagged('post_install', '-at_install')
class TestSharing(BaseCase):

    def test_missing_evidence_goes_to_the_closer(self):
        self.assertEqual(sharing.percents([(1, 25, 1), (2, 10, 1)], 1), {2: 10, 1: 90})
        self.assertEqual(sharing.percents([(1, 30, 1), (2, 10, 1)], 1, spread=True), {2: 25, 1: 75})
        self.assertEqual(sharing.percents([], 7), {7: 100})

    def test_tiny_parts_follow_the_closer(self):
        self.assertEqual(sharing.percents([(2, 4, 1), (3, 20, 1)], 1, least=5), {3: 20, 1: 80})

    def test_closer_without_any_part(self):
        self.assertEqual(sharing.percents([(2, 60, 1), (3, 40, 1)], 1), {2: 60, 3: 40})

    def test_always_a_hundred(self):
        dice = random.Random(3)
        for _turn in range(2000):
            rows = [(dice.randint(1, 5), dice.choice((0, 5, 10, 15, 25)), dice.random()) for _n in range(dice.randint(0, 9))]
            out = sharing.percents(rows, 1, dice.random() > 0.5, dice.choice((0, 5, 10)))
            self.assertEqual(sum(out.values()), 100)
            self.assertGreater(min(out.values()), 0)

    def test_blend_of_two_orders(self):
        self.assertEqual(sharing.blend([(300, {1: 60, 2: 40}), (100, {1: 100})]), {1: 70, 2: 30})
        self.assertEqual(sum(sharing.blend([(1, {1: 33, 2: 67}), (1, {3: 100}), (1, {1: 50, 3: 50})]).values()), 100)
        self.assertEqual(sharing.blend([]), {})

    def test_time_held(self):
        day = lambda n: START + timedelta(days=n)
        self.assertEqual(sharing.held([], START, day(10), 1), {1: 1.0})
        self.assertEqual(sharing.held([(day(8), 1, 2)], START, day(10), 2), {1: .8, 2: .2})
        self.assertEqual(sharing.held([(day(8), 1, 2), (day(30), 2, 3)], START, day(10), 3), {1: .8, 2: .2})
        self.assertEqual(sharing.held([(day(2), False, 2)], START, day(10), 2), {2: 1.0})
