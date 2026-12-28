"""Prakiraan arus kas: gaji, setoran, pajak, dan angsuran. Diuji di sini karena hanya di sini semua modulnya pasti terpasang."""
from datetime import date

from freezegun import freeze_time

from odoo import Command
from odoo.tests import tagged

from odoo.addons.clickerp_hcm_payroll.tests.test_deposit import DepositCase


@tagged('post_install', '-at_install')
class TestCashSources(DepositCase):

    def items(self, kind=None, weeks=13):
        return [i for i in self.env['clickerp.cash.plan']._picture(self.company, weeks)['items'] if kind in (None, i['kind'])]

    def entry(self, day, *lines):
        move = self.env['account.move'].with_company(self.company).create({'journal_id': self.general.id, 'date': day, 'line_ids': [
            Command.create({'name': 'Uji', 'account_id': account.id, 'debit': max(amount, 0), 'credit': max(-amount, 0)}) for account, amount in lines]})
        move.action_post()
        return move

    def account(self, code, kind, **vals):
        return self.env['account.account'].with_company(self.company).create({'code': code, 'name': f'Akun {code}', 'account_type': kind, **vals})

    @freeze_time('2025-07-03 03:00:00')
    def test_unpaid_wages_count_once_and_name_nobody(self):
        self.wages.write({'account_type': 'liability_payable', 'reconcile': True})        # seperti bagan akun yang memakai utang per karyawan
        run = self.run_pay()
        net = sum(run.slip_ids.mapped('net_wage'))
        wages = self.items('payroll')
        self.assertEqual((wages[0]['amount'], wages[0]['date'], wages[0]['res_id']), (-net, date(2025, 7, 3), 0))
        self.assertFalse(self.items('payable'))
        for person in run.slip_ids.employee_id:
            self.assertNotIn(person.name, str(self.items()))

    @freeze_time('2025-07-03 03:00:00')
    def test_next_months_repeat_the_usual_pay_day_and_amount(self):
        may = self.run_pay(period=(date(2025, 5, 1), date(2025, 5, 31)))
        may.slip_ids.sudo().write({'state': 'paid', 'paid_date': date(2025, 5, 28)})
        run = self.run_pay()
        run.slip_ids.sudo().write({'state': 'paid', 'paid_date': date(2025, 6, 27)})
        usual = sum(run.slip_ids.mapped('net_wage'))
        self.assertEqual([(i['date'], i['amount']) for i in self.items('payroll')], [(date(2025, 7, 28), -usual), (date(2025, 8, 28), -usual), (date(2025, 9, 27), -usual)])
        self.assertEqual(self.env['clickerp.cash.plan']._picture(self.company)['limit'], usual)

    @freeze_time('2025-07-03 03:00:00')
    def test_deposits_are_exact_now_and_estimated_later(self):
        self.run_pay()
        now = {d.kind: d.amount for d in self.deposits().values()}
        found = [i for i in self.items('deposit') if i['model']]
        self.assertEqual({(i['date'], i['amount']) for i in found}, {(date(2025, 7, 10), -now['health']), (date(2025, 7, 15), -now['labor']), (date(2025, 7, 15), -now['tax'])})
        later = [i['date'] for i in self.items('deposit') if i['key'].startswith('deposit,health')]
        self.assertEqual(later, [date(2025, 8, 10), date(2025, 9, 10)])

    @freeze_time('2025-07-03 03:00:00')
    def test_vat_and_withheld_tax_by_due_date(self):
        output, input_, owed, pph = self.account('990001', 'liability_current'), self.account('990002', 'asset_current'), self.account('990003', 'liability_payable', reconcile=True), self.account('990004', 'liability_current')
        config = self.env['clickerp.tax.config'].sudo()
        config = config.search([('company_id', '=', self.company.id)]) or config.create({'company_id': self.company.id})
        config.write({'ppn_output_account_id': output.id, 'ppn_input_account_id': input_.id, 'ppn_payable_account_id': owed.id, 'withholding_account_id': pph.id})
        self.entry('2025-06-10', (output, -1100), (input_, 400), (self.expense, 700))
        self.entry('2025-07-02', (output, -50), (self.expense, 50))
        self.entry('2025-05-31', (owed, -300), (self.expense, 300))            # Mei sudah ditutup, belum disetor
        self.entry('2025-06-20', (pph, -80), (self.expense, 80))
        self.assertEqual({(i['date'], i['amount']) for i in self.items('tax')}, {(date(2025, 7, 31), -700), (date(2025, 8, 31), -50), (date(2025, 7, 15), -80)})
        self.assertEqual([(i['date'], i['amount']) for i in self.items('payable')], [(date(2025, 7, 3), -300)])
        self.entry('2025-07-01', (output, 700), (self.bank.default_account_id, -700))         # dibayar tanpa menutup masanya
        self.assertEqual({i['amount'] for i in self.items('tax')}, {-50, -80})

    @freeze_time('2025-07-03 03:00:00')
    def test_loan_installments(self):
        loan = self.env['account.loan'].with_company(self.company).create({
            'name': 'Kredit Uji', 'amount': 1200, 'interest_rate': 12, 'duration': 12, 'date': date(2025, 6, 10), 'journal_id': self.general.id, 'method': 'fixed_principal', 'company_id': self.company.id,
            'loan_account_id': self.account('990005', 'liability_non_current').id, 'interest_account_id': self.expense.id, 'payment_account_id': self.bank.default_account_id.id, 'disbursement_before': True})
        self.assertFalse(self.items('loan'), 'yang masih draf belum pasti')
        loan.action_confirm()
        self.assertEqual([(i['date'], i['amount']) for i in self.items('loan')], [(l.date, -(l.principal + l.interest)) for l in loan.line_ids[:3]])
