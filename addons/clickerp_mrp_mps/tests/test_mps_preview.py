from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_mps')
class TestMpsPreview(TransactionCase):
    """Replenish Semua: ditinjau dulu, dibuat persis yang dicentang, dan bisa dibatalkan sekelompok."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Line = env['clickerp.mps.line']
        cls.Line.search([]).active = False       # hanya jadwal buatan uji ini yang dihitung
        cls.wh = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        manufacture = cls.wh.manufacture_pull_id.route_id
        manufacture.product_selectable = True
        cls.made = env['product.product'].create({'name': 'Dibuat', 'type': 'consu', 'is_storable': True, 'route_ids': [(6, 0, manufacture.ids)]})
        part = env['product.product'].create({'name': 'Bahan', 'type': 'consu', 'is_storable': True})
        env['mrp.bom'].create({'product_tmpl_id': cls.made.product_tmpl_id.id, 'bom_line_ids': [(0, 0, {'product_id': part.id, 'product_qty': 1})]})
        cls.lost = env['product.product'].create({'name': 'Tanpa Rute', 'type': 'consu', 'is_storable': True, 'route_ids': [(5, 0)]})
        cls.today = fields.Date.context_today(cls.Line)
        cls.line = cls.Line.create({'product_id': cls.made.id, 'warehouse_id': cls.wh.id})
        cls.periods = [p['start'] for p in cls.Line.mps_get_data(cls.today, 4, 'week')['periods']]
        cls.line.mps_set(cls.periods[1], 'replenish_qty', 5)
        cls.line.mps_set(cls.periods[2], 'replenish_qty', 7)
        for start in (cls.periods[0], cls.periods[3]):
            cls.line.mps_set(start, 'replenish_qty', 0)
        cls.planner = new_test_user(env, login='perencana_mps', groups='mrp.group_mrp_user')

    def _preview(self, **kw):
        return self.Line.with_user(self.planner).mps_preview(None, self.today, 4, 'week', **kw)['rows']

    def _orders(self, product=None):
        return self.env['mrp.production'].search([('product_id', '=', (product or self.made).id)])

    def _execute(self, rows, user=None):
        return self.Line.with_user(user or self.planner).mps_execute(rows, self.today, 4, 'week')

    def test_preview_creates_nothing_and_picks_nearest(self):
        rows = self._preview()
        self.assertEqual([(r['start'], r['qty'], r['kind'], r['pick']) for r in rows],
                         [(self.periods[1], 5, 'make', True), (self.periods[2], 7, 'make', False)])
        self.assertFalse(self._orders())
        self.assertFalse(self.env['clickerp.mps.run'].search([('user_id', '=', self.planner.id)]))
        self.assertFalse(any(self.line.forecast_ids.mapped('done_qty')))

    def test_only_ticked_rows_created_in_one_group(self):
        result = self._execute([r for r in self._preview() if r['pick']])
        order = self._orders()
        self.assertEqual(order.product_qty, 5)
        self.assertEqual(order.origin, result['name'])
        run = self.env['clickerp.mps.run'].browse(result['id'])
        self.assertEqual((run.user_id, run.line_ids.qty, run.line_ids.document_names), (self.planner, 5, order.name))
        self.assertEqual([(r['start'], r['pick']) for r in self._preview()], [(self.periods[2], True)])

    def test_second_click_creates_nothing(self):
        rows = self._preview()
        self._execute(rows)
        self.assertEqual(sum(self._orders().mapped('product_qty')), 12)
        with self.assertRaisesRegex(UserError, 'sudah berubah'):
            self._execute(rows)
        with self.assertRaises(UserError):
            self._execute([rows[0], rows[0]])
        self.assertEqual(sum(self._orders().mapped('product_qty')), 12)

    def test_changed_number_must_be_reviewed_again(self):
        rows = self._preview()
        self.line.mps_set(self.periods[1], 'replenish_qty', 50)
        with self.assertRaisesRegex(UserError, 'sudah berubah'):
            self._execute(rows)
        self.assertFalse(self._orders())

    def test_missing_route_is_shown_and_not_ticked(self):
        lost = self.Line.create({'product_id': self.lost.id, 'warehouse_id': self.wh.id})
        lost.mps_set(self.periods[0], 'replenish_qty', 3)
        rows = self._preview()
        row = next(r for r in rows if r['line_id'] == lost.id)
        self.assertTrue(row['problem'])
        self.assertFalse(row['pick'])
        self.assertTrue(next(r for r in rows if r['start'] == self.periods[1])['pick'], 'periode terdekat yang bisa dibuat')
        with self.assertRaises(UserError):
            self._execute([row])
        self.assertFalse(lost.forecast_ids.done_qty, 'yang gagal dibuat tidak ditandai sudah dibuat')

    def test_cancel_group_returns_quantity(self):
        result = self._execute(self._preview())
        run = self.env['clickerp.mps.run'].browse(result['id'])
        started, waiting = self._orders().sorted('product_qty')
        started.qty_producing = 5
        started._set_qty_producing()
        self.assertTrue(run.can_cancel)
        run.with_user(self.planner).action_cancel_open()
        self.assertEqual(waiting.state, 'cancel')
        self.assertNotEqual(started.state, 'cancel', 'yang sudah berjalan tidak diubah')
        self.assertEqual([(r['start'], r['qty']) for r in self._preview()], [(self.periods[2], 7)])
        other = new_test_user(self.env, login='perencana_lain', groups='mrp.group_mrp_user')
        with self.assertRaises(UserError):
            run.line_ids.filtered(lambda l: l.state == 'done').with_user(other).action_cancel()

    def test_purchase_vendor_and_cancel(self):
        if 'purchase.order' not in self.env or 'buy_pull_id' not in self.wh._fields:
            self.skipTest('Pembelian belum terpasang')
        buy = self.wh.buy_pull_id.route_id
        buy.product_selectable = True
        bought = self.env['product.product'].create({'name': 'Dibeli', 'type': 'consu', 'is_storable': True, 'route_ids': [(6, 0, buy.ids)]})
        line = self.Line.create({'product_id': bought.id, 'warehouse_id': self.wh.id})
        line.mps_set(self.periods[0], 'replenish_qty', 4)
        row = next(r for r in self._preview() if r['line_id'] == line.id)
        self.assertEqual((row['kind'], row['vendor'], row['problem']), ('buy', '', 'Belum ada pemasok pada produknya.'))
        vendor = self.env['res.partner'].create({'name': 'Pemasok MPS'})
        bought.seller_ids = [(0, 0, {'partner_id': vendor.id, 'price': 10})]
        row = next(r for r in self._preview() if r['line_id'] == line.id)
        self.assertEqual((row['vendor'], row['problem'], row['pick']), ('Pemasok MPS', '', True))
        run = self.env['clickerp.mps.run'].browse(self._execute([row])['id'])
        po = self.env['purchase.order'].search([('partner_id', '=', vendor.id)])
        self.assertEqual(po.order_line.product_qty, 4)
        self.assertIn(run.name, po.origin)
        # baris yang sama ditambah kebutuhan lain: pembatalan hanya mengurangi bagiannya
        po.order_line.product_qty = 10
        run.with_user(self.planner).action_cancel_open()
        self.assertEqual(po.order_line.product_qty, 6)
        self.assertEqual(line.forecast_ids.done_qty, 0)
