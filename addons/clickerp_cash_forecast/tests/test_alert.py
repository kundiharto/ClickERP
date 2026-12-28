from odoo import Command
from odoo.tests import tagged

from odoo.addons.clickerp_insights.models.insight_rules import RULES

from .test_forecast import CashCase


@tagged('post_install', '-at_install')
class TestCashAlert(CashCase):

    def setUp(self):
        super().setUp()
        self.plan = self.Plan._get(self.company)
        self.plan.write({'safe_mode': 'amount', 'safe_amount': 400, 'user_id': self.finance.id})
        self.entry((self.bank.default_account_id, 1000, False), (self.equity, -1000, False))

    def test_one_task_that_follows_the_numbers(self):
        self.plan._watch()
        self.assertFalse(self.plan.activity_ids)
        bill = self.invoice(700, 22, move_type='in_invoice')
        self.plan._watch()
        self.plan._watch()
        [task] = self.plan.activity_ids
        self.assertEqual((task.user_id, task.date_deadline), (self.finance, self.day(14)))
        self.assertIn('300', task.summary)
        self.invoice(200, 23, move_type='in_invoice')
        self.plan._watch()
        self.assertEqual(self.plan.activity_ids, task)
        self.assertIn('100', task.summary)
        self.pay(bill, 0)
        self.entry((self.bank.default_account_id, 900, False), (self.equity, -900, False))
        self.plan._watch()
        self.assertFalse(self.plan.activity_ids)

    def test_far_weeks_do_not_ring(self):
        self.invoice(700, 60, move_type='in_invoice')
        self.assertEqual(self.picture()['low_week'], 8)
        self.plan._watch()
        self.assertFalse(self.plan.activity_ids)
        self.plan.alert_weeks = 0
        self.invoice(900, 1, move_type='in_invoice')
        self.plan._watch()
        self.assertFalse(self.plan.activity_ids)

    def test_receiver_falls_back_to_the_finance_manager(self):
        self.plan.user_id = False
        self.assertIn(self.finance, self.env.ref('account.group_account_manager').sudo().all_user_ids)
        self.assertEqual(self.plan._receiver(), self.finance)

    def test_old_changes_are_forgotten(self):
        bill = self.invoice(50, 5, move_type='in_invoice')
        self.Plan.with_user(self.finance).leave_out(self.items('payable')[0]['key'])
        self.pay(bill, 0)
        self.plan._watch()
        self.assertFalse(self.env['clickerp.cash.change'].sudo().search([('company_id', '=', self.company.id)]))

    def test_insight_warns_before_zero(self):
        rule = next(r['fn'] for r in RULES if r['code'] == 'cashflow_risk')
        env = self.env(user=self.finance)
        self.assertFalse(rule(env))
        self.invoice(700, 22, move_type='in_invoice')
        found = rule(env)
        self.assertIn('batas aman', found['title'])
        self.assertEqual(found['severity'], 'warning')
        self.invoice(700, 1, move_type='in_invoice')
        self.assertIn('negatif', rule(env)['title'])

    def test_every_company_is_watched(self):
        self.invoice(700, 1, move_type='in_invoice')
        cron = self.env.ref('clickerp_cash_forecast.cron_watch')
        self.assertTrue(cron.active)
        self.assertEqual(cron.code.strip(), 'model._cron_watch()')
        self.env[cron.model_id.model]._cron_watch()
        self.assertTrue(self.plan.activity_ids)

    def test_accountant_manages_routines_but_not_the_settings(self):
        clerk = self.finance.copy({'login': 'akuntan_kas', 'group_ids': [Command.set((self.env.ref('base.group_user') | self.env.ref('account.group_account_user')).ids)]})
        routine = self.env['clickerp.cash.routine'].with_user(clerk).create({'name': 'Listrik', 'amount': 20})
        self.assertEqual(routine.plan_id, self.plan)
        self.assertFalse(self.plan.with_user(clerk).has_access('write'))
        self.assertTrue(self.plan.with_user(self.finance).has_access('write'))
