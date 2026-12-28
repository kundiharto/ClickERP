from datetime import timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval

from .test_forecast import CashCase


@tagged('post_install', '-at_install', 'clickerp_cash_forecast')
class TestSchedule(CashCase):

    def bill(self, amount=100, due=10, **kw):
        return self.invoice(amount, due, move_type='in_invoice', **kw)

    def line(self, bill):
        return bill.line_ids.filtered(lambda line: line.account_id == self.payable)

    def forecast_day(self, bill):
        return next(item['date'] for item in self.picture()['items'] if item['key'] == f'account.move.line,{self.line(bill).id}')

    # ------------------------------------------------------------------ rencana bayar
    def test_01_follows_the_due_date(self):
        bill = self.bill()
        line = self.line(bill)
        self.assertEqual((line.pay_on, line.pay_left, line.pay_moved, bill.pay_on), (self.day(10), 100, False, self.day(10)))
        self.assertFalse(any((bill.line_ids - line).mapped('pay_on')))
        self.assertFalse(self.line_of_customer().pay_on)

    def line_of_customer(self):
        return self.invoice(50, 5).line_ids.filtered(lambda line: line.account_id == self.receivable)

    def test_02_both_screens_share_one_plan(self):
        bill = self.bill()
        line = self.line(bill)
        line.with_user(self.finance).pay_on = self.day(20)
        self.assertEqual((self.forecast_day(bill), bill.invoice_date_due, line.pay_moved), (self.day(20), self.day(10), True))
        self.Plan.with_user(self.finance).shift(f'account.move.line,{line.id}', str(self.day(30)))
        self.assertEqual((line.pay_on, bill.pay_on), (self.day(30), self.day(30)))
        self.Plan.with_user(self.finance).restore(f'account.move.line,{line.id}')
        self.assertEqual((line.pay_on, line.pay_moved), (self.day(10), False))

    def test_03_cleared_means_back_to_the_due_date(self):
        bill = self.bill()
        bill.with_user(self.finance).pay_on = self.day(15)
        for value in (False, self.day(10)):
            bill.with_user(self.finance).pay_on = self.day(15)
            bill.with_user(self.finance).pay_on = value
            self.env.flush_all()
            self.assertEqual(self.line(bill).pay_on, self.day(10))
        self.assertFalse(self.env['clickerp.cash.change'].search([('company_id', '=', self.company.id)]))

    def test_04_several_at_once(self):
        lines = self.line(self.bill()) | self.line(self.bill(200, 3))
        lines.with_user(self.finance).write({'pay_on': self.day(7)})
        groups = self.env['account.move.line'].formatted_read_group([('id', 'in', lines.ids)], ['pay_on:day'], ['pay_left:sum'])
        self.assertEqual([group['pay_left:sum'] for group in groups], [300])

    def test_05_paid_or_cancelled_disappears(self):
        paid, part, dropped = self.bill(), self.bill(), self.bill()
        self.line(paid).with_user(self.finance).pay_on = self.day(20)
        self.pay(paid, 0)
        self.assertFalse(self.line(paid).pay_on or self.line(paid).pay_left)
        with self.assertRaises(UserError):
            self.line(paid).with_user(self.finance).pay_on = self.day(20)
        move = self.entry((self.payable, 40, self.vendor), (self.bank.default_account_id, -40, False))
        (move.line_ids + part.line_ids).filtered(lambda line: line.account_id == self.payable).reconcile()
        self.assertEqual(self.line(part).pay_left, 60)
        dropped.button_draft()
        self.assertFalse(self.line(dropped).pay_on)

    def test_06_limits(self):
        bill = self.bill()
        with self.assertRaisesRegex(UserError, 'paling cepat hari ini'):
            self.line(bill).with_user(self.finance).pay_on = self.day(-1)
        clerk = new_test_user(self.env, 'penagih_jadwal', groups='account.group_account_invoice', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        with self.assertRaises(AccessError):
            self.line(bill).with_user(clerk).pay_on = self.day(15)

    def test_07_installments(self):
        bill = self.bill()
        bill.button_draft()
        term = self.env['account.payment.term'].create({'name': 'Dua kali', 'line_ids': [(0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 0}), (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 30})]})
        bill.invoice_payment_term_id = term
        bill.action_post()
        lines = self.line(bill)
        self.assertEqual((len(lines), bill.pay_on), (2, min(lines.mapped('date_maturity'))))
        with self.assertRaisesRegex(UserError, 'bertahap'):
            bill.with_user(self.finance).pay_on = self.day(50)
        lines[1].with_user(self.finance).pay_on = self.day(50)
        self.assertEqual(lines[1].pay_on, self.day(50))

    def test_08_pay_the_selected(self):
        lines = self.line(self.bill()) | self.line(self.bill(200, 3))
        action = lines.with_user(self.finance).action_pay_selected()
        self.assertEqual((action['res_model'], set(action['context']['active_ids'])), ('account.payment.register', set(lines.ids)))
        with self.assertRaises(UserError):
            self.line_of_customer().action_pay_selected()

    def test_09_search_and_form(self):
        bill = self.bill()
        self.line(bill).with_user(self.finance).pay_on = self.day(20)
        other = self.line(self.bill())
        found = self.env['account.move.line'].search([('pay_moved', '=', True), ('company_id', '=', self.company.id)])
        self.assertEqual(found, self.line(bill))
        self.assertIn(other, self.env['account.move.line'].search([('pay_moved', '=', False), ('company_id', '=', self.company.id)]))
        with Form(bill.with_user(self.finance)) as form:
            self.assertEqual(str(form.pay_on), str(self.day(20)))

    # ------------------------------------------------------------------ tagihan dari pengeluaran rutin
    def routine(self, **vals):
        return self.env['clickerp.cash.routine'].with_user(self.finance).create({'name': 'Sewa Kantor', 'amount': 900, 'date_next': self.day(5), 'partner_id': self.vendor.id, 'make_bill': True, 'account_id': self.expense.id, 'plan_id': self.Plan._get(self.company).id, **vals})

    def run_on(self, routine, offset=0):
        routine.sudo()._prepare_bills(self.day(offset))
        self.env.flush_all()
        return routine.bill_ids.sorted('id')

    def test_20_draft_before_its_date(self):
        routine = self.routine()
        self.assertFalse(self.run_on(routine, -3), 'masih lebih dari 7 hari')
        bill = self.run_on(routine)
        self.assertEqual((len(bill), bill.state, bill.amount_total, bill.invoice_date_due, bill.partner_id, bill.invoice_line_ids.account_id), (1, 'draft', 900, self.day(5), self.vendor, self.expense))
        self.assertEqual(bill.activity_ids.user_id, self.finance)
        self.assertEqual(len(self.run_on(routine)), 1, 'tidak dibuat dua kali')

    def test_21_forecast_counts_it_once(self):
        routine = self.routine(repeat='once')
        rows = lambda: [(item['kind'], item['amount']) for item in self.picture()['items'] if item['kind'] in ('routine', 'payable')]
        self.assertEqual(rows(), [('routine', -900)])
        bill = self.run_on(routine)
        self.assertEqual(rows(), [('routine', -900)], 'draf belum dihitung sebagai utang')
        bill.action_post()
        self.assertEqual(rows(), [('payable', -900)])

    def test_22_next_one_follows_the_last(self):
        routine = self.routine()
        bill = self.run_on(routine)
        bill.invoice_line_ids.price_unit = 950
        bill.action_post()
        second = self.run_on(routine, 31) - bill
        self.assertEqual((len(second), second.amount_total, second.state, second.name in (False, '/')), (1, 950, 'draft', True))
        self.assertGreater(second.invoice_date_due, bill.invoice_date_due)

    def test_23_already_recorded_by_someone(self):
        found = self.bill(900, 6)
        routine = self.routine()
        self.assertEqual(self.run_on(routine), found, 'ditautkan, bukan dibuat lagi')
        self.assertFalse(self.run_on(self.routine(name='Parkir', amount=850)) & found, 'satu tagihan hanya untuk satu pengeluaran')
        self.assertEqual([item for item in self.picture()['items'] if item['key'].startswith(f'routine,{routine.id},') and item['due'] == self.day(5)], [])

    def test_28_another_bill_of_the_same_vendor(self):
        other = self.bill(90, 6)
        other.button_draft()
        other.invoice_line_ids.account_id = self.expense.copy({'code': '699987'})
        other.action_post()
        bill = self.run_on(self.routine())
        self.assertEqual((len(bill), bill == other, bill.state), (1, False, 'draft'))

    def test_29_only_since_it_was_switched_on(self):
        routine = self.routine(make_bill=False, repeat='week', bill_days=5, date_next=self.day(3) - timedelta(weeks=30))
        routine.make_bill = True
        self.assertEqual(self.run_on(routine).mapped('cash_routine_date'), [self.day(3)])

    def test_30_changed_amount_wins_over_the_last_bill(self):
        routine = self.routine()
        first = self.run_on(routine)
        first.action_post()
        routine.amount = 1000
        second = self.run_on(routine, 31) - first
        self.assertEqual((second.amount_total, second.invoice_line_ids.account_id), (1000, self.expense))
        second.action_post()
        self.assertEqual((self.run_on(routine, 62) - first - second).amount_total, 1000)

    def test_31_moving_the_date_does_not_bill_twice(self):
        routine = self.routine(repeat='year', date_next=self.day(1))
        bill = self.run_on(routine)
        routine.date_next = self.day(2) if self.day(2).year == self.day(1).year else self.day(0)
        self.assertEqual(self.run_on(routine, 3), bill)

    def test_32_prepare_now(self):
        routine = self.routine(date_next=self.day(20), repeat='once').with_user(self.finance)
        self.assertFalse(self.run_on(routine))
        bill = self.env['account.move'].browse(routine.action_prepare_now()['res_id'])
        self.assertEqual((bill.state, bill.invoice_date_due), ('draft', self.day(20)))
        self.assertEqual(routine.action_prepare_now()['res_id'], bill.id, 'drafnya dibuka lagi, bukan dibuat dua')
        bill.unlink()
        again = self.env['account.move'].browse(routine.action_prepare_now()['res_id'])
        self.assertEqual(again.cash_routine_date, self.day(20))
        again.action_post()
        with self.assertRaisesRegex(UserError, 'tidak punya tanggal'):
            routine.action_prepare_now()

    def test_33_one_failure_does_not_stop_the_rest(self):
        bad, good = self.routine(name='Rusak', date_next=self.day(1)), self.routine(name='Baik')
        make = type(bad)._make_bill

        def fail(routine, day):
            if routine.name == 'Rusak':
                raise UserError('Jurnal pembelian belum ada.')
            return make(routine, day)
        with patch.object(type(bad), '_make_bill', fail), self.assertLogs('odoo.addons.clickerp_cash_forecast.models.routine_bill', 'ERROR'), self.registry_test_mode():
            for _day in range(2):
                self.env.ref('clickerp_cash_forecast.cron_bills').method_direct_trigger()
        self.env.invalidate_all()
        self.assertEqual((len(bad.bill_ids), len(good.bill_ids)), (0, 1))
        task = self.vendor.activity_ids.filtered(lambda activity: 'Rusak' in (activity.summary or ''))
        self.assertEqual((len(task), task.user_id), (1, self.finance))

    def test_34_late_draft_stays_in_the_forecast(self):
        routine = self.routine(repeat='once')
        bill = self.run_on(routine)
        bill.cash_routine_date = self.day(-2)
        routine.date_next = self.day(-2)
        self.assertEqual([(item['date'], item['amount']) for item in self.picture()['items'] if item['kind'] == 'routine'], [(self.today, -900)])

    # ------------------------------------------------------------------ rencana yang tidak boleh hilang
    def test_40_covered_by_an_advance_for_now(self):
        bill = self.bill()
        self.line(bill).with_user(self.finance).pay_on = self.day(20)
        self.entry((self.payable, 100, self.vendor), (self.bank.default_account_id, -100, False))
        self.Plan._get(self.company)._watch()
        self.assertEqual(self.line(bill).pay_on, self.day(20))
        self.pay(bill, 0)
        self.Plan._get(self.company)._watch()
        self.assertFalse(self.env['clickerp.cash.change'].search([('key', '=', f'account.move.line,{self.line(bill).id}')]))

    def test_41_refresh_after_an_upgrade(self):
        line = self.line(self.bill())
        line.with_user(self.finance).pay_on = self.day(20)
        self.env.flush_all()
        self.env.cr.execute('UPDATE account_move_line SET pay_on = date_maturity WHERE id = %s', [line.id])
        self.env.invalidate_all()
        self.env['account.move.line']._refresh_schedule()
        self.assertEqual(line.pay_on, self.day(20))

    def test_42_payroll_is_not_listed(self):
        slip, bill = self.line(self.bill()), self.line(self.bill())
        Sources = type(self.env['clickerp.cash.sources'])
        domain = safe_eval(self.env.ref('clickerp_cash_forecast.action_pay_schedule').domain)
        with patch.object(Sources, '_slip_moves', lambda sources, company: slip.move_id):
            found = self.env['account.move.line'].search(domain)
            self.assertIn(bill, found)
            self.assertNotIn(slip, found)
            self.assertEqual((slip.pay_private, bill.pay_private), (True, False))

    def test_43_vat_uses_its_deadline(self):
        line = self.line(self.bill(due=0))
        Sources = type(self.env['clickerp.cash.sources'])
        with patch.object(Sources, '_vat_accounts', lambda sources, company: (self.payable.browse(), self.payable)):
            self.env['account.move.line']._refresh_schedule()
            self.assertEqual(line.pay_on, line.date + relativedelta(months=1, day=31))
            self.assertFalse(line.pay_moved)

    def test_24_missed_days_are_caught_up(self):
        routine = self.routine(repeat='week', bill_days=0)
        self.run_on(routine, 5)
        self.assertEqual(len(self.run_on(routine, 26)), 4)

    def test_25_needs_a_payee(self):
        with self.assertRaises(ValidationError):
            self.routine(partner_id=False)
        with self.assertRaises(ValidationError):
            self.routine(direction='in')

    def test_26_ends(self):
        routine = self.routine(date_end=self.day(10))
        self.run_on(routine)
        self.assertEqual(len(self.run_on(routine, 60)), 1)

    def test_27_scheduled_run(self):
        routine = self.routine()
        self.env['clickerp.cash.routine'].search([('id', '!=', routine.id)]).make_bill = False
        with self.registry_test_mode():
            self.env.ref('clickerp_cash_forecast.cron_bills').method_direct_trigger()
        self.env.invalidate_all()
        self.assertEqual(len(routine.bill_ids), 1)
        self.assertEqual(routine.action_view_bills()['domain'], [('cash_routine_id', '=', routine.id)])
