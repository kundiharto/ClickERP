import random

from odoo.tests import BaseCase, tagged

from ..lib import queue


@tagged('post_install', '-at_install')
class TestQueue(BaseCase):

    def _deal(self, weights, rounds, least=0.0, most=1.0, credits=None):
        credits, last, count, portion = dict(credits or {}), {}, dict.fromkeys(weights, 0), queue.shares(weights, least, most)
        for turn in range(rounds):
            winner, after = queue.choose(credits, portion, last, turn)
            credits.update(after)
            last[winner] = f'{turn:06d}'
            count[winner] += 1
        return count, credits

    def test_equal_people_take_turns(self):
        """Skenario 3: empat orang setara. Tiap empat giliran masing-masing dapat satu, dan tidak ada pemenang tetap."""
        count, credits = self._deal(dict.fromkeys((7, 3, 11, 5), 1.0), 40)
        self.assertEqual(set(count.values()), {10})
        self.assertAlmostEqual(sum(credits.values()), 0)
        firsts = {queue.choose({}, queue.shares(dict.fromkeys((7, 3, 11, 5), 1.0)), {}, seed)[0] for seed in range(60)}
        self.assertEqual(firsts, {3, 5, 7, 11}, 'Yang pertama tidak ditentukan nomor di database')

    def test_it_can_be_repeated(self):
        weights = {1: 1.2, 2: 0.7, 3: 0.9}
        self.assertEqual(self._deal(weights, 50), self._deal(weights, 50))

    def test_small_numbers_follow_the_shares(self):
        """Pada jumlah berapa pun, selisih dengan bagiannya paling banyak satu dua prospek."""
        weights = {1: 5.0, 2: 3.0, 3: 2.0}
        for rounds in (5, 10, 13, 27, 100):
            count, _credits = self._deal(weights, rounds)
            for who, weight in weights.items():
                self.assertLess(abs(count[who] - rounds * weight / 10), 1.5)

    def test_shares_respect_both_limits(self):
        portion = queue.shares({1: 100.0, 2: 10.0, 3: 10.0, 4: 0.1}, 0.05, 0.35)
        self.assertAlmostEqual(portion[1], 0.35)
        self.assertGreaterEqual(portion[4], 0.05 - 1e-9)
        self.assertAlmostEqual(sum(portion.values()), 1)

    def test_shares_always_add_up(self):
        dice = random.Random(20)
        for _turn in range(3000):
            weights = {who: dice.choice((0.001, 0.1, 1, 5, 80)) * dice.random() + 1e-6 for who in range(dice.randint(1, 12))}
            least, most = dice.choice((0, 0.02, 0.05, 0.2)), dice.choice((0.25, 0.35, 0.6, 1))
            portion = queue.shares(weights, least, most)
            self.assertEqual(set(portion), set(weights))
            self.assertAlmostEqual(sum(portion.values()), 1, 6)
            self.assertGreaterEqual(min(portion.values()), min(least, 1 / len(weights)) - 1e-6)
            self.assertLessEqual(max(portion.values()), max(most, 1 / len(weights)) + 1e-6)

    def test_nobody_and_one(self):
        self.assertEqual(queue.shares({}), {})
        self.assertEqual(queue.shares({1: 0.0}), {})
        self.assertEqual(queue.choose({}, {}, {}, 1), (None, {}))
        self.assertEqual(queue.shares({1: 0.3}, 0.05, 0.35), {1: 1.0})

    def test_a_big_one_costs_two_turns(self):
        portion = queue.shares({1: 1.0, 2: 1.0})
        winner, credits = queue.choose({}, portion, {}, 1, 2.0)
        other = 3 - winner
        self.assertEqual((credits[winner], credits[other]), (-1.0, 1.0))
        second, credits = queue.choose(credits, portion, {winner: '1'}, 2)
        third, credits = queue.choose(credits, portion, {winner: '1', other: '2'}, 3)
        self.assertEqual((second, third), (other, other))

    def test_performance_moves_but_never_removes(self):
        self.assertEqual(queue.push(None, 90, 3), 1.0)
        self.assertEqual(queue.push(90, 90, 3), 1.0)
        self.assertEqual(queue.push(0, 90, 3), 0.5)
        self.assertEqual(queue.push(10, 90, 0), 1.0)
        self.assertEqual(queue.push(100, 20, 6), 1.5)
        self.assertGreater(queue.push(94, 90, 3), 1.1)

    def test_doubtful_scores_are_pulled_to_the_middle(self):
        self.assertEqual(queue.trusted(100, 80, 'high'), 100)
        self.assertEqual(queue.trusted(100, 80, 'low'), 90)
        self.assertEqual(queue.trusted(60, 80, 'low'), 70)
        self.assertEqual(queue.trusted(None, 80, 'high'), 80)
        self.assertIsNone(queue.trusted(None, None, False))
