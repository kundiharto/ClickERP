from datetime import date, datetime

from odoo.tests import tagged

from ..lib.numbers import D
from ..lib.periods import Period
from .common import SalesReportCommon

MARCH = Period('month', 2026, 3)


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestAnalytics(SalesReportCommon):

    # ------------------------------------------------------------------ pelanggan
    def test_01_new_means_no_paid_invoice_before(self):
        self.sell(date(2026, 5, 5))
        self.sell()
        self.check(self.metrics(), customers_new=1, customers_existing=0, customers_active=1, new_active_customers=0)

    def test_02_paid_history_makes_a_customer_existing(self):
        self.full(date(2026, 5, 5))
        self.sell(date(2026, 6, 10))
        self.sell(date(2026, 6, 20))
        self.full(partner=self.pabrik)
        self.check(self.metrics(), customers_new=1, customers_existing=1, customers_active=2, sq_new=1, sq_existing=2, sq_count=3, new_active_customers=1)
        self.check(self.metrics(period=Period('month', 2026, 5)), customers_new=1, new_active_customers=1)

    def test_03_paying_later_in_the_period_keeps_the_customer_new(self):
        self.full(date(2026, 6, 4))
        self.sell(date(2026, 6, 25))
        self.check(self.metrics(), customers_new=1, customers_existing=0, sq_new=1, sq_existing=1)

    def test_04_contacts_and_merged_duplicates_are_one_customer(self):
        contact = self.env['res.partner'].create({'name': 'Staf Pembelian Uji', 'parent_id': self.toko.id})
        twin = self.env['res.partner'].create({'name': 'Pelanggan 1 Uji', 'is_company': True})
        self.sell()
        self.sell(partner=contact)
        self.sell(partner=twin)
        self.check(self.metrics(), customers_active=2)
        self.stamp(twin, merged_into_id=self.toko.id)
        self.check(self.metrics(), customers_active=1, so_count=3)

    def test_05_growth_uses_unique_customers(self):
        self.sell(date(2026, 5, 5))
        self.sell(date(2026, 5, 6))
        self.sell()
        self.sell(partner=self.pabrik)
        self.check(self.metrics(), customer_growth=1)

    # ------------------------------------------------------------------ konversi
    def test_10_period_and_cohort_conversion_differ(self):
        self.sell(date(2026, 6, 2), quoted=date(2026, 5, 20))
        self.sell(date(2026, 6, 10), quoted=date(2026, 6, 1))
        self.sell(date(2026, 7, 15), quoted=date(2026, 6, 5))
        self.quote(date(2026, 6, 8))
        self.quote(date(2026, 6, 28))
        metrics = self.metrics()
        # Juni: 4 SQ, 2 SO. Cohort 30 hari: SQ 1, 5, dan 8 Juni matang; hanya SQ 1 Juni yang jadi SO dalam 30 hari.
        self.check(metrics, sq_count=4, so_count=2, period_conversion=0.5, cohort_30d=round(1 / 3, 6), cohort_60d=None)
        self.assertIn('1 SQ belum berumur 30 hari', metrics['cohort_30d']['note'])

    # ------------------------------------------------------------------ menang dan kalah
    def lead(self, **vals):
        return self.env['crm.lead'].create({'name': 'Peluang Uji', 'type': 'opportunity', 'partner_id': self.toko.id, 'user_id': self.ani.id, 'team_id': self.north.id, 'company_id': self.company.id, **vals})

    def test_20_deal_with_many_quotes_counts_once(self):
        lead = self.lead()
        self.quote(opportunity_id=lead.id)
        self.sell(opportunity_id=lead.id)
        self.check(self.metrics(), sq_count=2, won_count=1, lost_count=0, win_rate=1)

    def test_21_lost_reason_is_never_invented(self):
        reason = self.env['crm.lost.reason'].create({'name': 'Harga Uji'})
        lead = self.lead()
        self.quote(opportunity_id=lead.id, lines=[(self.tool, 1, 700)])
        lead.action_set_lost(lost_reason_id=reason.id)
        self.stamp(lead, date_closed=datetime(2026, 6, 20, 3))
        order = self.quote(lines=[(self.tool, 3, 1000)])
        order.sudo()._action_cancel()
        self.stamp(order, cancelled_at=datetime(2026, 6, 21, 3))
        self.sell()
        report = self.build()
        self.check(report['metrics'], won_count=1, lost_count=2, win_rate=round(1 / 3, 6), lost_value=3700)
        self.assertEqual({r['label']: r['count'] for r in report['tables']['lost_reasons']}, {'Harga Uji': '1', 'Tidak dicatat': '1'})
        self.assertEqual(report['tables']['competitors'], [])

    def test_22_open_and_unsent_quotes_are_not_lost(self):
        self.quote()
        draft = self.quote(sent=False)
        draft.sudo()._action_cancel()
        self.check(self.metrics(), won_count=0, lost_count=0, win_rate=None)

    def test_23_competitor_from_price_request(self):
        order = self.quote()
        request = self.price_request(order, competitor_ref='Toko Sebelah Uji')
        self.stamp(request, state='rejected')
        order.sudo()._action_cancel()
        self.stamp(order, cancelled_at=datetime(2026, 6, 21, 3))
        self.assertEqual([r['label'] for r in self.build()['tables']['competitors']], ['Toko Sebelah Uji'])

    def close_deal(self, record, **vals):
        """Lewat jendela Tutup Peluang, sama seperti yang dilakukan sales."""
        action = record.action_close_lost()
        wizard = self.env[action['res_model']].browse(action['res_id'])
        wizard.write({'lost_reason_id': self.env['crm.lost.reason'].create({'name': 'Harga Uji'}).id, **vals})
        wizard.action_lost_reason_apply()

    def test_24_closing_window_feeds_the_report_once(self):
        """Alasan dan pesaing tersimpan di penawaran dan peluangnya, dan pengajuan diskonnya menyebut pesaing yang sama: tetap dihitung satu."""
        lead = self.lead()
        order = self.quote(opportunity_id=lead.id, lines=[(self.tool, 1, 700)])
        self.stamp(self.price_request(order, competitor_ref='toko sebelah uji, 17 juta'), state='rejected')
        self.close_deal(order, competitor='Toko Sebelah Uji', competitor_price=650)
        self.stamp(lead, date_closed=datetime(2026, 6, 20, 3))
        self.stamp(order, cancelled_at=datetime(2026, 6, 20, 3))
        report = self.build()
        self.check(report['metrics'], lost_count=1, lost_value=700)
        self.assertEqual([(r['label'], r['count']) for r in report['tables']['lost_reasons']], [('Harga Uji', '1')])
        self.assertEqual([(r['label'], r['count'], r['value']) for r in report['tables']['competitors']], [('Toko Sebelah Uji', '1', '700')])

    def test_25_closed_quotation_without_opportunity(self):
        order = self.quote()
        self.close_deal(order, competitor='Toko Sebelah Uji')
        self.stamp(order, cancelled_at=datetime(2026, 6, 21, 3))
        tables = self.build()['tables']
        self.assertEqual(([r['label'] for r in tables['lost_reasons']], [r['label'] for r in tables['competitors']]), (['Harga Uji'], ['Toko Sebelah Uji']))

    def test_26_competitor_of_a_lost_quote_is_silent_while_the_deal_is_open(self):
        lead = self.lead()
        order = self.quote(opportunity_id=lead.id)
        self.quote(opportunity_id=lead.id)
        self.close_deal(order, competitor='Toko Sebelah Uji')
        self.assertEqual(lead.won_status, 'pending')
        report = self.build()
        self.check(report['metrics'], lost_count=0)
        self.assertEqual(report['tables']['competitors'], [])

    # ------------------------------------------------------------------ piutang
    def test_30_aging_uses_open_balance_at_the_cutoff(self):
        for day, due, amount in ((date(2026, 6, 25), date(2026, 7, 25), 100), (date(2026, 5, 1), date(2026, 6, 10), 200), (date(2026, 4, 1), date(2026, 5, 10), 300), (date(2026, 3, 1), date(2026, 4, 10), 400), (date(2026, 1, 1), date(2026, 2, 1), 500)):
            self.bill(self.sell(day, lines=[(self.tool, 1, amount)]), day, due=due)
        half = self.bill(self.sell(date(2026, 5, 2), lines=[(self.tool, 1, 1000)]), date(2026, 5, 2), due=date(2026, 6, 20))
        self.pay(half, date(2026, 6, 25), amount=600)
        self.pay(half, date(2026, 7, 5), amount=400)
        report = self.build()
        self.assertEqual({r['key']: r['amount'] for r in report['tables']['aging']}, {'current': '100', 'd1_30': '600', 'd31_60': '300', 'd61_90': '400', 'd90_plus': '500'})
        self.check(report['metrics'], ar_outstanding=1900, ar_overdue=1800, ar_overdue_share=round(1800 / 1900, 6))
        self.assertEqual(sum(D(r['amount']) for r in report['tables']['debtors']), 1900)
        self.check(self.metrics(period=Period('month', 2026, 7)), ar_outstanding=1500)

    # ------------------------------------------------------------------ retensi, risiko, konsentrasi
    def test_40_repeat_and_retention(self):
        self.bill(self.sell(date(2025, 3, 1)), date(2025, 3, 1))
        self.bill(self.sell(date(2025, 4, 1), partner=self.pabrik), date(2025, 4, 1))
        self.bill(self.sell(date(2026, 6, 10)), date(2026, 6, 10))
        self.check(self.metrics(), repeat_customers=1, repeat_rate=1, retention_rate=0.5)

    def test_41_churn_follows_own_cycle(self):
        for day in (date(2026, 1, 1), date(2026, 1, 31), date(2026, 3, 2)):
            self.bill(self.sell(day), day)
        report = self.build()
        self.check(report['metrics'], churn_risk_count=1)
        row = report['tables']['churn'][0]
        self.assertEqual((row['name'], row['cycle'], row['idle'], row['risk'], row['value']), (self.toko.name, '30', 120, 'high', '3000'))
        self.check(self.metrics(period=MARCH), churn_risk_count=0)

    def test_42_concentration(self):
        for user, partner, amount in ((self.ani, self.toko, 700), (self.budi, self.pabrik, 300)):
            self.bill(self.sell(user=user, partner=partner, lines=[(self.tool, 1, amount)]))
        self.check(self.metrics(), top_1_rep_share=0.7, top_3_rep_share=1, top_5_customer_share=1)

    # ------------------------------------------------------------------ cross-sell dan kepuasan
    def test_50_attach_needs_chosen_categories(self):
        self.sell(lines=[(self.tool, 1, 1000), (self.cable, 2, 100)])
        self.sell(lines=[(self.tool, 1, 1000), (self.calibration, 1, 200)])
        self.sell(lines=[(self.tool, 1, 1000)])
        self.sell(lines=[(self.cable, 1, 100)])
        metrics = self.metrics()
        self.check(metrics, lines_per_so=1.5, accessory_rate=None, cross_sell_rate=None)
        self.assertEqual(metrics['accessory_rate']['state'], 'unsupported')
        self.policy.write({'accessory_category_ids': [(6, 0, self.categ_acc.ids)], 'calibration_category_ids': [(6, 0, self.categ_cal.ids)]})
        self.check(self.metrics(), accessory_rate=round(1 / 3, 6), calibration_rate=round(1 / 3, 6), cross_sell_rate=round(2 / 3, 6))

    def test_51_satisfaction_counts_only_real_ratings(self):
        if 'clickerp.helpdesk.ticket' not in self.env:
            self.skipTest('Helpdesk tidak terpasang')
        self.check(self.metrics(), csat=None)
        Ticket = self.env['clickerp.helpdesk.ticket'].sudo()
        for score in ('5', '3', False):
            ticket = Ticket.create({'name': 'Tiket Uji', 'company_id': self.company.id, 'team_id': self.env['clickerp.helpdesk.team'].sudo().search([], limit=1).id})
            if score:
                ticket.write({'rating_score': score, 'rating_date': datetime(2026, 6, 9, 3)})
        self.stamp(Ticket.search([('name', '=', 'Tiket Uji')]), company_id=self.company.id)
        metrics = self.metrics()
        self.check(metrics, csat=4)
        self.assertEqual(metrics['csat']['n'], 2)
        self.assertEqual(self.metrics('user', self.ani.id)['csat']['state'], 'unsupported')

    # ------------------------------------------------------------------ pembanding dan antrean
    def test_60_running_period_compares_the_same_days(self):
        self.sell(date(2026, 6, 5))
        self.sell(date(2026, 6, 28))
        self.sell(date(2026, 7, 3))
        report = self.build(period=Period('month', 2026, 7))
        self.assertTrue(report['period']['running'])
        self.assertEqual((report['previous']['label'], report['previous']['values']['so_count']), ('1–20 Jun 2026', '1'))

    def test_61_queue_and_actions(self):
        late = self.quote()
        self.stamp(late, validity_date=date(2026, 6, 10))
        self.bill(self.sell(date(2026, 1, 5)), date(2026, 1, 5), due=date(2026, 2, 1))
        report = self.build()
        self.assertEqual({r['key']: r['count'] for r in report['tables']['queue']}['queue_expired'], '1')
        self.assertIn('ar_overdue', [a['metric'] for a in report['actions']])

    def test_62_trend_marks_missing_history(self):
        self.full()
        trend = self.build()['trend']
        self.assertEqual((len(trend), trend[-1]['label'], trend[-1]['net_sales'], trend[-1]['last_year']), (12, 'Juni 2026', '1000', None))
