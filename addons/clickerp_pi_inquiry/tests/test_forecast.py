"""Nilai dan tanggal peluang diusulkan dari penawarannya, lalu diisi sekaligus. Angka yang diisi orang tidak ditimpa."""
from datetime import timedelta

from odoo import fields
from odoo.tests import Form, tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestForecast(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')
        cls.service = cls.env['product.product'].create({'name': 'Jasa Uji Prakiraan', 'type': 'service', 'list_price': 1000, 'taxes_id': False})
        cls.today = fields.Date.context_today(cls.env['crm.lead'])

    def lead(self, **vals):
        return self.env['crm.lead'].create({'name': 'Proyek Uji', 'type': 'opportunity', 'partner_id': self.partner.id, 'user_id': self.sales.id, **vals})

    def quote(self, lead, price=1000, days=30, sent=True, **vals):
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id, 'user_id': self.sales.id, 'opportunity_id': lead.id,
            'validity_date': self.today + timedelta(days=days),
            'order_line': [(0, 0, {'product_id': self.service.id, 'product_uom_qty': 1, 'price_unit': price})], **vals})
        order.validity_date = self.today + timedelta(days=days)
        if sent:
            order.action_quotation_sent()
        return order

    def suggest(self, leads, user=None):
        return leads.with_user(user or self.sales).action_forecast_suggest()

    def wizard(self, leads, user=None):
        action = self.suggest(leads, user)
        self.assertEqual(action.get('res_model'), 'crm.forecast.suggest', action)
        return self.env['crm.forecast.suggest'].with_user(user or self.sales).browse(action['res_id'])

    # ------------------------------------------------------------------ mengisi
    def test_empty_value_and_date_come_from_the_quotation(self):
        lead = self.lead()
        order = self.quote(lead, price=5000, days=30)
        wizard = self.wizard(lead)
        self.assertEqual((wizard.line_ids.order_id, wizard.line_ids.value, wizard.line_ids.date), (order, order.amount_untaxed, order.validity_date))
        self.assertFalse(lead.expected_revenue, 'baru usulan, belum diisi')
        wizard.action_apply()
        self.assertEqual((lead.expected_revenue, lead.date_deadline), (order.amount_untaxed, order.validity_date))

    def test_many_opportunities_are_filled_in_one_go(self):
        leads = self.lead() | self.lead() | self.lead()
        for number, lead in enumerate(leads, 1):
            self.quote(lead, price=number * 1000)
        self.wizard(leads).action_apply()
        self.assertEqual(leads.mapped('expected_revenue'), [1000, 2000, 3000])
        self.assertTrue(all(leads.mapped('date_deadline')))

    def test_numbers_typed_by_people_are_kept(self):
        day = self.today + timedelta(days=90)
        lead = self.lead(expected_revenue=7777)
        order = self.quote(lead)
        self.wizard(lead).action_apply()
        self.assertEqual((lead.expected_revenue, lead.date_deadline), (7777, order.validity_date))
        dated = self.lead(date_deadline=day)
        self.quote(dated, price=4000)
        self.wizard(dated).action_apply()
        self.assertEqual((dated.expected_revenue, dated.date_deadline), (4000, day))
        done = self.lead(expected_revenue=7777, date_deadline=day)
        self.quote(done)
        self.assertEqual(self.suggest(done)['tag'], 'display_notification', 'tidak ada yang perlu diisi')

    def test_correction_on_the_screen_wins(self):
        lead = self.lead()
        self.quote(lead)
        wizard = self.wizard(lead)
        day = self.today + timedelta(days=200)
        with Form(wizard) as form, form.line_ids.edit(0) as line:
            line.value = 1234
            line.date = day
        wizard.action_apply()
        self.assertEqual((lead.expected_revenue, lead.date_deadline), (1234, day))
        self.quote(lead, price=9000)
        self.assertEqual(self.suggest(lead)['tag'], 'display_notification', 'koreksinya dianggap angka orang')

    def test_removed_line_is_left_alone(self):
        leads = self.lead() | self.lead()
        for lead in leads:
            self.quote(lead)
        wizard = self.wizard(leads)
        wizard.line_ids.filtered(lambda l: l.lead_id == leads[0]).unlink()
        wizard.action_apply()
        self.assertEqual((leads[0].expected_revenue, leads[1].expected_revenue), (0, 1000))

    # ------------------------------------------------------------------ penawaran yang dipakai
    def test_latest_sent_quotation_is_used(self):
        lead = self.lead()
        self.quote(lead, price=1000)
        latest = self.quote(lead, price=2000)
        self.quote(lead, price=3000, sent=False)
        self.quote(lead, price=4000).action_cancel()
        line = self.wizard(lead).line_ids
        self.assertEqual((line.order_id, line.value), (latest, 2000))
        self.assertIn('3 penawaran', line.note)

    def test_draft_counts_when_nothing_was_sent(self):
        lead = self.lead()
        order = self.quote(lead, price=2500, sent=False)
        self.assertEqual(self.wizard(lead).line_ids.order_id, order)

    def test_without_live_quotation_nothing_is_suggested(self):
        cancelled = self.lead()
        self.quote(cancelled).action_cancel()
        self.assertEqual(self.suggest(cancelled | self.lead())['tag'], 'display_notification')

    def test_revised_quotation_is_offered_again(self):
        lead = self.lead()
        order = self.quote(lead, price=1000, days=10)
        self.wizard(lead).action_apply()
        self.assertEqual(self.suggest(lead)['tag'], 'display_notification')
        order.order_line.price_unit = 1500
        order.validity_date = self.today + timedelta(days=40)
        self.wizard(lead).action_apply()
        self.assertEqual((lead.expected_revenue, lead.date_deadline), (1500, order.validity_date))

    def test_expired_quotation_gives_no_date(self):
        lead = self.lead()
        self.quote(lead, price=1000, days=-5)
        line = self.wizard(lead).line_ids
        self.assertEqual((line.value, line.date), (1000, False))
        self.assertIn('masa berlaku', line.note)

    def test_past_date_typed_by_people_is_pointed_out(self):
        day = self.today - timedelta(days=3)
        lead = self.lead(date_deadline=day)
        self.quote(lead)
        line = self.wizard(lead).line_ids
        self.assertEqual(line.date, day, 'tetap angka orang')
        self.assertIn('sudah lewat', line.note)

    def test_foreign_currency_is_converted(self):
        currency = self.env['res.currency'].with_context(active_test=False).search([('id', '!=', self.env.company.currency_id.id), ('rate_ids', '=', False)], limit=1)
        currency.active = True
        pricelist = self.env['product.pricelist'].create({'name': 'Mata uang uji', 'currency_id': currency.id})
        lead = self.lead()
        order = self.quote(lead, price=100, pricelist_id=pricelist.id)
        self.assertEqual(order.currency_id, currency)
        line = self.wizard(lead).line_ids
        self.assertFalse(line.value, 'tanpa kurs, 100 dolar bukan 100 rupiah')
        self.assertIn('Kurs', line.note)
        self.env['res.currency.rate'].create({'currency_id': currency.id, 'name': self.today - timedelta(days=30), 'rate': 0.0001, 'company_id': self.env.company.id})
        self.assertAlmostEqual(self.wizard(lead).line_ids.value, 1000000, delta=1)

    # ------------------------------------------------------------------ hak dan benturan
    def test_only_what_the_user_may_see(self):
        other = self.env['res.users'].create({'name': 'Sales Lain', 'login': 'sales.lain.prakiraan', 'group_ids': [
            (6, 0, [self.env.ref('base.group_user').id, self.env.ref('sales_team.group_sale_salesman').id])]})
        mine, theirs = self.lead(user_id=other.id), self.lead()
        self.quote(mine, user_id=other.id)
        self.quote(theirs)
        action = self.env['crm.lead'].with_user(other).with_context(active_domain=[('id', 'in', (mine | theirs).ids)]).action_forecast_suggest()
        self.assertEqual(self.env['crm.forecast.suggest'].browse(action['res_id']).line_ids.lead_id, mine)

    def test_lead_changed_meanwhile_is_skipped(self):
        leads = self.lead() | self.lead()
        for lead in leads:
            self.quote(lead)
        wizard = self.wizard(leads)
        leads[0].expected_revenue = 8888
        action = wizard.action_apply()
        self.assertEqual((leads[0].expected_revenue, leads[1].expected_revenue), (8888, 1000))
        self.assertIn('1 dilewati', action['params']['message'])

    def test_closed_opportunities_are_left_out(self):
        lost, won = self.lead(), self.lead()
        for lead in lost | won:
            self.quote(lead)
        lost.action_set_lost()
        won.action_set_won()
        self.assertEqual(self.suggest(lost | won)['tag'], 'display_notification')

    def test_won_without_date_does_not_crowd_the_forecast(self):
        """Ribuan peluang yang sudah berhasil tanpa tanggal menutupi yang masih terbuka di kolom Tidak Ada."""
        still_open, won, dated = self.lead(), self.lead(), self.lead(date_deadline=self.today)
        (won | dated).action_set_won()
        self.assertFalse(won.date_deadline)
        domain = safe_eval(self.env.ref('crm.crm_lead_action_forecast').domain)
        self.assertEqual(self.env['crm.lead'].search([*domain, ('id', 'in', (still_open | won | dated).ids)]), still_open | dated)
