from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_tools import run_tool


@tagged('post_install', '-at_install', 'clickerp_ai_native')
class TestForecast(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env['res.partner'])
        cls.F = cls.env['clickerp.forecast']
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)

    def _inv(self, partner, amount, due_days, move_type='out_invoice', invoice_days_ago=0):
        m = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': partner.id, 'invoice_date': self.today - timedelta(days=invoice_days_ago),
            'invoice_date_due': self.today + timedelta(days=due_days),
            'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _pay(self, inv, day):
        wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create(
            {'payment_date': day, 'amount': inv.amount_total, 'journal_id': self.bank.id})
        return wiz._create_payments()

    def test_01_series_follows_growth(self):
        customer = self.env['res.partner'].create({'name': 'Pelanggan Tren'})
        product = self.env['product.product'].create({'name': 'Barang Tren', 'type': 'consu', 'list_price': 1000})
        month = self.today.replace(day=1)
        for i in range(8):
            month = (month - timedelta(days=1)).replace(day=1)
            so = self.env['sale.order'].create({'partner_id': customer.id, 'date_order': fields.Datetime.to_datetime(month + timedelta(days=3)),
                                                'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 10 + (7 - i) * 5, 'price_unit': 1000, 'tax_ids': [(5,)]})]})
        res = self.F.series('sale.order', 'date_order', 'amount_total', [('partner_id', '=', customer.id)], 'month', 3)
        self.assertEqual(len(res['forecast']), 3)
        self.assertGreater(res['forecast'][0]['nilai'], res['history'][-1]['nilai'])
        self.assertIn(res['method'], ('tren_linear', 'tren+musiman', 'nilai_terakhir'))

    def test_02_series_validates_input(self):
        from odoo.addons.clickerp_ai.models.ai_tools import ToolError
        with self.assertRaises(ToolError):
            self.F.series('sale.order', 'name', 'amount_total')
        with self.assertRaises(ToolError):
            self.F.series('ir.config_parameter', 'create_date')
        with self.assertRaises(ToolError):
            self.F.series('sale.order', 'date_order', 'partner_id')

    def test_03_payment_profile_learns_delay(self):
        if not self.bank:
            self.skipTest('Tidak ada jurnal bank')
        customer = self.env['res.partner'].create({'name': 'Pelanggan Telat'})
        for _ in range(3):
            inv = self._inv(customer, 500000, -45, invoice_days_ago=60)
            self._pay(inv, self.today - timedelta(days=25))
        profiles, _default = self.F.payment_profiles([customer.id])
        prof = profiles[customer.id]
        self.assertEqual(prof['n'], 3)
        self.assertEqual(prof['median'], 20)

    def test_04_cashflow_uses_due_dates_and_profile(self):
        if not self.bank:
            self.skipTest('Tidak ada jurnal bank')
        before = self.F.cashflow(8)
        customer = self.env['res.partner'].create({'name': 'Pelanggan Arus'})
        vendor = self.env['res.partner'].create({'name': 'Vendor Arus'})
        self._inv(customer, 1000000, 10)
        self._inv(vendor, 400000, 3, 'in_invoice')
        after = self.F.cashflow(8)
        d_in = sum(b['masuk'] for b in after['mingguan']) - sum(b['masuk'] for b in before['mingguan'])
        d_out = sum(b['keluar'] for b in after['mingguan']) - sum(b['keluar'] for b in before['mingguan'])
        self.assertAlmostEqual(d_in, 1000000, delta=1)
        self.assertAlmostEqual(d_out, 400000, delta=1)
        self.assertEqual(len(after['mingguan']), 8)
        self.assertEqual(after['mingguan'][0]['keluar'] - before['mingguan'][0]['keluar'], 400000)  # jatuh tempo hari ke-3 → minggu 0

    def test_05_stock_cover_flags_risk(self):
        wh = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        product = self.env['product.product'].create({'name': 'Barang Cover', 'is_storable': True, 'type': 'consu'})
        self.env['stock.quant']._update_available_quantity(product, wh.lot_stock_id, 100)
        picking = self.env['stock.picking'].create({
            'picking_type_id': wh.out_type_id.id, 'location_id': wh.lot_stock_id.id,
            'location_dest_id': self.env.ref('stock.stock_location_customers').id,
            'move_ids': [(0, 0, {'product_id': product.id, 'product_uom_qty': 70, 'location_id': wh.lot_stock_id.id,
                                 'location_dest_id': self.env.ref('stock.stock_location_customers').id})]})
        picking.action_confirm()
        picking.action_assign()
        picking.move_ids.quantity = 70
        picking.button_validate()
        picking.move_ids.date = fields.Datetime.now() - timedelta(days=14)
        rows = self.F.stock_cover(100, lead_days=90)
        mine = [r for r in rows if r['product_id'] == product.id]
        self.assertTrue(mine)
        self.assertTrue(mine[0]['berisiko'])
        self.assertGreater(mine[0]['saran_pesan'], 0)

    def test_05b_stock_cover_reads_all_products_together(self):
        """Jumlah kueri tidak ikut tumbuh bersama jumlah produk: rekapan ini dibuka setiap hari."""
        wh = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        customers = self.env.ref('stock.stock_location_customers')

        def sold(count):
            products = self.env['product.product'].create([{'name': f'Barang Banyak {i}', 'is_storable': True, 'type': 'consu'} for i in range(count)])
            for product in products:
                self.env['stock.quant']._update_available_quantity(product, wh.lot_stock_id, 10)
            moves = self.env['stock.move'].create([{'product_id': p.id, 'product_uom_qty': 5, 'location_id': wh.lot_stock_id.id, 'location_dest_id': customers.id} for p in products])
            moves._action_confirm()
            moves.quantity = 5
            moves.picked = True
            moves._action_done()

        def queries():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.F.stock_cover(5)
            return self.env.cr.sql_log_count - before
        sold(3)
        queries()   # pengisian cache pendaftaran pertama tidak dihitung
        few = queries()
        sold(40)
        self.assertLess(queries() - few, 40, 'tambahan 40 produk tidak boleh menambah satu kueri per produk')

    def test_06_ai_tools_registered_and_respect_access(self):
        conv = self.env['clickerp.ai.conversation'].create({})
        for tool, args in (('forecast_cashflow', {}), ('stock_cover', {}), ('payment_profile', {}),
                           ('forecast_series', {'model': 'sale.order', 'date_field': 'date_order', 'measure': 'amount_total'}),
                           ('list_anomalies', {})):
            text, err = run_tool(self.env, conv, tool, args)
            self.assertFalse(err, f'{tool}: {text}')
        plain = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Tanpa Akses', 'login': 'noacc_an', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        text, err = run_tool(self.env(user=plain), conv.with_user(plain), 'list_anomalies', {})
        self.assertTrue(err)

    def test_07_insight_rules_run(self):
        self.env['clickerp.insight']._refresh_for(self.env.user)
        codes = set(self.env['clickerp.insight'].search([('user_id', '=', self.env.uid)]).mapped('code'))
        self.assertTrue(codes is not None)
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        registered = {r['code'] for r in RULES}
        for code in ('anomalies_open', 'cashflow_risk', 'stockout_risk', 'payment_risk', 'agent_plans_waiting',
                     'subs_exception', 'subs_churn_risk', 'address_needs_review', 'dedupe_pending'):
            self.assertIn(code, registered)

    def test_08_tanya_ai_actions_registered(self):
        self.env['clickerp.ai.ask']._register_ask_actions()
        model = self.env['ir.model']._get('sale.order')
        action = self.env['ir.actions.server'].search([('binding_model_id', '=', model.id), ('name', '=', 'Tanya AI')])
        self.assertEqual(len(action), 1)
        so = self.env['sale.order'].create({'partner_id': self.env['res.partner'].create({'name': 'X'}).id})
        self.assertIn('sale.order', self.env['clickerp.ai.ask'].prompt_for(so))
        self.env['clickerp.ai.ask']._register_ask_actions()
        self.assertEqual(self.env['ir.actions.server'].search_count([('binding_model_id', '=', model.id), ('name', '=', 'Tanya AI')]), 1)
