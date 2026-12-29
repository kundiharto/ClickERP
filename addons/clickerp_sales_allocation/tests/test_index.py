from datetime import datetime, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import SalesCase


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestIndex(SalesCase):

    def test_conversion_compares_with_the_team(self):
        self.leads(self.ani, 60, won=24)
        self.leads(self.budi, 60, won=6)
        ani, budi = self.index(self.ani), self.index(self.budi)
        best, worst = self.part(ani, 'conversion'), self.part(budi, 'conversion')
        self.assertEqual((best.good_90, best.count_90), (24, 60))
        self.assertGreater(best.points, self.policy.par)
        self.assertLess(worst.points, self.policy.par)
        self.assertGreater(worst.points, 0)
        self.assertIn('24 dari 60', best.basis)

    def test_young_prospects_are_not_failures(self):
        self.leads(self.ani, 20, won=5)
        fresh = self.env['crm.lead'].create({'name': 'Baru', 'type': 'opportunity', 'user_id': self.ani.id, 'company_id': self.company.id})
        self.assertTrue(fresh)
        self.assertEqual(self.part(self.index(self.ani), 'conversion').count_90, 20)

    def test_few_prospects_stay_near_the_team(self):
        self.leads(self.budi, 100, won=20)
        self.leads(self.ani, 2, won=2)
        index = self.index(self.ani)
        self.assertLess(self.part(index, 'conversion').points, 100)
        self.assertEqual(index.confidence, 'low')

    def test_not_a_prospect_is_left_out(self):
        reason = self.env['crm.lost.reason'].create({'name': 'Salah sambung', 'not_a_prospect': True})
        self.leads(self.budi, 40, won=10)
        self.leads(self.ani, 10, won=5)
        self.leads(self.ani, 12, lost_reason_id=reason.id)
        index = self.index(self.ani)
        self.assertEqual(self.part(index, 'conversion').count_90, 10)
        self.assertIn('bukan prospek', index.with_user(self.boss).flags)

    def test_similar_prospects_are_compared(self):
        """Kanal yang memang sulit tidak menjatuhkan nilai orang yang memegangnya."""
        easy, hard = self.env['utm.source'].create([{'name': 'Kanal mudah beban'}, {'name': 'Kanal sulit beban'}])
        self.leads(self.budi, 80, won=40, source_id=easy.id)
        self.leads(self.ani, 80, won=8, source_id=hard.id)
        self.assertAlmostEqual(self.part(self.index(self.ani), 'conversion').points, self.policy.par, delta=6)

    def moved(self, rows, old, new, days):
        """Catat perpindahan `days` hari setelah peluangnya dibuat."""
        rows.user_id = new
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_ownership_history h SET changed_at = l.create_date + make_interval(days => %s) FROM crm_lead l WHERE h.res_model = 'crm.lead' AND h.kind = 'owner' AND h.res_id = l.id AND l.id = ANY(%s)", [days, rows.ids])
        self.env.cr.execute("UPDATE crm_lead SET won_status = CASE WHEN active THEN 'won' ELSE 'lost' END WHERE id = ANY(%s)", [rows.ids])
        self.env.invalidate_all()

    def test_the_holder_at_the_time_is_judged(self):
        for days, holder in ((40, self.ani), (29, self.ani), (5, self.budi)):
            rows = self.leads(self.ani, 10, won=0)
            self.moved(rows, self.ani, self.budi, days)
            index = self.index(holder)
            self.assertGreaterEqual(self.part(index, 'conversion').count_90, 10, f'dioper hari ke-{days}')
            rows.unlink()
            self.env.flush_all()
        won = self.leads(self.ani, 4, won=4)
        self.moved(won, self.ani, self.budi, 5)
        self.index(self.ani)
        self.assertEqual([self.part(self.Index.search([('user_id', '=', u.id), ('company_id', '=', self.company.id)]), 'conversion').good_90 for u in (self.ani, self.budi)], [4, 0], 'menang sebelum dioper')

    def test_won_without_an_order(self):
        self.leads(self.ani, 10, won=5, ordered=False)
        index = self.index(self.ani)
        self.assertEqual((self.part(index, 'conversion').good_90, self.part(index, 'conversion').count_90), (0, 10))
        self.assertIn('menang tanpa pesanan', index.with_user(self.boss).flags)

    # ------------------------------------------------------------------ omzet sama dengan Laporan Penjualan
    def test_revenue_is_the_same_as_the_sales_report(self):
        from odoo.addons.clickerp_sales_marketing_report.lib.periods import Period
        from odoo.addons.clickerp_sales_marketing_report.models.engine import Scope
        from ..models.measures import Window
        engine, facts = self.env['clickerp.sales.report.engine'], self.env['clickerp.sales.report.facts']
        self.env.cr.execute("SELECT company_id, invoice_user_id, date_trunc('month', invoice_date)::date FROM account_move WHERE move_type = 'out_invoice' AND state = 'posted' AND invoice_user_id IS NOT NULL ORDER BY amount_total DESC LIMIT 1")
        row = self.env.cr.fetchone()
        if not row:
            self.skipTest('Belum ada faktur')
        company, period = self.env['res.company'].browse(row[0]), Period('month', row[2].year, row[2].month)
        loaded, settings = facts._load(company, period.start), self.env['clickerp.sales.report.policy']._for(company)._values()
        window = Window(period.end, (period.end - period.start).days)
        self.assertEqual(*(engine._compute(loaded, span, Scope('user', row[1]), settings, light=True).value('net_sales') for span in (period, window)))

    def target(self, user, value):
        months = {(d.year, d.month) for d in (self.today - timedelta(days=n) for n in range(0, 95, 5))}
        for year, month in months:
            self.env['clickerp.sales.target'].create({'company_id': self.company.id, 'scope_type': 'user', 'user_id': user.id, 'year': year, 'month': str(month),
                                                      'line_ids': [Command.create({'metric_key': 'net_sales', 'target_value': value, 'weight_pct': 100})]})

    def test_no_target_is_not_zero(self):
        self.leads(self.ani, 40, won=10)
        line = self.part(self.index(self.ani), 'revenue')
        self.assertEqual((line.used, line.points), (False, 0))
        self.assertIn('Targetnya belum diisi', line.basis)
        self.target(self.ani, 1000)
        line = self.part(self.index(self.ani), 'revenue')
        self.assertEqual((line.used, line.points), (True, 0), 'punya target, belum ada omzet')

    # ------------------------------------------------------------------ respons
    def ask(self, user, count, hours=1, answered=True):
        rows = self.env['pi.inquiry'].create([{'origin': 'customer', 'partner_id': self.customer.id, 'owner_id': user.id, 'company_id': self.company.id, 'line_ids': [Command.create({'name': 'Alat', 'qty': 1})]} for _n in range(count)])
        monday = self.today - timedelta(days=self.today.weekday() + 7)
        born = datetime(monday.year, monday.month, monday.day, 2)       # 09.00 WIB
        self.env.flush_all()
        self.env.cr.execute('UPDATE pi_inquiry SET create_date = %s WHERE id = ANY(%s)', [born, rows.ids])
        if answered:
            for row in rows:
                message = row.message_post(body='Baik, kami siapkan', partner_ids=self.customer.ids, message_type='comment', subtype_xmlid='mail.mt_comment', author_id=user.partner_id.id)
                message.flush_recordset()
                self.env.cr.execute('UPDATE mail_message SET date = %s WHERE id = %s', [born + timedelta(hours=hours), message.id])
        self.env.invalidate_all()
        return rows

    def test_only_a_real_reply_counts(self):
        self.ask(self.ani, 6, hours=1)
        self.ask(self.budi, 6, hours=72)
        ani, budi = (self.part(row, 'response') for row in self.index(self.ani) | self.Index.search([('user_id', '=', self.budi.id), ('company_id', '=', self.company.id)]))
        self.assertEqual((ani.good_90, budi.good_90, budi.count_90), (6, 0, 6))
        self.assertGreater(ani.points, budi.points)

    def test_replies_that_are_not_recorded_are_not_judged(self):
        """Budi membalas di OmniCRM: tidak dinilai, walau rekan-rekannya tercatat."""
        self.ask(self.ani, 10)
        self.ask(self.budi, 9, answered=False)
        self.ask(self.budi, 1, hours=72)
        self.index(self.ani)
        ani, budi = (self.part(self.Index.search([('user_id', '=', u.id), ('company_id', '=', self.company.id)]), 'response') for u in (self.ani, self.budi))
        self.assertTrue(ani.used)
        self.assertFalse(budi.used)
        self.assertIn('Baru 1 dari 10', budi.basis)
        self.ask(self.ani, 2, answered=False)
        self.assertIn('2 lagi tidak tercatat', self.part(self.index(self.ani), 'response').basis)

    def test_cancelled_requests_do_not_count(self):
        rows = self.ask(self.ani, 5, hours=72)
        rows[:3].sudo().write({'state': 'cancelled'})
        self.assertEqual(self.part(self.index(self.ani), 'response').count_90, 2)

    # ------------------------------------------------------------------ tindak lanjut dan kepatuhan
    def test_followups_on_time(self):
        lead = self.env['crm.lead'].create({'name': 'Tindak', 'type': 'opportunity', 'user_id': self.ani.id, 'company_id': self.company.id})
        rows = self.env['mail.activity'].create([{'res_model_id': self.env['ir.model']._get_id('crm.lead'), 'res_id': lead.id, 'user_id': self.ani.id, 'date_deadline': self.today - timedelta(days=5), 'summary': str(n)} for n in range(4)])
        rows.flush_recordset()
        for number, row in enumerate(rows):
            self.env.cr.execute('UPDATE mail_activity SET active = FALSE, date_done = %s WHERE id = %s', [self.today - timedelta(days=6 if number < 3 else 1), row.id])
        self.env.invalidate_all()
        line = self.part(self.index(self.ani), 'followup')
        self.assertEqual((line.good_90, line.count_90), (3, 4))

    def test_moving_a_missed_deadline(self):
        lead = self.env['crm.lead'].create({'name': 'Tindak', 'type': 'opportunity', 'user_id': self.ani.id, 'company_id': self.company.id})
        late, early = self.env['mail.activity'].create([{'res_model_id': self.env['ir.model']._get_id('crm.lead'), 'res_id': lead.id, 'user_id': self.ani.id, 'date_deadline': day} for day in (self.today - timedelta(days=3), self.today + timedelta(days=1))])
        (late | early).write({'date_deadline': self.today + timedelta(days=4)})
        self.assertEqual((late.missed_on, early.missed_on), (self.today - timedelta(days=3), False))
        line = self.part(self.index(self.ani), 'followup')
        self.assertEqual((line.good_90, line.count_90), (0, 1))

    def test_leave_is_not_a_failure(self):
        self.target(self.ani, 1000)
        employee = self.env['hr.employee'].create({'name': 'Ani', 'user_id': self.ani.id, 'company_id': self.company.id})
        full = self.part(self.index(self.ani), 'revenue').expected
        lead = self.env['crm.lead'].create({'name': 'Tindak', 'type': 'opportunity', 'user_id': self.ani.id, 'company_id': self.company.id})
        self.env['mail.activity'].create({'res_model_id': self.env['ir.model']._get_id('crm.lead'), 'res_id': lead.id, 'user_id': self.ani.id, 'date_deadline': self.today - timedelta(days=5)})
        now = fields.Datetime.now()
        self.env['resource.calendar.leaves'].create({'name': 'Melahirkan', 'resource_id': employee.resource_id.id, 'date_from': now - timedelta(days=45), 'date_to': now + timedelta(days=10), 'company_id': self.company.id})
        index = self.index(self.ani)
        revenue = self.part(index, 'revenue')
        self.assertLess(revenue.expected, full * 0.6)
        self.assertEqual(revenue.count_30, 0, '30 hari terakhir tidak dinilai')
        self.assertEqual(self.part(index, 'followup').count_90, 0)

    def test_permission_to_quote_a_colleagues_customer(self):
        order = self.quote(self.ani)
        order.sudo().crossed_owner_id = self.budi
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_quotation_version SET sent_at = sent_at - interval '3 days' WHERE order_id = %s", [order.id])
        line = self.part(self.index(self.ani), 'compliance')
        self.assertEqual((line.good_90, line.count_90), (0, 1))
        self.env.flush_all()
        self.env.cr.execute("INSERT INTO clickerp_sale_exception (order_id, state, owner_needed, company_id, partner_id, currency_id) VALUES (%s, 'approved', TRUE, %s, %s, %s)", [order.id, self.company.id, self.customer.id, self.company.currency_id.id])
        self.assertEqual(self.part(self.index(self.ani), 'compliance').good_90, 1)

    def test_lost_without_a_reason(self):
        self.leads(self.ani, 10, age=10)
        line = self.part(self.index(self.ani), 'compliance')
        self.assertEqual((line.good_90, line.count_90), (0, 10))

    # ------------------------------------------------------------------ hasil yang disimpan
    def test_result_keeps_its_formula(self):
        self.leads(self.ani, 60, won=20)
        self.leads(self.ani, 10, age=5)
        first = self.index(self.ani)
        self.assertEqual((first.version, first.formula['w_conversion']), (self.policy.version, 25))
        self.policy.write({'w_conversion': 35, 'w_revenue': 10})
        self.assertEqual(self.policy.version, first.version + 1)
        self.policy.band_high = 86
        self.assertEqual(self.policy.version, first.version + 1, 'batas beban bukan bagian rumus indeks')
        again = self.index(self.ani)
        self.assertEqual((again, again.version, again.formula['w_conversion']), (first, self.policy.version, 35), 'hari yang sama diganti, bukan digandakan')
        with self.assertRaises(ValidationError):
            self.policy.w_conversion = 90

    def test_nobody_edits_a_result(self):
        self.leads(self.ani, 60, won=20)
        index = self.index(self.ani)
        for user in (self.ani, self.boss):
            with self.assertRaises(AccessError):
                index.with_user(user).score = 100

    def test_old_days_shrink_to_month_ends(self):
        old = self.today - timedelta(days=300)
        first = old.replace(day=3)
        rows = self.Index.create([{'user_id': self.ani.id, 'company_id': self.company.id, 'date': day} for day in (first, first + timedelta(days=4), first + timedelta(days=9), self.today)])
        self.Index._prune(self.company)
        self.assertEqual(rows.exists(), rows[2:])

    # ------------------------------------------------------------------ siapa melihat apa
    def test_who_sees_whom(self):
        for user in (self.ani, self.budi, self.citra):
            self.leads(user, 40, won=10)
        self.Index._refresh(self.company)
        everyone = {self.ani, self.budi, self.citra}
        for viewer, seen in ((self.ani, {self.ani}), (self.lead_user, {self.ani, self.budi}), (self.boss, everyone)):
            for model in (self.Index, self.Capacity):
                self.assertEqual(set(model.with_user(viewer).search([('company_id', '=', self.company.id)]).sudo().user_id), seen, (viewer.name, model._name))
        self.assertNotIn('flags', self.Capacity.with_user(self.ani).fields_get())
        self.team.crm_team_member_ids.filtered(lambda m: m.user_id == self.budi).active = False
        self.env.invalidate_all()
        self.assertNotIn(self.budi, self.Index.with_user(self.lead_user).search([]).sudo().user_id, 'sudah pindah tim')
        action = self.Capacity.with_user(self.ani)._open()
        self.assertEqual(action['res_id'], self.profile(self.ani).id)
        self.assertNotIn('res_id', self.Capacity.with_user(self.boss)._open())

    def test_screens(self):
        self.leads(self.ani, 60, won=20)
        self.Index._refresh(self.company)
        for user in (self.ani, self.lead_user, self.boss):
            profile = self.profile(self.ani).with_user(user)
            form = Form(profile)
            self.assertEqual(form.points, 0)
            profile.action_history()
        Form(self.policy.with_user(self.boss))
        self.assertTrue(self.policy.with_user(self.boss).action_recompute())
        self.assertTrue(fields.Date.today())
