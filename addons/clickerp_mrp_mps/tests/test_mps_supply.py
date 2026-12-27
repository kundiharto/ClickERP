import json
from datetime import datetime, time, timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_mps')
class TestMpsSupply(TransactionCase):
    """Pasokan yang sudah dibuat dihitung sekali, dan transfer yang lewat tanggal tetap dihitung."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Line = env['clickerp.mps.line']
        cls.wh = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        manufacture = cls.wh.manufacture_pull_id.route_id
        manufacture.product_selectable = True
        cls.made = env['product.product'].create({'name': 'Paket Uji', 'type': 'consu', 'is_storable': True, 'route_ids': [(6, 0, manufacture.ids)]})
        cls.part = env['product.product'].create({'name': 'Isi Paket', 'type': 'consu', 'is_storable': True})
        env['mrp.bom'].create({'product_tmpl_id': cls.made.product_tmpl_id.id, 'bom_line_ids': [(0, 0, {'product_id': cls.part.id, 'product_qty': 2})]})
        cls.today = fields.Date.context_today(cls.Line)
        cls.line = cls.Line.create({'product_id': cls.made.id, 'warehouse_id': cls.wh.id, 'safety_stock': 5})
        cls.starts = [p['start'] for p in cls.Line.mps_get_data(cls.today, 6, 'week')['periods']]
        cls.customer = env.ref('stock.stock_location_customers')
        cls.vendors = env.ref('stock.stock_location_suppliers')

    def _rows(self, line=None, date_from=None, period='week', count=6):
        data = self.Line.mps_get_data(date_from or self.today, count, period)
        return next(l for l in data['lines'] if l['id'] == (line or self.line).id)['rows']

    def _replenish(self, line=None, start=None):
        rows = [r for r in self.Line.mps_preview([(line or self.line).id], self.today, 6, 'week')['rows'] if not start or r['start'] == start]
        return self.env['clickerp.mps.run'].browse(self.Line.mps_execute(rows, self.today, 6, 'week')['id'])

    def _move(self, qty, day, incoming=False, product=None):
        stock = self.wh.lot_stock_id
        move = self.env['stock.move'].create({
            'product_id': (product or self.made).id, 'product_uom_qty': qty, 'uom_id': (product or self.made).uom_id.id, 'description_picking': 'x',
            'location_id': (self.vendors if incoming else stock).id, 'location_dest_id': (stock if incoming else self.customer).id,
            'date': datetime.combine(day, time(5, 0))})
        move._action_confirm()
        move.date = datetime.combine(day, time(5, 0))
        return move

    def _bought(self, safety=5):
        if 'purchase.order' not in self.env or 'buy_pull_id' not in self.wh._fields:
            self.skipTest('Pembelian belum terpasang')
        buy = self.wh.buy_pull_id.route_id
        buy.product_selectable = True
        vendor = self.env['res.partner'].create({'name': 'Pemasok Paket'})
        product = self.env['product.product'].create({
            'name': 'Barang Beli', 'type': 'consu', 'is_storable': True, 'route_ids': [(6, 0, buy.ids)], 'seller_ids': [(0, 0, {'partner_id': vendor.id, 'price': 10})]})
        return self.Line.create({'product_id': product.id, 'warehouse_id': self.wh.id, 'safety_stock': safety}), vendor

    def _receive(self, order):
        order.picking_ids.move_ids.write({'picked': True})
        for move in order.picking_ids.move_ids:
            move.quantity = move.product_uom_qty
        order.picking_ids.button_validate()

    # ------------------------------------------------------------------ dihitung sekali
    def test_forecast_raised_after_production_order(self):
        self.line.mps_set(self.starts[2], 'forecast_qty', 20)
        self.assertEqual(sum(r['remaining'] for r in self._rows()), 25)
        self._replenish()
        rows = self._rows()
        self.assertEqual((sum(r['remaining'] for r in rows), rows[2]['end_inv'], sum(r['done'] for r in rows)), (0, 5, 25))
        self.line.mps_set(self.starts[2], 'forecast_qty', 35)
        rows = self._rows()
        self.assertEqual(rows[2]['remaining'], 15, 'seluruh tambahan kebutuhan diusulkan')
        self.assertEqual(rows[2]['end_inv'], 5, 'stok akhir memakai pasokan yang benar-benar ada')
        self._replenish()
        self.assertEqual(sum(self.env['mrp.production'].search([('product_id', '=', self.made.id)]).mapped('product_qty')), 40)
        self.assertEqual(sum(r['remaining'] for r in self._rows()), 0)

    def test_forecast_raised_at_every_purchase_step(self):
        line, _vendor = self._bought()
        line.mps_set(self.starts[1], 'forecast_qty', 20)
        self._replenish(line)
        order = self.env['purchase.order.line'].search([('product_id', '=', line.product_id.id)]).order_id
        need = lambda: sum(r['remaining'] for r in self._rows(line))
        self.assertEqual((order.state, need()), ('draft', 0))
        line.mps_set(self.starts[1], 'forecast_qty', 35)
        self.assertEqual(need(), 15, 'permintaan masih draf')
        order.write({'state': 'sent'})
        self.assertEqual(need(), 15, 'permintaan sudah dikirim')
        order.button_confirm()
        self.assertEqual(need(), 15, 'order sudah dikonfirmasi')
        self._receive(order)
        self.assertEqual(line.product_id.qty_available, 25)
        self.assertEqual(need(), 15, 'barang sudah diterima')
        line.mps_set(self.starts[1], 'forecast_qty', 10)
        self.assertEqual(need(), 0, 'ramalan turun')

    def test_cancelled_document_is_needed_again(self):
        line, _vendor = self._bought()
        line.mps_set(self.starts[1], 'forecast_qty', 20)
        first = self._rows(line)
        self._replenish(line)
        order = self.env['purchase.order.line'].search([('product_id', '=', line.product_id.id)]).order_id
        order.button_cancel()   # dibatalkan dari dokumennya, bukan dari Riwayat Replenish
        rows = self._rows(line)
        self.assertEqual([r['remaining'] for r in rows], [r['remaining'] for r in first])
        self.assertEqual(sum(r['done'] for r in rows), 0)

    def test_late_supplier_is_not_ordered_twice(self):
        """Pemasok mundur seminggu: kekurangannya terlihat, tetapi barangnya tidak dipesan lagi."""
        line, _vendor = self._bought(safety=0)
        line.mps_set(self.starts[1], 'forecast_qty', 20)
        self._replenish(line)
        order = self.env['purchase.order.line'].search([('product_id', '=', line.product_id.id)]).order_id
        order.button_confirm()
        order.picking_ids.move_ids.date = datetime.combine(fields.Date.to_date(self.starts[3]), time(5, 0))
        rows = self._rows(line)
        self.assertEqual([r['remaining'] for r in rows], [0] * 6)
        self.assertEqual([r['end_inv'] for r in rows], [0, -20, -20, 0, 0, 0])
        self.assertTrue(rows[1]['short'])
        line.mps_set(self.starts[2], 'forecast_qty', 7)
        self.assertEqual([r['remaining'] for r in self._rows(line)], [0, 0, 7, 0, 0, 0], 'kebutuhan baru tetap diusulkan')

    def test_manual_total_counts_what_was_made(self):
        self.line.safety_stock = 0
        self.line.mps_set(self.starts[1], 'replenish_qty', 10)
        self._replenish()
        self.line.mps_set(self.starts[1], 'replenish_qty', 16)
        row = self._rows()[1]
        self.assertEqual((row['to_replenish'], row['done'], row['remaining'], row['end_inv']), (16, 10, 6, 16))
        self.line.mps_set(self.starts[1], 'replenish_qty', 4)
        row = self._rows()[1]
        self.assertEqual((row['remaining'], row['end_inv']), (0, 10), 'yang sudah dibuat tidak hilang dari stok akhir')

    def test_partial_receipt_and_changed_quantity(self):
        line, _vendor = self._bought(safety=0)
        line.mps_set(self.starts[1], 'forecast_qty', 20)
        self._replenish(line)
        order_line = self.env['purchase.order.line'].search([('product_id', '=', line.product_id.id)])
        order_line.product_qty = 12   # pemasok hanya sanggup 12
        self.assertEqual(sum(r['remaining'] for r in self._rows(line)), 8)
        order_line.order_id.button_confirm()
        self.assertEqual(sum(r['remaining'] for r in self._rows(line)), 8)

    # ------------------------------------------------------------------ lewat tanggal
    def test_overdue_transfers_count_in_current_period(self):
        self.line.safety_stock = 0
        past = self.today - timedelta(days=20)
        self._move(8, past)
        self._move(3, past, incoming=True)
        row = self._rows()[0]
        self.assertEqual((row['actual'], row['supply'], row['late_actual'], row['late_supply'], row['remaining']), (8, 3, 8, 3, 5))
        self.assertEqual([(r['late_actual'], r['late_supply']) for r in self._rows()[1:]], [(0, 0)] * 5)
        for period in ('day', 'month'):
            self.assertEqual(self._rows(period=period)[0]['actual'], 8, period)

    def test_overdue_when_view_is_shifted(self):
        self.line.safety_stock = 0
        self._move(8, self.today - timedelta(days=20))
        back = self._rows(date_from=self.today - timedelta(days=14))
        self.assertEqual([r['actual'] for r in back], [0, 0, 8, 0, 0, 0], 'tetap di minggu berjalan')
        ahead = self._rows(date_from=self.today + timedelta(days=14))
        self.assertEqual((ahead[0]['actual'], ahead[0]['start_inv']), (0, -8), 'terbawa ke stok awal')

    def test_view_ahead_carries_scheduled_transfers(self):
        self.line.safety_stock = 0
        self._move(10, self.today + timedelta(days=7), incoming=True)
        self._move(4, self.today + timedelta(days=7))
        self.assertEqual(self._rows(date_from=self.today + timedelta(days=21))[0]['start_inv'], 6)

    def test_end_stock_matches_core_forecast(self):
        self.line.safety_stock = 0
        self.env['stock.quant']._update_available_quantity(self.made, self.wh.lot_stock_id, 30)
        self._move(8, self.today - timedelta(days=20))
        self._move(5, self.today + timedelta(days=8), incoming=True)
        self._move(9, self.today + timedelta(days=15))
        self.assertEqual(self._rows()[-1]['end_inv'], self.made.with_context(warehouse_id=self.wh.id).virtual_available)

    def test_open_overdue_list(self):
        late = self._move(8, self.today - timedelta(days=20))
        self._move(2, self.today + timedelta(days=8))
        action = json.loads(json.dumps(self.line.mps_open_overdue(False)))   # dikirim ke peramban
        self.assertEqual(self.env['stock.move'].search(action['domain']), late)
        arch = self.env['stock.move'].get_view(action['views'][0][0], 'list')['arch']
        self.assertIn('name="date"', arch, 'tanggalnya terlihat di daftar')

    def test_two_step_receipt_counts_once(self):
        line, _vendor = self._bought(safety=0)
        self.wh.reception_steps = 'two_steps'
        line.mps_set(self.starts[1], 'forecast_qty', 20)
        self._replenish(line)
        order = self.env['purchase.order.line'].search([('product_id', '=', line.product_id.id)]).order_id
        order.button_confirm()
        self.assertEqual(sum(r['remaining'] for r in self._rows(line)), 0, 'dalam perjalanan')
        self._receive(order)
        rows = self._rows(line)
        self.assertEqual((sum(r['remaining'] for r in rows), rows[-1]['end_inv']), (0, 0), 'di area penerimaan')

    def test_preview_mentions_goods_already_on_the_way(self):
        """Kurang minggu ini, tetapi barangnya sudah dipesan dan menyusul: disebutkan, dan tidak tercentang bila sudah menutup kekurangannya."""
        self.line.safety_stock = 0
        self._move(8, self.today)
        self._move(5, self.today + timedelta(days=8), incoming=True)
        row = self.Line.mps_preview([self.line.id], self.today, 6, 'week')['rows'][0]
        self.assertEqual((row['qty'], row['later'], row['pick']), (8, 5, True))
        self._move(4, self.today + timedelta(days=15), incoming=True)
        row = self.Line.mps_preview([self.line.id], self.today, 6, 'week')['rows'][0]
        self.assertEqual((row['qty'], row['later'], row['pick']), (8, 9, False))
