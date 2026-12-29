from datetime import datetime, time, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_mps import TestMps as Base


@tagged('post_install', '-at_install', 'clickerp_mrp_mps')
class TestMpsForecast(Base):
    """Usulan peramalan cocok dengan hitungan tangan dan tidak menimpa angka orang."""

    # Tes induk tidak diulang di sini.
    test_01_suggestion_uses_forecast_and_safety_stock = test_02_indirect_demand_from_bom = test_03_manual_override_min_max = None
    test_04_actual_outgoing_demand = test_05_replenish_creates_mo_and_marks_done = test_06_periods_month_and_day = None

    def setUp(self):
        super().setUp()
        self.Line = self.env['clickerp.mps.line'].with_context(tz='Asia/Jakarta')
        self.today = fields.Date.context_today(self.Line)     # hari yang sama dengan yang dipakai hitungannya, juga pukul 00.00 sampai 07.00 WIB
        self.monday = self.today - timedelta(days=self.today.weekday())
        self.customer = self.env.ref('stock.stock_location_customers')

    def _deliver(self, qty, day, back=False, product=None):
        inside, outside = self.wh.lot_stock_id, self.customer
        product = product or self.fin
        move = self.env['stock.move'].create({
            'product_id': product.id, 'product_uom_qty': qty, 'uom_id': product.uom_id.id,
            'location_id': (outside if back else inside).id, 'location_dest_id': (inside if back else outside).id})
        move._action_confirm()
        move.quantity = qty
        move.picked = True
        move._action_done()
        move.date = datetime.combine(day, time(5, 0))
        return move

    def _week(self, back):
        return self.monday - timedelta(days=7 * back - 2)

    def _row(self, **kw):
        rows = self.Line.mps_forecast_preview(self.today, 4, 'week', **kw)['rows']
        return next(r for r in rows if r['line_id'] == self.l_fin.id)

    def _shown(self):
        data = self.Line.mps_get_data(self.today, 4, 'week')
        return [(r['forecast'], r['source']) for r in next(l for l in data['lines'] if l['id'] == self.l_fin.id)['rows']]

    def test_average_matches_hand_calculation(self):
        for back, qty in ((4, 10), (3, 6), (1, 8)):
            self._deliver(qty, self._week(back))
        self._deliver(2, self._week(1), back=True)
        self._deliver(50, self._week(9))                    # di luar rentang yang diminta
        row = self._row(history=4)
        self.assertEqual((row['sold'], row['periods'], row['average']), (22, 4, 5.5))
        result = self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week', 4)
        self.assertEqual(result, {'products': 1, 'cells': 4})
        shown = self._shown()
        self.assertEqual(sum(qty for qty, _source in shown), 22, 'pembulatan tidak mengubah jumlahnya')
        self.assertTrue(all(qty in (5, 6) and source == 'average' for qty, source in shown))

    def test_new_product_is_divided_by_its_own_age(self):
        self._deliver(12, self._week(3))
        row = self._row(history=12)
        self.assertEqual((row['periods'], row['average']), (3, 4))

    def test_running_period_leaves_out_what_was_sent(self):
        self._deliver(10, self._week(1))
        self._deliver(4, self.monday)
        self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week', 1)
        self.assertEqual([qty for qty, _source in self._shown()], [6, 10, 10, 10])

    def test_typed_numbers_stay(self):
        self._deliver(10, self._week(1))
        starts = [p['start'] for p in self.Line.mps_get_data(self.today, 4, 'week')['periods']]
        self.l_fin.mps_set(starts[1], 'forecast_qty', 33)
        self.l_fin.mps_set(starts[2], 'forecast_qty', 0)        # nol yang diketik juga keputusan orang
        self.env['clickerp.mps.forecast'].create({'line_id': self.l_fin.id, 'date': starts[3], 'forecast_qty': 7})      # dari sebelum asalnya dicatat
        self.assertEqual((self._row()['fill'], self._row()['kept']), (1, 3))
        self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(self._shown(), [(10, 'average'), (33, 'manual'), (0, 'manual'), (7, 'manual')])
        self.l_fin.mps_set(starts[1], 'forecast_qty', None)
        self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(self._shown()[1], (10, 'average'))
        self.Line.mps_forecast_clear([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(self._shown(), [(0, ''), (0, ''), (0, 'manual'), (7, 'manual')])

    def test_filling_again_does_not_add_up(self):
        self._deliver(8, self._week(1))
        for _twice in range(2):
            self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(sum(qty for qty, _source in self._shown()), 32)
        self.Line.mps_forecast_fill([self.l_fin.id], self.today, 60, 'day', 28)
        days = self.Line.mps_get_data(self.today, 28, 'day')['lines']
        per_day = next(l for l in days if l['id'] == self.l_fin.id)['rows']
        self.assertAlmostEqual(sum(r['forecast'] for r in per_day), 8 / self._used_days() * 28, delta=1)

    def _used_days(self):
        return min(28, (self.today - self._week(1)).days)

    def test_replenish_numbers_survive(self):
        self._deliver(8, self._week(1))
        start = self.Line.mps_get_data(self.today, 4, 'week')['periods'][1]['start']
        self.l_fin.mps_set(start, 'replenish_qty', 3)
        self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week')
        self.Line.mps_forecast_clear([self.l_fin.id], self.today, 4, 'week')
        record = self.l_fin.forecast_ids.filtered(lambda r: r.date.isoformat() == start)
        self.assertEqual((record.replenish_set, record.replenish_qty, record.forecast_qty), (True, 3, 0))

    def test_nothing_sold_and_bad_input(self):
        row = self._row()
        self.assertTrue(row['problem'])
        self.assertFalse(row['pick'])
        self.assertEqual(self.Line.mps_forecast_fill([self.l_fin.id], self.today, 4, 'week'), {'products': 0, 'cells': 0})
        for bad in (-1, 61, 'x'):
            with self.assertRaises(UserError):
                self._row(history=bad)
        with self.assertRaises(UserError):
            self.Line.mps_forecast_fill([], self.today, 4, 'week')
