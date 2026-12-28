from datetime import timedelta

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import D, MoneyCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestBooking(MoneyCommon):
    """Jurnal contoh dari rancangan akuntansi: uang tak dikenal bukan pendapatan, dan salah transfer tidak memakai nota kredit."""

    def _receivable(self):
        return self.andal.property_account_receivable_id

    def test_unknown_money_stays_in_suspense(self):
        suspense = self.journal.suspense_account_id
        before = self._balances(suspense, self.income, self.journal.default_account_id)
        case = self._case(self._in(5000000))
        case.action_investigate()
        after = self._balances(suspense, self.income, self.journal.default_account_id)
        self.assertEqual([b - a for a, b in zip(before, after)], [-5000000, 0, 5000000])

    def test_parked_for_closing_then_found(self):
        """Tutup buku memindahkannya ke liabilitas; setelah pemiliknya ketemu, jurnal baru memindahkannya tanpa menyentuh bulan lama."""
        line = self._in(5000000, 'TANPA NAMA', D)
        case = self._case(line)
        case.action_park()
        self.assertTrue(line.is_reconciled, 'mutasinya tidak lagi menahan tutup buku')
        self.assertEqual((case.state, case.open_amount, self._balances(self.pool)), ('new', 5000000, [-5000000]))
        self._owner(case, self.andal, 'credit')
        self.assertEqual((case.state, self._balances(self.pool)), ('closed', [0]))
        self.assertEqual((case.sudo().reclass_move_id.date, case.sudo().reclass_move_id.state, line.move_id.date), (self.today, 'posted', D))
        credit = case.sudo().reclass_move_id.line_ids.filtered(lambda aml: aml.account_id == self._receivable())
        self.assertEqual((credit.partner_id, credit.amount_residual), (self.andal, -5000000))

    def test_wrong_transfer_becomes_a_deposit(self):
        notes = self.env['account.move'].search_count([('move_type', '=', 'out_refund')])
        case = self._case(self._in(5000000, 'SALAH KIRIM'))
        self._owner(case, self.andal, 'deposit')
        held = case.statement_line_id.move_id.line_ids.filtered(lambda aml: aml.account_id == self.deposit)
        self.assertEqual((case.state, case.open_amount, held.partner_id, held.balance), ('identified', 5000000, self.andal, -5000000))
        self.assertEqual(self.env['account.move'].search_count([('move_type', '=', 'out_refund')]), notes, 'tidak ada nota kredit')
        self.assertFalse(case.statement_line_id.move_id.line_ids.tax_ids)
        back = self._in(-5000000, 'KEMBALIKAN', D + timedelta(days=1))
        back.clickerp_reconcile([{'aml_id': held.id}])
        self.assertEqual((case.state, self._balances(self.deposit)), ('closed', [0]), 'selesai setelah uangnya benar-benar keluar')

    def test_credit_from_suspense(self):
        case = self._case(self._in(700000, 'TANPA NAMA'))
        self._owner(case, self.andal, 'credit')
        credit = case.statement_line_id.move_id.line_ids.filtered(lambda aml: aml.account_id == self._receivable())
        self.assertEqual((case.state, credit.partner_id, credit.amount_residual), ('closed', self.andal, -700000))

    def test_booked_owner_is_not_replaced(self):
        case = self._case(self._in(700000, 'SALAH KIRIM'))
        self._owner(case, self.andal, 'deposit')
        with self.assertRaisesRegex(UserError, 'sudah dibukukan'):
            self._owner(case, self.bintang, 'credit')
        with self.assertRaisesRegex(UserError, 'sudah dibukukan'):
            case.action_clear_owner()
        case.statement_line_id.clickerp_undo()
        self._owner(case, self.bintang, 'credit')
        self.assertEqual((case.partner_id, case.state), (self.bintang, 'closed'))

    def test_income_without_invoice_needs_a_reason(self):
        line = self._in(900000, 'TANPA NAMA').with_user(self.staff)
        with self.assertRaisesRegex(UserError, 'pendapatan tanpa faktur'):
            line.clickerp_set_account(self.income.id)
        self.assertFalse(line.is_reconciled)
        line.clickerp_set_account(self.income.id, 'Penjualan kardus bekas')
        event = self.Event.search([('action', '=', 'income_without_invoice')], limit=1)
        self.assertEqual((line.is_reconciled, event.res_id, event.user_id), (True, line.id, self.staff))
        self.assertIn('kardus bekas', event.payload)

    def test_rules_and_invoices_are_not_asked(self):
        model = self.env['account.reconcile.model'].create({'name': 'Bunga uji', 'line_ids': [Command.create({'account_id': self.income.id, 'amount_type': 'percentage', 'amount_string': '100', 'label': ''})]})
        interest = self._in(1234, 'BUNGA')
        interest.clickerp_apply_model(model.id)
        self.assertTrue(interest.is_reconciled)
        invoice, line = self._inv(self.andal, 100000), self._in(100500)
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}], {'account_id': self.income.id})
        self.assertTrue(line.is_reconciled, 'pembulatan pada faktur tidak ditanya')

    def test_foreign_currency(self):
        usd = self.env['res.currency'].with_context(active_test=False).create({'name': 'XDU', 'symbol': 'X', 'rate_ids': [(0, 0, {'name': '2030-01-01', 'inverse_company_rate': 16000})]})
        case = self._case(self._in(1600000, 'VALAS', foreign_currency_id=usd.id, amount_currency=100))
        self.assertEqual((case.currency_id, case.amount, case.open_amount), (usd, 100, 100))
        self._owner(case, self.andal, 'deposit')
        held = case.statement_line_id.move_id.line_ids.filtered(lambda aml: aml.account_id == self.deposit)
        self.assertEqual((held.currency_id, held.amount_currency, held.balance), (usd, -100, -1600000))

    def test_accounts_must_fit(self):
        with self.assertRaisesRegex(ValidationError, 'berjenis Utang'):
            self.company.money_deposit_account_id = self.pool
        with self.assertRaisesRegex(ValidationError, 'Liabilitas Lancar'):
            self.company.money_unidentified_account_id = self.income
        self.company.write({'money_unidentified_account_id': False, 'money_deposit_account_id': False})
        case = self._case(self._in(700000, 'TANPA NAMA'))
        with self.assertRaisesRegex(UserError, 'belum dipilih'):
            case.action_park()
        with self.assertRaisesRegex(UserError, 'belum dipilih'):
            self._owner(case, self.andal, 'deposit')
