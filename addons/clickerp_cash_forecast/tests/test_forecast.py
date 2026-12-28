from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


class CashCase(TransactionCase):
    """Perusahaan sendiri, supaya data yang sudah ada tidak ikut terhitung."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'Kas Uji', 'currency_id': cls.env.company.currency_id.id})
        cls.env.user.write({'company_ids': [Command.link(cls.company.id)], 'company_id': cls.company.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        Account = cls.env['account.account']
        make = lambda code, name, kind, **vals: Account.create({'code': code, 'name': name, 'account_type': kind, **vals})
        cls.receivable = make('110001', 'Piutang Uji', 'asset_receivable', reconcile=True)
        cls.payable = make('210001', 'Utang Uji', 'liability_payable', reconcile=True)
        cls.income, cls.expense = make('410001', 'Penjualan Uji', 'income'), make('610001', 'Beban Uji', 'expense')
        cls.equity = make('310001', 'Modal Uji', 'equity')
        journal = lambda code, kind, account=False: cls.env['account.journal'].create({'name': f'Jurnal {code}', 'code': code, 'type': kind, 'company_id': cls.company.id, 'default_account_id': account})
        cls.sales, cls.purchases, cls.bank, cls.misc = journal('KUJ', 'sale', cls.income.id), journal('KUB', 'purchase', cls.expense.id), journal('KUK', 'bank'), journal('KUM', 'general')
        cls.env['ir.default'].set('res.partner', 'property_account_receivable_id', cls.receivable.id, company_id=cls.company.id)
        cls.env['ir.default'].set('res.partner', 'property_account_payable_id', cls.payable.id, company_id=cls.company.id)
        cls.env['purchase.order'].search([('company_id', '=', cls.company.id)]).unlink()
        cls.today = fields.Date.context_today(cls.env['res.partner'])
        cls.customer, cls.vendor = cls.env['res.partner'].create([{'name': 'Pelanggan Kas'}, {'name': 'Pemasok Kas'}])
        cls.Plan = cls.env['clickerp.cash.plan']
        cls.finance = new_test_user(cls.env, 'keuangan_kas', groups='base.group_user,account.group_account_user,account.group_account_manager', company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

    def day(self, offset):
        return self.today + timedelta(days=offset)

    def invoice(self, amount, due, partner=None, move_type='out_invoice', dated=None):
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (partner or (self.customer if move_type.startswith('out') else self.vendor)).id, 'invoice_date': self.day(min(due, 0) if dated is None else dated),
            'invoice_date_due': self.day(due), 'invoice_line_ids': [Command.create({'name': 'Uji', 'quantity': 1, 'price_unit': amount, 'tax_ids': []})]})
        move.action_post()
        return move

    def entry(self, *lines, day=0, journal=None):
        move = self.env['account.move'].create({'journal_id': (journal or self.misc).id, 'date': self.day(day), 'line_ids': [
            Command.create({'name': 'Uji', 'account_id': account.id, 'debit': max(amount, 0), 'credit': max(-amount, 0), 'partner_id': partner and partner.id}) for account, amount, partner in lines]})
        move.action_post()
        return move

    def pay(self, invoice, day):
        side = self.receivable if invoice.is_sale_document() else self.payable
        sign = 1 if invoice.is_sale_document() else -1
        move = self.entry((self.bank.default_account_id, sign * invoice.amount_total, False), (side, -sign * invoice.amount_total, invoice.partner_id), day=day)
        (move.line_ids + invoice.line_ids).filtered(lambda l: l.account_id == side).reconcile()

    def picture(self, weeks=13):
        return self.Plan._picture(self.company, weeks)

    def items(self, kind=None, **kw):
        return [i for i in self.picture(**kw)['items'] if kind in (None, i['kind'])]


@tagged('post_install', '-at_install')
class TestCashForecast(CashCase):

    def test_opening_balance_and_running_total(self):
        self.entry((self.bank.default_account_id, 1000, False), (self.equity, -1000, False))
        self.invoice(300, 10)
        self.invoice(500, 15, move_type='in_invoice')
        weeks = self.picture()['weeks']
        self.assertEqual(len(weeks), 13)
        self.assertEqual([(w['in'], w['out'], w['balance']) for w in weeks[:3]], [(0, 0, 1000), (300, 0, 1300), (0, 500, 800)])
        self.assertEqual(weeks[12]['balance'], 800)
        self.assertEqual((weeks[0]['start'], weeks[1]['start']), (self.today, self.day(7)))

    def test_customer_habit_moves_the_date(self):
        for _i in range(3):
            self.pay(self.invoice(100, -60, dated=-90), -46)      # selalu 14 hari terlambat
        self.invoice(700, 3)
        [item] = self.items('receivable')
        self.assertEqual((item['due'], item['date']), (self.day(3), self.day(17)))

    def test_careful_column_uses_the_slower_habit(self):
        for late in (0, 0, 0, 0, 30, 30):
            self.pay(self.invoice(100, -60, dated=-90), -60 + late)
        self.invoice(700, 3)
        [item] = self.items('receivable')
        self.assertEqual(item['careful'], self.day(33))
        self.assertLess(item['date'], item['careful'])

    def test_overdue_is_not_promised_for_today(self):
        self.invoice(200, -20)
        [item] = self.items('receivable')
        self.assertEqual((item['date'], item['careful'], item['counted']), (self.day(7), self.day(28), True))

    def test_bad_debt_is_listed_but_not_counted(self):
        old = self.invoice(900, -91)
        self.invoice(100, -90)
        picture = self.picture()
        self.assertEqual([(i['res_id'], i['amount']) for i in picture['items'] if not i['counted']], [(old.id, 900)])
        self.assertEqual(sum(w['in'] for w in picture['weeks']), 100)
        self.Plan._get(self.company).overdue_days = 120
        self.assertEqual(sum(w['in'] for w in self.picture()['weeks']), 1000)

    def test_credit_of_a_partner_reduces_the_same_partner(self):
        self.invoice(1000, 5)
        self.entry((self.bank.default_account_id, 400, False), (self.receivable, -400, self.customer))     # sudah dibayar sebagian, belum dicocokkan
        self.assertEqual([(i['kind'], i['amount']) for i in self.items() if i['amount'] > 0], [('receivable', 600)])

    def test_unused_deposit_is_not_income_and_refund_is_paid_back(self):
        self.entry((self.bank.default_account_id, 400, False), (self.receivable, -400, self.customer))
        self.assertFalse(self.items())
        other = self.env['res.partner'].create({'name': 'Pelanggan Retur'})
        self.invoice(150, 0, partner=other, move_type='out_refund')
        self.assertEqual([(i['kind'], i['amount'], i['date']) for i in self.items()], [('refund', -150, self.today)])

    def test_entries_that_cancel_out_are_not_debts(self):
        self.entry((self.payable, -800, False), (self.expense, 800, False), day=-20)
        self.entry((self.payable, 800, False), (self.bank.default_account_id, -800, False), day=-2)
        self.assertFalse(self.items('payable'))

    def test_installments_follow_their_own_dates(self):
        term = self.env['account.payment.term'].create({'name': 'Dua Kali', 'line_ids': [
            Command.create({'value': 'percent', 'value_amount': 40, 'nb_days': 0}), Command.create({'value': 'percent', 'value_amount': 60, 'nb_days': 30})]})
        move = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': self.today, 'invoice_payment_term_id': term.id,
                                                'invoice_line_ids': [Command.create({'name': 'Uji', 'quantity': 1, 'price_unit': 1000, 'tax_ids': []})]})
        move.action_post()
        self.assertEqual([(i['date'], i['amount']) for i in self.items('payable')], [(self.today, -400), (self.day(30), -600)])

    def test_purchase_not_billed_yet(self):
        product = self.env['product.product'].create({'name': 'Barang Kas', 'type': 'consu', 'supplier_taxes_id': []})
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            Command.create({'product_id': product.id, 'product_qty': 10, 'price_unit': 50, 'date_planned': fields.Datetime.to_datetime(self.day(20)), 'tax_ids': []})]})
        self.assertFalse(self.items('purchase'), 'yang belum dikonfirmasi belum pasti')
        order.button_confirm()
        [item] = self.items('purchase')
        self.assertEqual((item['amount'], item['date'], item['res_id']), (-500, self.day(20), order.id))
        self.entry((self.payable, 200, self.vendor), (self.bank.default_account_id, -200, False))       # DP ke pemasok
        self.assertEqual([i['amount'] for i in self.items('purchase')], [-300])

    def test_routine_repeats_and_yields_to_the_bill(self):
        plan = self.Plan._get(self.company)
        start = self.day(5)
        plan.routine_ids = [Command.create({'name': 'Sewa Kantor', 'amount': 250, 'date_next': start, 'repeat': 'month', 'partner_id': self.vendor.id}),
                            Command.create({'name': 'Hibah', 'amount': 90, 'date_next': self.day(2), 'repeat': 'once', 'direction': 'in'})]
        dates = [i['date'] for i in self.items('routine') if i['amount'] == -250]
        self.assertEqual(dates[:3], [start, start + relativedelta(months=1), start + relativedelta(months=2)])
        self.assertEqual([i['date'] for i in self.items('routine') if i['amount'] == 90], [self.day(2)])
        self.invoice(260, 6, move_type='in_invoice')      # tagihan sewanya sudah datang
        self.assertNotIn(start, [i['date'] for i in self.items('routine')])
        self.assertEqual(sum(1 for i in self.items('routine') if i['amount'] == -250), len(dates) - 1)

    def test_old_routine_continues_from_today(self):
        plan = self.Plan._get(self.company)
        plan.routine_ids = [Command.create({'name': 'Internet', 'amount': 10, 'date_next': self.today - relativedelta(months=5), 'repeat': 'month'})]
        self.assertGreaterEqual(min(i['date'] for i in self.items('routine')), self.today)
        plan.routine_ids.date_end = self.today - timedelta(days=1)
        self.assertFalse(self.items('routine'))

    def test_shift_and_leave_out_without_touching_the_document(self):
        move = self.invoice(700, 3)
        page = self.Plan.with_user(self.finance)
        key = self.items('receivable')[0]['key']
        page.shift(key, fields.Date.to_string(self.day(40)))
        [item] = self.items('receivable')
        self.assertEqual((item['date'], item['careful'], item['changed_by']), (self.day(40), self.day(40), self.finance.name))
        page.leave_out(key)
        self.assertFalse(self.items('receivable')[0]['counted'])
        page.restore(key)
        self.assertEqual((self.items('receivable')[0]['date'], self.items('receivable')[0]['changed_by']), (self.day(3), False))
        self.assertEqual(move.invoice_date_due, self.day(3))

    def test_bad_debt_can_be_counted_again(self):
        self.invoice(900, -200)
        self.Plan.with_user(self.finance).shift(self.items()[0]['key'], fields.Date.to_string(self.day(10)))
        self.assertTrue(self.items()[0]['counted'])

    def test_safe_limit_and_first_week_below(self):
        self.entry((self.bank.default_account_id, 1000, False), (self.equity, -1000, False))
        self.invoice(700, 22, move_type='in_invoice')
        plan = self.Plan._get(self.company)
        plan.write({'safe_mode': 'amount', 'safe_amount': 400})
        picture = self.picture()
        self.assertEqual((picture['limit'], picture['lowest'], picture['low_week']), (400, 300, 3))
        plan.safe_amount = 300
        self.assertIsNone(self.picture()['low_week'])

    def test_only_finance_and_management_may_open(self):
        clerk = new_test_user(self.env, 'staf_kas', groups='base.group_user', company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError):
            self.Plan.with_user(clerk).get_page()
        reader = new_test_user(self.env, 'pembaca_kas', groups='base.group_user,account.group_account_readonly', company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.assertFalse(self.Plan.with_user(reader).get_page()['can_edit'])
        self.invoice(10, 1)
        with self.assertRaises(AccessError):
            self.Plan.with_user(reader).leave_out(self.items()[0]['key'])
        self.assertTrue(self.Plan.with_user(self.finance).get_page()['can_edit'])

    def test_page_shows_whole_numbers(self):
        self.invoice(1234.56, 3)
        page = self.Plan.with_user(self.finance).get_page()
        self.assertIn(page['weeks'][0]['in'], ('1.235', '1,235'))        # mata uangnya disebut sekali di atas tabel
        self.assertEqual(page['items'][0]['amount'], f"{self.company.currency_id.symbol} {page['weeks'][0]['in']}")

    def test_same_numbers_for_ai_and_insights(self):
        self.entry((self.bank.default_account_id, 1000, False), (self.equity, -1000, False))
        self.invoice(1200, 8, move_type='in_invoice')
        flow = self.env['clickerp.forecast'].with_user(self.finance).cashflow(4)
        self.assertEqual([w['saldo'] for w in flow['mingguan']], [1000, -200, -200, -200])
        self.assertEqual((flow['saldo_terendah'], flow['minggu_pertama_negatif']), (-200, 1))
        self.assertNotIn('Pemasok Kas', str(flow))
