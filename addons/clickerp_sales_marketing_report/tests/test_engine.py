from datetime import date, datetime

from odoo import Command
from odoo.tests import tagged

from ..lib.periods import Period
from .common import JUNE, SalesReportCommon


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestEngine(SalesReportCommon):

    def test_01_empty_company(self):
        report = self.build()
        self.check(report['metrics'], so_value=0, net_sales=0, cash_collected=0, win_rate=None, gm_pct=None, avg_so=None, retention_rate=None, churn_risk_count=None)
        self.assertEqual(report['metrics']['gm_pct']['state'], 'na')
        self.assertFalse(report['previous']['available'])
        self.assertEqual(report['tables']['reps'], [])

    def test_02_values_are_separate(self):
        order = self.sell(lines=[(self.tool, 2, 1000)])
        self.check(self.metrics(), so_value=2000, invoice_value=0, cash_collected=0, invoice_paid_value=0)
        invoice = self.bill(order)
        self.check(self.metrics(), so_value=2000, invoice_value=2000, net_sales=2000, cash_collected=0, ar_outstanding=2000)
        self.pay(invoice, amount=500)
        self.check(self.metrics(), cash_collected=500, invoice_paid_value=0, invoice_paid_count=0, ar_outstanding=1500)
        self.pay(invoice, day=date(2026, 7, 2))
        self.check(self.metrics(), cash_collected=500, invoice_paid_value=0, ar_outstanding=1500)
        self.check(self.metrics(period=Period('month', 2026, 7)), cash_collected=1500, invoice_paid_value=2000, invoice_paid_count=1, so_value=0, ar_outstanding=0)

    def test_03_tax_is_not_sales(self):
        tax = self.company_data['default_tax_sale']
        order = self.sell()
        order.sudo().order_line.tax_ids = [Command.set(tax.ids)]
        invoice = self.bill(order)
        self.assertGreater(invoice.amount_tax, 0)
        self.pay(invoice)
        self.check(self.metrics(), so_value=1000, net_sales=1000, invoice_paid_value=1000, cash_collected=invoice.amount_total)

    def test_04_withheld_tax_is_not_cash(self):
        invoice = self.bill(self.sell())
        self.pay(invoice, amount=980, payment_difference_handling='reconcile', writeoff_account_id=self.company_data['default_account_assets'].id, writeoff_label='PPh')
        self.assertIn(invoice.payment_state, ('paid', 'in_payment'))
        self.check(self.metrics(), cash_collected=980, invoice_paid_count=1, ar_outstanding=0)

    def test_05_credit_note_reduces_net_sales_only(self):
        invoice = self.bill(self.sell(lines=[(self.tool, 2, 1000)]))
        refund = self.env['account.move.reversal'].with_context(active_model='account.move', active_ids=invoice.ids).create({'journal_id': invoice.journal_id.id, 'date': date(2026, 6, 18)})
        note = self.env['account.move'].browse(refund.refund_moves()['res_id'])
        note.invoice_line_ids.quantity = 1
        note.invoice_date = date(2026, 6, 18)
        note.action_post()
        (invoice | note).line_ids.filtered(lambda li: li.account_id.account_type == 'asset_receivable').reconcile()
        self.check(self.metrics(), invoice_value=2000, credit_note_value=1000, credit_note_count=1, net_sales=1000, invoice_count=1, ar_outstanding=1000, cash_collected=0)

    def test_06_fully_credited_invoice_is_not_paid(self):
        invoice = self.bill(self.sell())
        wizard = self.env['account.move.reversal'].with_context(active_model='account.move', active_ids=invoice.ids).create({'journal_id': invoice.journal_id.id, 'date': date(2026, 6, 18)})
        note = self.env['account.move'].browse(wizard.refund_moves()['res_id'])
        note.invoice_date = date(2026, 6, 18)
        note.action_post()
        self.assertEqual(invoice.amount_residual, 0, 'nota kredit melunasi fakturnya tanpa uang masuk')
        self.check(self.metrics(), net_sales=0, invoice_paid_count=0, new_active_customers=0, ar_outstanding=0)

    def test_07_foreign_currency_uses_order_rate(self):
        currency = self.env['res.currency'].create({'name': 'UJI', 'symbol': 'U', 'rounding': 0.01, 'rate_ids': [Command.create({'name': '2026-01-01', 'rate': 0.5, 'company_id': self.company.id})]})
        pricelist = self.env['product.pricelist'].create({'name': 'Uji Valas', 'currency_id': currency.id, 'company_id': self.company.id})
        order = self.sell(pricelist_id=pricelist.id)
        self.assertEqual(order.currency_id, currency)
        self.check(self.metrics(), so_value=1000 / order.currency_rate)

    def test_08_revisions_count_once(self):
        order = self.quote(lines=[(self.tool, 1, 1000)])
        order.sudo().action_quote_revise()
        order.sudo().order_line.price_unit = 900
        order.sudo().action_quotation_sent()
        self.assertEqual(len(order.version_ids), 2)
        self.check(self.metrics(), sq_count=1, sq_value=900)

    def test_09_draft_is_not_a_quote(self):
        self.quote(sent=False)
        self.check(self.metrics(), sq_count=0, so_count=0)

    def test_10_jakarta_midnight(self):
        order = self.sell()
        self.stamp(order, date_order=datetime(2026, 6, 30, 16, 59))
        self.check(self.metrics(), so_count=1)
        self.stamp(order, date_order=datetime(2026, 6, 30, 17, 0))
        self.check(self.metrics(), so_count=0)
        self.check(self.metrics(period=Period('month', 2026, 7)), so_count=1)

    def test_11_cancelled_order_leaves_sales(self):
        order = self.sell()
        order.sudo()._action_cancel()
        self.assertTrue(order.cancelled_at)
        self.stamp(order, cancelled_at=datetime(2026, 6, 25, 3))
        self.check(self.metrics(), so_value=0, so_cancel_count=1, so_cancel_value=1000, lost_count=0, won_count=0)
        order.sudo().action_draft()
        self.assertFalse(order.cancelled_at)

    def test_12_state_times_cannot_be_forged(self):
        order = self.sell()
        before = order.first_confirmed_at
        order.with_user(self.ani).write({'first_confirmed_at': datetime(2020, 1, 1), 'client_order_ref': 'PO-1'})
        self.assertEqual((order.first_confirmed_at, order.client_order_ref), (before, 'PO-1'))
        self.assertFalse(order.copy().first_confirmed_at)

    # ------------------------------------------------------------------ laba dan HPP
    def test_20_cost_from_order_is_an_estimate(self):
        self.bill(self.sell(lines=[(self.tool, 2, 1000)]))
        report = self.build()
        self.check(report['metrics'], gross_profit=800, gm_pct=0.4)
        self.assertEqual(report['metrics']['gm_pct']['state'], 'estimate')
        self.assertEqual([r['key'] for r in report['tables']['cogs_sources']], ['order'])

    def test_21_delivered_value_beats_estimate(self):
        order = self.sell(lines=[(self.tool, 2, 1000)])
        self.deliver(order)
        self.stamp(order.picking_ids.move_ids, value=1100)
        self.bill(order)
        report = self.build()
        self.check(report['metrics'], gross_profit=900, gm_pct=0.45)
        self.assertEqual((report['metrics']['gm_pct']['state'], [r['key'] for r in report['tables']['cogs_sources']]), ('ok', ['stock']))

    def test_22_linked_purchase_is_used_for_services(self):
        order = self.sell(lines=[(self.calibration, 1, 200)])
        vendor = self.env['res.partner'].create({'name': 'Lab Uji'})
        purchase = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [Command.create({'product_id': self.calibration.id, 'name': 'x', 'product_qty': 1, 'price_unit': 150, 'tax_ids': False, 'sale_line_id': order.order_line.id})]})
        purchase.button_confirm()
        self.bill(order)
        report = self.build()
        self.check(report['metrics'], gross_profit=50)
        self.assertEqual([r['key'] for r in report['tables']['cogs_sources']], ['purchase'])

    def test_23_unknown_cost_is_left_out_not_zero(self):
        free = self.make_item('Tanpa Modal Uji', 500)
        self.bill(self.sell(lines=[(self.tool, 1, 1000), (free, 1, 500)]))
        report = self.build()
        self.check(report['metrics'], gross_profit=400, gm_pct=0.4, net_sales=1500)
        self.assertIn('belum punya HPP', report['metrics']['gm_pct']['note'])

    def test_24_ratios_are_sums_not_averages(self):
        self.bill(self.sell(lines=[(self.tool, 1, 1000)]))
        self.bill(self.sell(user=self.budi, lines=[(self.tool, 9, 700)]))
        # 400/1000 dan 900/6300: rata-rata persentasenya 27%, tetapi yang benar 1300/7300.
        self.check(self.metrics(), gm_pct=round(1300 / 7300, 6))

    # ------------------------------------------------------------------ diskon
    def test_30_discounts(self):
        self.sell(lines=[(self.tool, 1, 1000, 10), (self.cable, 1, 100)])
        self.sell(lines=[(self.tool, 1, 1000)])
        self.check(self.metrics(), so_value=2000, discount_total=100, discount_rate=round(100 / 2100, 6), discount_avg=100, override_count=0, override_rate=0)

    def test_31_approved_price_requests(self):
        order = self.sell()
        self.sell()
        for state in ('approved', 'rejected', 'direct'):
            request = self.price_request(order)
            self.stamp(request, state=state)
        self.check(self.metrics(), override_count=1, override_rate=0.5)

    # ------------------------------------------------------------------ tim, sales, dan atribusi
    def test_40_scopes_add_up(self):
        self.full(lines=[(self.tool, 1, 1000)])
        self.full(user=self.budi, lines=[(self.tool, 3, 1000)], partner=self.pabrik)
        self.check(self.metrics(), so_value=4000, net_sales=4000, cash_collected=4000)
        self.check(self.metrics('team', self.north.id), so_value=1000, net_sales=1000, cash_collected=1000)
        self.check(self.metrics('user', self.budi.id), so_value=3000, net_sales=3000, top_1_rep_share=None)
        report = self.build()
        self.assertEqual([(r['name'], r['so_value']) for r in report['tables']['reps']], [(self.budi.name, '3000'), (self.ani.name, '1000')])
        self.assertEqual({r['name'] for r in report['tables']['teams']}, {self.north.name, self.south.name})

    def test_41_new_salesperson_appears_by_itself(self):
        newcomer = self.person('citra_uji', 'sales_team.group_sale_salesman')
        self.assertNotIn(newcomer.name, [r['name'] for r in self.build()['tables']['reps']])
        self.sell(user=newcomer)
        self.assertIn(newcomer.name, [r['name'] for r in self.build()['tables']['reps']])
        newcomer.sudo().active = False
        self.assertIn(newcomer.name, [r['name'] for r in self.build()['tables']['reps']], 'riwayat orang nonaktif tetap ada')

    def test_42_handover_does_not_move_history(self):
        order = self.sell()
        order.sudo().user_id = self.budi
        history = self.env['clickerp.ownership.history'].sudo().search([('res_model', '=', 'sale.order'), ('res_id', '=', order.id)])
        self.assertTrue(history)
        self.check(self.metrics('user', self.ani.id), so_value=1000, sq_count=1)
        self.check(self.metrics('user', self.budi.id), so_value=0, sq_count=0)

    def test_43_documents_without_salesperson_keep_the_total(self):
        order = self.sell()
        order.sudo().user_id = False
        self.env['clickerp.ownership.history'].sudo().search([('res_id', '=', order.id)])
        self.stamp(order, user_id=None)
        self.env.cr.execute("DELETE FROM clickerp_ownership_history WHERE res_model = 'sale.order' AND res_id = %s", [order.id])
        report = self.build()
        self.assertEqual([(r['name'], r['id'], r['so_value']) for r in report['tables']['reps']], [('Tanpa sales', False, '1000')])

    def test_44_other_company_stays_out(self):
        other = self.env['res.company'].create({'name': 'PT Lain Uji'})
        self.sell()
        order = self.env['sale.order'].sudo().with_company(other).create({'partner_id': self.toko.id, 'company_id': other.id})
        self.stamp(order, state='sale', date_order=datetime(2026, 6, 10), amount_untaxed=9999)
        self.check(self.metrics(), so_value=1000, so_count=1)

    # ------------------------------------------------------------------ pengiriman dan relasi satu-ke-banyak
    def test_50_partial_deliveries_and_invoices_do_not_double(self):
        order = self.sell(lines=[(self.tool, 4, 1000)])
        self.deliver(order, qty=1)
        self.deliver(order, day=date(2026, 6, 14))
        first = self.bill(order)
        self.pay(first, amount=1000)
        self.pay(first, amount=3000, day=date(2026, 6, 22))
        report = self.build()
        self.check(report['metrics'], sq_count=1, so_count=1, so_value=4000, do_count=2, do_value=4000, invoice_count=1, invoice_paid_count=1, cash_collected=4000, won_count=1)
        self.assertEqual([r['count'] for r in report['tables']['cohort_funnel']], ['1'] * 5)

    def test_51_one_invoice_for_two_orders(self):
        orders = self.sell() | self.sell(lines=[(self.tool, 2, 1000)])
        invoice = orders.sudo()._create_invoices()
        self.assertEqual(len(invoice), 1)
        invoice.write({'invoice_date': date(2026, 6, 15), 'date': date(2026, 6, 15)})
        invoice.action_post()
        self.pay(invoice)
        report = self.build()
        self.check(report['metrics'], so_count=2, invoice_count=1, invoice_value=3000, invoice_paid_count=1, invoice_paid_value=3000)
        self.assertEqual(report['tables']['cohort_funnel'][-1]['count'], '2')

    def test_52_returns(self):
        order = self.sell(lines=[(self.tool, 2, 1000)])
        picking = self.deliver(order)
        back = picking._create_return()
        back.move_ids.write({'product_uom_qty': 1, 'to_refund': True})
        back.action_assign()
        back.move_ids.write({'quantity': 1, 'picked': True})
        back.button_validate()
        self.stamp(back, date_done=datetime(2026, 6, 20, 3))
        self.check(self.metrics(), do_count=1, do_value=2000, return_count=1, return_value=1000)

    # ------------------------------------------------------------------ dokumen pembentuk
    def test_60_documents_explain_the_number(self):
        self.full()
        self.full(user=self.budi, partner=self.pabrik)
        payload, docs = self.env['clickerp.sales.report.builder']._build(self.company, JUNE, 'org')
        for key in ('so_value', 'net_sales', 'cash_collected', 'invoice_paid_value', 'gross_profit', 'sq_value'):
            self.assertEqual(sum(row[2] for row in docs[key][1]), self.value(payload['metrics'], key), key)
        self.assertEqual(len(docs['so_count'][1]), 2)

    def test_61_runs_without_ai(self):
        keys = self.env['ir.config_parameter'].sudo().search([('key', 'ilike', 'api_key')])
        keys.unlink()
        self.full()
        self.check(self.metrics(), so_value=1000)
