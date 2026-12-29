from datetime import datetime, timedelta

from odoo.tests import BaseCase, tagged

from ..lib import replay

START = datetime(2026, 11, 2, 2, 0)
ACTIVE = {1, 2, 3, 4, 9}
CURVE = [(50, 100), (90, 30), (100, 0)]


@tagged('post_install', '-at_install')
class TestReplay(BaseCase):

    def _asks(self, count, **more):
        return [{'id': n, 'at': START + timedelta(hours=n), 'day': (START + timedelta(hours=n)).date(), 'end': START + timedelta(hours=n + 10), 'partner': 1000 + n, 'case': n, 'find': [('partner', more.get('partner', 1000 + n))], 'actual': 1, 'project': None, 'owner': None, 'cost': 1.0, 'must': None, 'prefer': set(), 'refused': set(), **more}
                for n in range(count)]

    def _people(self, *ids, **more):
        return {who: {'full': 100, 'performance': 1.0, 'boost': 1.5, 'away': [], 'daily': 0, **more.get(f'p{who}', {})} for who in ids}

    def test_one_person_took_all_of_them(self):
        out = replay.run(self._asks(30), [], self._people(1, 2, 3), ACTIVE, CURVE)
        self.assertEqual([out['rows'][who]['proposed'] for who in (1, 2, 3)], [10, 10, 10])
        self.assertEqual([out['rows'][who]['actual'] for who in (1, 2, 3)], [30, 0, 0])
        self.assertGreater(out['rows'][1]['load_actual'], out['rows'][1]['load_proposed'])
        self.assertEqual((out['split'], out['kept'], out['nobody']), (30, 0, 0))

    def test_owned_customers_are_not_divided(self):
        out = replay.run(self._asks(6, owner=2, actual=2), [], self._people(1, 2), ACTIVE, CURVE)
        self.assertEqual((out['kept'], out['split']), (6, 0))

    def test_a_customer_stays_with_whoever_is_serving(self):
        out = replay.run(self._asks(6, partner=5), [], self._people(1, 2, 3), ACTIVE, CURVE)
        self.assertEqual((out['split'], out['kept']), (1, 5))

    def test_people_who_are_full_away_or_at_their_limit(self):
        full = [(START - timedelta(days=1), None, 2, -1 - n, []) for n in range(100)]
        away = {'away': [(START, START + timedelta(days=30))]}
        out = replay.run(self._asks(8), full, self._people(1, 2, 3, 4, p3=away, p4={'daily': 2}), ACTIVE, CURVE)
        self.assertEqual([out['rows'][who]['proposed'] for who in (2, 3, 4)], [0, 0, 2])
        self.assertEqual(out['rows'][1]['proposed'], 6)
        self.assertEqual(out['rows'][2]['peak_proposed'], 100)

    def test_nobody_left_is_counted(self):
        out = replay.run(self._asks(4, must={9}), [], self._people(1, 2), ACTIVE, CURVE)
        self.assertEqual((out['nobody'], out['split']), (4, 4))
        self.assertEqual(sum(row['proposed'] for row in out['rows'].values()), 0)

    def test_nothing_to_replay(self):
        self.assertEqual(replay.run([], [], self._people(1), ACTIVE, CURVE)['rows'][1]['load_actual'], 0.0)

    def test_those_outside_the_list_are_still_counted(self):
        out = replay.run(self._asks(6, actual=9), [], self._people(1, 2), ACTIVE, CURVE)
        self.assertEqual((out['outside'], out['split'], out['rows'][1]['actual']), ({9: 6}, 6, 0))

    def test_an_older_opportunity_stays_with_its_seller(self):
        """Peluangnya sudah dikerjakan sejak kemarin: tidak dibagi, dan tidak dihitung dua kali sebagai beban."""
        older = [(START - timedelta(days=1), None, 2, 7, [])]
        out = replay.run(self._asks(3, case=7), older, self._people(1, 2, p2={'full': 1}), ACTIVE, CURVE)
        self.assertEqual((out['kept'], out['split'], out['rows'][2]['peak_proposed']), (3, 0, 100))

    def test_someone_who_left_cannot_keep_a_customer(self):
        out = replay.run(self._asks(2, owner=8), [], self._people(1, 2), ACTIVE, CURVE)
        self.assertEqual((out['kept'], out['split']), (0, 2))
