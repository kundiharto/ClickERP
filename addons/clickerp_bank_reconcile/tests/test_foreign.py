"""Mata uang asing: kurs, selisih kurs, pembayaran sebagian, dan pembatalan yang mengembalikan semuanya."""
from collections import defaultdict
from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

BILL, PAY = date(2032, 3, 1), date(2032, 3, 20)


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile')
class TestForeignReconcile(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.cc = cls.company.currency_id
        Currency = cls.env['res.currency'].with_context(active_test=False)
        cls.fx, cls.fx2 = Currency.search([('name', 'in', ('SGD', 'EUR', 'AUD')), ('id', '!=', cls.cc.id)], limit=2)
        (cls.fx | cls.fx2).active = True
        cls.env['res.currency.rate'].search([('currency_id', 'in', (cls.fx | cls.fx2).ids)]).unlink()
        # Kurs bertanggal D berlaku mulai hari berikutnya.
        for currency, day, value in ((cls.fx, BILL, 16000), (cls.fx, PAY, 16500), (cls.fx2, BILL, 18000), (cls.fx2, PAY, 18000)):
            cls.env['res.currency.rate'].create({'currency_id': currency.id, 'name': day - timedelta(days=1), 'company_id': cls.company.id, 'rate': 1.0 / value})
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        cls.bank_fx = cls.env['account.journal'].create({'name': 'Bank Valas Uji', 'type': 'bank', 'code': 'BVU', 'currency_id': cls.fx.id})
        cls.expense = cls.env['account.account'].search([('account_type', '=', 'expense'), ('company_ids', 'in', cls.company.id)], limit=1)
        Account = cls.env['account.account']
        cls.company.income_currency_exchange_account_id = Account.create({'code': '998101', 'name': 'Laba Kurs Uji', 'account_type': 'income_other'})
        cls.company.expense_currency_exchange_account_id = Account.create({'code': '998102', 'name': 'Rugi Kurs Uji', 'account_type': 'expense'})
        cls.company.clickerp_fx_tolerance = 5
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Valas'})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Valas'})

    # ------------------------------------------------------------------ bantu
    def doc(self, amount, currency=None, move_type='in_invoice'):
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (self.vendor if move_type == 'in_invoice' else self.customer).id, 'invoice_date': BILL, 'date': BILL,
            'currency_id': (currency or self.fx).id, 'invoice_line_ids': [(0, 0, {'name': 'Barang', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        move.action_post()
        return move

    def item(self, move):
        return move.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable'))

    def line(self, amount, journal=None, **vals):
        return self.env['account.bank.statement.line'].create({'journal_id': (journal or self.bank).id, 'date': PAY, 'payment_ref': 'transfer', 'amount': amount, **vals})

    def balances(self):
        """Saldo per akun dari semua jurnal terposting pihak-pihak ini."""
        self.env.flush_all()
        totals = defaultdict(float)
        for aml in self.env['account.move.line'].search([('parent_state', '=', 'posted'), ('date', '>=', BILL), ('company_id', '=', self.company.id)]):
            totals[aml.account_id.id] += aml.balance
        return {key: round(value, 2) for key, value in totals.items() if round(value, 2)}

    def pay(self, line, move, **match):
        matches = [{'aml_id': self.item(move).id, **match}]
        plan = line.clickerp_preview(matches)
        self.assertFalse(plan.get('error'), plan.get('error'))
        line.clickerp_reconcile(matches)
        return plan

    def exchange(self):
        accounts = self.company.income_currency_exchange_account_id | self.company.expense_currency_exchange_account_id
        return round(-sum(self.env['account.move.line'].search([('account_id', 'in', accounts.ids), ('parent_state', '=', 'posted')]).mapped('balance')), 2)

    def check(self, line, move, gain, before):
        """Lunas, selisih kurs masuk ke akunnya, lalu Batalkan mengembalikan semua saldo."""
        self.assertTrue(line.is_reconciled)
        self.assertEqual((self.item(move).amount_residual, self.item(move).amount_residual_currency), (0, 0))
        self.assertEqual(self.exchange(), gain)
        line.clickerp_undo()
        self.assertFalse(line.is_reconciled)
        self.assertEqual(self.balances(), before)
        self.assertEqual(self.exchange(), 0)
        self.assertEqual(abs(self.item(move).amount_residual_currency), move.amount_total)

    # ------------------------------------------------------------------ mata uang sama
    def test_01_same_currency_account(self):
        bill = self.doc(100)
        line = self.line(-100, self.bank_fx)
        before = self.balances()
        plan = self.pay(line, bill)
        self.assertEqual((plan['rows'][0]['amount'], plan['rows'][0]['rate'], plan['rows'][0]['balance'], plan['exchange']), (100, 16500, 1_650_000, -50_000))
        self.check(line, bill, -50_000, before)

    def test_02_company_account_pays_foreign_bill(self):
        """Rekening rupiah membayar tagihan valas: kursnya yang benar-benar dipakai bank, bukan kurs tabel."""
        bill = self.doc(100)
        line = self.line(-1_590_000)
        before = self.balances()
        plan = self.pay(line, bill)
        self.assertEqual((plan['rows'][0]['rate'], plan['exchange'], plan['remainder']), (15_900, 10_000, 0))
        self.check(line, bill, 10_000, before)

    def test_03_customer_pays_foreign_invoice(self):
        invoice = self.doc(100, move_type='out_invoice')
        line = self.line(100, self.bank_fx)
        before = self.balances()
        self.assertEqual(self.pay(line, invoice)['exchange'], 50_000)
        self.check(line, invoice, 50_000, before)

    def test_04_foreign_amount_written_on_the_line(self):
        """Mutasi rupiah yang mencantumkan jumlah valasnya."""
        bill = self.doc(100)
        line = self.line(-1_640_000, foreign_currency_id=self.fx.id, amount_currency=-100)
        before = self.balances()
        self.assertEqual(self.pay(line, bill)['rows'][0]['rate'], 16_400)
        self.check(line, bill, -40_000, before)

    def test_05_partial_payments(self):
        bill = self.doc(100)
        before = self.balances()
        first = self.line(-40, self.bank_fx)
        plan = self.pay(first, bill)
        self.assertEqual((plan['rows'][0]['left'], plan['exchange']), (60, -20_000))
        self.assertTrue(first.is_reconciled)
        self.assertEqual((self.item(bill).amount_residual_currency, self.item(bill).amount_residual, bill.payment_state), (-60, -960_000, 'partial'))
        # sisanya dari rekening rupiah, sebagian lagi
        second = self.line(-492_000)
        self.assertIn('terlalu jauh', second.clickerp_preview([{'aml_id': self.item(bill).id}])['error'])
        self.pay(second, bill, amount=30)
        self.assertEqual(self.item(bill).amount_residual_currency, -30)
        for line in (second, first):
            line.clickerp_undo()
            line.move_id.button_draft()
        self.assertEqual((self.item(bill).amount_residual_currency, self.balances()), (-100, before))

    def test_06_company_bill_paid_from_foreign_account(self):
        bill = self.doc(1_600_000, currency=self.cc)
        line = self.line(-100, self.bank_fx)
        before = self.balances()
        plan = self.pay(line, bill)
        self.assertEqual((plan['rows'][0]['balance'], plan['exchange']), (1_650_000, -50_000))
        self.check(line, bill, -50_000, before)

    def test_07_two_foreign_currencies(self):
        bill = self.doc(100, currency=self.fx2)
        line = self.line(-110, self.bank_fx)   # 110 × 16.500 = 1.815.000, nilai bukunya 1.800.000
        before = self.balances()
        self.assertEqual(self.pay(line, bill)['exchange'], -15_000)
        self.check(line, bill, -15_000, before)

    def test_08_two_bills_one_transfer(self):
        first, second = self.doc(100), self.doc(50)
        line = self.line(-2_460_000)
        before = self.balances()
        line.clickerp_reconcile([{'aml_id': self.item(first).id}, {'aml_id': self.item(second).id}])
        self.assertTrue(line.is_reconciled)
        self.assertEqual({first.payment_state, second.payment_state} - {'paid', 'in_payment'}, set())
        self.assertEqual(self.exchange(), -60_000)
        line.clickerp_undo()
        self.assertEqual(self.balances(), before)

    # ------------------------------------------------------------------ yang tersisa dan yang ditolak
    def test_10_remainder_and_writeoff(self):
        bill = self.doc(100)
        line = self.line(-103, self.bank_fx)
        plan = line.clickerp_preview([{'aml_id': self.item(bill).id}])
        self.assertEqual((plan['remainder'], plan['currency']), (-3, self.fx.name))
        line.clickerp_reconcile([{'aml_id': self.item(bill).id}], {'account_id': self.expense.id, 'label': 'Biaya bank'})
        self.assertTrue(line.is_reconciled)
        fee = line.move_id.line_ids.filtered(lambda l: l.account_id == self.expense)
        self.assertEqual((fee.amount_currency, fee.balance), (3, 49_500))
        self.assertAlmostEqual(sum(line.move_id.line_ids.mapped('balance')), 0)

    def test_11_remainder_stays_open(self):
        bill = self.doc(100)
        line = self.line(-103, self.bank_fx)
        line.clickerp_reconcile([{'aml_id': self.item(bill).id}])
        self.assertFalse(line.is_reconciled)
        self.assertEqual(abs(line.amount_residual), 3)
        line.clickerp_set_account(self.expense.id)
        self.assertTrue(line.is_reconciled)

    def test_12_refusals(self):
        bill = self.doc(100)
        line = self.line(-1_200_000)
        with self.assertRaisesRegex(UserError, 'terlalu jauh'):
            line.clickerp_reconcile([{'aml_id': self.item(bill).id}])
        near = self.line(-1_650_000)
        with self.assertRaisesRegex(UserError, 'selisih kurs'):
            near.clickerp_reconcile([{'aml_id': self.item(bill).id}], {'account_id': self.expense.id})
        with self.assertRaisesRegex(UserError, 'tidak punya sisa'):
            self.line(1_650_000).clickerp_reconcile([{'aml_id': self.item(bill).id}])
        self.assertEqual(self.item(bill).amount_residual_currency, -100)

    def test_13_suggestions_but_never_automatic(self):
        bill = self.doc(100)
        same, cross, other = self.line(-100, self.bank_fx), self.line(-1_655_000), self.line(-100)
        self.assertEqual(same.clickerp_suggest()[0]['id'], self.item(bill).id)
        self.assertEqual(same.clickerp_suggest()[0]['residual_currency'], -100)
        self.assertIn(self.item(bill).id, [s['id'] for s in cross.clickerp_suggest()])
        self.assertNotIn(self.item(bill).id, [s['id'] for s in other.clickerp_suggest()], '100 rupiah bukan 100 dolar')
        same.payment_ref = cross.payment_ref = bill.name
        planned = {row['id'] for row in self.env['account.bank.statement.line'].clickerp_auto_preview()}
        self.assertFalse(planned & {same.id, cross.id})

    def test_14_model_on_foreign_line(self):
        model = self.env['account.reconcile.model'].create({'name': 'Biaya Valas', 'rule_type': 'reco_model', 'trigger': 'manual', 'line_ids': [
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage', 'amount_string': '30', 'label': 'A'}),
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage', 'amount_string': '100', 'label': 'B'})]})
        line = self.line(-9.99, self.bank_fx)
        line.clickerp_apply_model(model.id)
        self.assertTrue(line.is_reconciled)
        self.assertAlmostEqual(sum(line.move_id.line_ids.mapped('balance')), 0)
