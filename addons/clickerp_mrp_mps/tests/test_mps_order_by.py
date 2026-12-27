import json
from datetime import timedelta

from odoo import fields
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_mps')
class TestMpsOrderBy(TransactionCase):
    """Pratinjau menyebut tanggal paling lambat memesan, dan mencentang yang tenggatnya jatuh di periode berjalan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Line = env['clickerp.mps.line']
        cls.wh = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        # Horizon perusahaan hanya mengatur kapan kebutuhan dilihat, bukan lamanya barang datang.
        env.company.write({'horizon_days': 365})
        cls.today = fields.Date.context_today(cls.Line)
        cls.starts = [fields.Date.to_date(p['start']) for p in cls.Line.mps_get_data(cls.today, 8, 'week')['periods']]
        cls.planner = new_test_user(env, login='perencana_tenggat', groups='mrp.group_mrp_user')

    def _line(self, route, needs, **product):
        route.product_selectable = True
        product = self.env['product.product'].create({'name': 'Barang Tenggat', 'type': 'consu', 'is_storable': True, 'route_ids': [(6, 0, route.ids)], **product})
        line = self.Line.create({'product_id': product.id, 'warehouse_id': self.wh.id})
        for i, start in enumerate(self.starts):
            line.mps_set(start, 'replenish_qty', needs.get(i, 0))
        return line

    def _bought(self, needs, *sellers):
        """`sellers`: (waktu kirim, jumlah minimum) per pemasok, berurutan."""
        if 'purchase.order' not in self.env or 'buy_pull_id' not in self.wh._fields:
            self.skipTest('Pembelian belum terpasang')
        partners = self.env['res.partner'].create([{'name': f'Pemasok {delay} hari'} for delay, _min in sellers])
        return self._line(self.wh.buy_pull_id.route_id, needs, seller_ids=[
            (0, 0, {'partner_id': partner.id, 'delay': delay, 'min_qty': min_qty, 'price': 10, 'sequence': i})
            for i, (partner, (delay, min_qty)) in enumerate(zip(partners, sellers))])

    def _preview(self, line, date_from=None, period='week'):
        rows = self.Line.with_user(self.planner).mps_preview([line.id], date_from or self.today, 8, period)['rows']
        return json.loads(json.dumps(rows))   # dikirim ke peramban

    def _days(self, row):
        """Selisih hari antara tanggal kebutuhan dan tanggal paling lambat memesan."""
        return (max(fields.Date.to_date(row['start']), self.today) - fields.Date.to_date(row['order_by'])).days

    # ------------------------------------------------------------------ tanggalnya
    def test_supplier_lead_time_is_counted_back(self):
        [row] = self._preview(self._bought({5: 4}, (21, 0)))
        self.assertEqual(fields.Date.to_date(row['order_by']), self.starts[5] - timedelta(days=21))
        self.assertEqual(row['late_days'], 0)

    def test_zero_lead_time_is_due_when_needed(self):
        rows = self._preview(self._bought({0: 4, 3: 4}, (0, 0)))
        self.assertEqual([self._days(r) for r in rows], [0, 0])
        self.assertEqual([r['late_days'] for r in rows], [0, 0], 'kebutuhan minggu ini belum terlambat bila barangnya datang hari itu juga')

    def test_past_deadline_is_flagged(self):
        [row] = self._preview(self._bought({0: 4}, (21, 0)))
        self.assertEqual((self._days(row), row['late_days']), (21, 21))

    def test_days_follow_the_supplier_that_will_be_used(self):
        line = self._bought({5: 4, 6: 50}, (30, 10), (7, 0))
        small, large = self._preview(line)
        self.assertEqual((small['vendor'], self._days(small)), ('Pemasok 7 hari', 7))
        self.assertEqual((large['vendor'], self._days(large)), ('Pemasok 30 hari', 30))

    def test_company_preparation_days_are_added(self):
        self.env.company.days_to_purchase = 3
        [row] = self._preview(self._bought({5: 4}, (7, 0)))
        self.assertEqual(self._days(row), 10)

    def test_production_uses_its_own_lead_time(self):
        line = self._line(self.wh.manufacture_pull_id.route_id, {5: 4})
        part = self.env['product.product'].create({'name': 'Bahan', 'type': 'consu', 'is_storable': True})
        self.env['mrp.bom'].create({
            'product_tmpl_id': line.product_id.product_tmpl_id.id, 'produce_delay': 5, 'days_to_prepare_mo': 4,
            'bom_line_ids': [(0, 0, {'product_id': part.id, 'product_qty': 1})]})
        [row] = self._preview(line)
        self.assertEqual((row['kind'], self._days(row)), ('make', 9))

    def test_no_date_when_it_cannot_be_made(self):
        [row] = self._preview(self._bought({2: 4}))
        self.assertTrue(row['problem'])
        self.assertEqual((row['order_by'], row['late_days'], row['pick']), (False, 0, False))

    # ------------------------------------------------------------------ yang tercentang
    def test_weeks_due_in_the_running_period_are_ticked(self):
        rows = self._preview(self._bought({1: 1, 3: 1, 4: 1, 5: 1}, (21, 0)))
        self.assertEqual([(self.starts.index(fields.Date.to_date(r['start'])), r['pick']) for r in rows],
                         [(1, True), (3, True), (4, False), (5, False)], 'tenggat minggu ke-4 baru jatuh minggu depan')

    def test_nearest_period_stays_ticked(self):
        rows = self._preview(self._bought({2: 1, 3: 1}, (0, 0)))
        self.assertEqual([r['pick'] for r in rows], [True, False])

    def test_ticks_follow_today_not_the_period_on_screen(self):
        rows = self._preview(self._bought({4: 1, 5: 1}, (21, 0)), date_from=self.starts[4])
        self.assertEqual([r['pick'] for r in rows], [True, False], 'melihat bulan depan tidak membuat tenggatnya maju')

    def test_goods_on_the_way_are_counted_once(self):
        """Kiriman menyusul 5 unit menutup kekurangan minggu pertama, tidak sekaligus kekurangan minggu berikutnya."""
        line = self._bought({0: 5, 1: 5}, (30, 0))
        move = self.env['stock.move'].create({
            'product_id': line.product_id.id, 'product_uom_qty': 5, 'uom_id': line.uom_id.id, 'description_picking': 'x',
            'location_id': self.env.ref('stock.stock_location_suppliers').id, 'location_dest_id': self.wh.lot_stock_id.id})
        move._action_confirm()
        move.date = fields.Datetime.to_datetime(self.starts[3]) + timedelta(hours=5)
        self.assertEqual([(r['qty'], r['later'], r['pick']) for r in self._preview(line)], [(5, 5, False), (5, 5, True)])
