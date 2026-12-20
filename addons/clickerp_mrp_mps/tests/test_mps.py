from datetime import datetime, time, timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_mps')
class TestMps(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.wh = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        cls.fin = env['product.product'].create({'name': 'MPS Jadi', 'type': 'consu', 'is_storable': True})
        cls.comp = env['product.product'].create({'name': 'MPS Bahan', 'type': 'consu', 'is_storable': True})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.fin.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.comp.id, 'product_qty': 3})]})
        manufacture = cls.wh.manufacture_pull_id.route_id
        manufacture.product_selectable = True
        cls.fin.route_ids = [(6, 0, manufacture.ids)]
        cls.l_fin = env['clickerp.mps.line'].create({'product_id': cls.fin.id, 'warehouse_id': cls.wh.id, 'safety_stock': 5})
        cls.l_comp = env['clickerp.mps.line'].create({'product_id': cls.comp.id, 'warehouse_id': cls.wh.id})
        cls.today = fields.Date.context_today(env['clickerp.mps.line'])

    def _data(self, count=4, period='week'):
        data = self.env['clickerp.mps.line'].mps_get_data(self.today, count, period)
        return {l['id']: l for l in data['lines']}, data

    def test_01_suggestion_uses_forecast_and_safety_stock(self):
        lines, data = self._data()
        first = data['periods'][0]['start']
        self.l_fin.mps_set(first, 'forecast_qty', 20)
        lines, _ = self._data()
        row = lines[self.l_fin.id]['rows'][0]
        self.assertEqual(row['demand'], 20)
        self.assertEqual(row['suggested'], 25)       # 20 + stok pengaman 5 - stok awal 0
        self.assertEqual(row['to_replenish'], 25)
        self.assertEqual(row['end_inv'], 5)
        self.assertFalse(row['short'])

    def test_02_indirect_demand_from_bom(self):
        lines, data = self._data()
        self.l_fin.mps_set(data['periods'][0]['start'], 'forecast_qty', 10)
        lines, _ = self._data()
        comp_row = lines[self.l_comp.id]['rows'][0]
        self.assertEqual(comp_row['indirect'], (10 + 5) * 3)   # replenish 15 x 3 komponen
        self.assertEqual(lines[self.l_comp.id]['level'], 1)
        self.assertEqual(lines[self.l_fin.id]['level'], 0)

    def test_03_manual_override_min_max(self):
        self.l_fin.write({'min_replenish': 50, 'max_replenish': 60})
        lines, data = self._data()
        start = data['periods'][0]['start']
        self.l_fin.mps_set(start, 'forecast_qty', 10)
        row = self._data()[0][self.l_fin.id]['rows'][0]
        self.assertEqual(row['suggested'], 50)         # dibulatkan naik ke minimum
        self.l_fin.mps_set(start, 'replenish_qty', 7)
        row = self._data()[0][self.l_fin.id]['rows'][0]
        self.assertEqual(row['to_replenish'], 7)
        self.assertEqual(row['manual'], 7)
        self.l_fin.mps_clear_manual(start)
        row = self._data()[0][self.l_fin.id]['rows'][0]
        self.assertIsNone(row['manual'])

    def test_04_actual_outgoing_demand(self):
        customer = self.env.ref('stock.stock_location_customers')
        move = self.env['stock.move'].create({
            'product_id': self.fin.id, 'product_uom_qty': 8, 'uom_id': self.fin.uom_id.id,
            'location_id': self.wh.lot_stock_id.id, 'location_dest_id': customer.id,
            'date': datetime.combine(self.today, time(12, 0)), 'description_picking': 'x'})   # tengah hari: tidak lompat periode di sekitar tengah malam UTC
        move._action_confirm()
        row = self._data()[0][self.l_fin.id]['rows'][0]
        self.assertEqual(row['actual'], 8)
        self.assertEqual(row['demand'], 8)

    def test_05_replenish_creates_mo_and_marks_done(self):
        lines, data = self._data()
        start = data['periods'][0]['start']
        self.l_fin.mps_set(start, 'forecast_qty', 10)
        n = self.env['clickerp.mps.line'].mps_replenish([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(n, 1)
        mo = self.env['mrp.production'].search([('product_id', '=', self.fin.id), ('origin', 'like', 'MPS')])
        self.assertEqual(sum(mo.mapped('product_qty')), 15)
        row = self._data()[0][self.l_fin.id]['rows'][0]
        self.assertEqual(row['done'], 15)
        self.assertEqual(row['remaining'], 0)
        # replenish kedua tidak menggandakan
        n = self.env['clickerp.mps.line'].mps_replenish([self.l_fin.id], self.today, 4, 'week')
        self.assertEqual(n, 0)

    def test_06_periods_month_and_day(self):
        _, data = self._data(3, 'month')
        self.assertEqual(len(data['periods']), 3)
        self.assertTrue(data['periods'][0]['start'].endswith('-01'))
        _, data = self._data(5, 'day')
        self.assertEqual(data['periods'][0]['start'], self.today.isoformat())
