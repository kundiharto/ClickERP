from datetime import date, timedelta

from odoo import fields
from odoo.tests.common import TransactionCase, new_test_user

D = date(2033, 5, 10)


class MoneyCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        cls.Line, cls.Case, cls.Event = cls.env['account.bank.statement.line'], cls.env['clickerp.fund.case'], cls.env['clickerp.money.event']
        cls.andal, cls.bintang = cls.env['res.partner'].create([{'name': 'PT Andalan Uji Coba'}, {'name': 'CV Bintang Percontohan'}])
        account = cls.env['account.account'].create
        cls.pool = account({'code': '998801', 'name': 'Dana Belum Teridentifikasi Uji', 'account_type': 'liability_current', 'reconcile': True})
        cls.deposit = account({'code': '998802', 'name': 'Titipan Uji', 'account_type': 'liability_payable', 'reconcile': True, 'non_trade': True})
        cls.income = account({'code': '998803', 'name': 'Pendapatan Lain Uji', 'account_type': 'income_other'})
        cls.company.write({'money_unidentified_account_id': cls.pool.id, 'money_deposit_account_id': cls.deposit.id, 'money_case_days': 1, 'money_deadline_days': 3, 'money_duplicate_days': 14})
        finance = 'base.group_user,base.group_partner_manager,account.group_account_user'
        cls.staff = new_test_user(cls.env, 'dana_staf', finance)
        cls.other = new_test_user(cls.env, 'dana_staf2', finance)
        cls.manager = new_test_user(cls.env, 'dana_manajer', finance + ',account.group_account_manager')
        cls.seller = new_test_user(cls.env, 'dana_sales', 'base.group_user,base.group_partner_manager')

    def _inv(self, partner, amount, due=D, post=True, **values):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': min(due, D) - timedelta(days=5), 'invoice_date_due': due, 'invoice_payment_term_id': False,
                                                'invoice_line_ids': [(0, 0, {'name': 'Barang', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})], **values})
        if post:
            move.action_post()
        return move

    def _in(self, amount, label='SETORAN TUNAI', day=D, **values):
        return self.Line.create({'journal_id': self.journal.id, 'date': day, 'payment_ref': label, 'amount': amount, **values})

    def _case(self, line, user=None):
        return self.Case.browse(line.with_user(user or self.staff).action_money_case()['res_id']).with_user(user or self.staff)

    def _owner(self, case, partner, treatment='later', basis='proof', note='FT-001', user=None):
        case = case.with_user(user) if user else case
        wizard = case.env['clickerp.fund.owner'].browse(case.action_owner()['res_id'])
        wizard.write({'partner_id': partner.id, 'basis': basis, 'note': note, 'treatment': treatment})
        return wizard.action_confirm()


    def _recv(self, move):
        return move.line_ids.filtered(lambda line: line.account_id.account_type == 'asset_receivable')

    def _balances(self, *accounts):
        """Saldo tiap akun dari jurnal terposting."""
        self.env.flush_all()
        return [round(sum(self.env['account.move.line'].search([('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance')), 2) for account in accounts]

    @property
    def today(self):
        return fields.Date.context_today(self.Case)
