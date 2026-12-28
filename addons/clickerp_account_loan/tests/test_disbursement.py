from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_loan', 'clickerp_loan_disbursement')
class TestLoanDisbursement(TransactionCase):
    """Uang pinjaman yang masuk dibukukan tepat sekali ke akun utangnya (LOAN-01)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.liab = A.create({'name': 'Utang Bank Cair', 'code': '29970', 'account_type': 'liability_non_current'})
        cls.exp = A.create({'name': 'Bunga Cair', 'code': '69970', 'account_type': 'expense'})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'Bank Cair', 'code': 'BCR', 'type': 'bank'})
        cls.bank = cls.bank_journal.default_account_id
        cls.general = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.user = new_test_user(cls.env, 'akuntan_cair', groups='base.group_user,account.group_account_user')
        cls._mutation(5000, day=date(2034, 12, 1))   # banknya memang memakai mutasi

    @classmethod
    def _mutation(cls, amount, day=date(2035, 1, 3), text='PENCAIRAN KREDIT'):
        return cls.env['account.bank.statement.line'].create({'journal_id': cls.bank_journal.id, 'date': day, 'amount': amount, 'payment_ref': text})

    def _loan(self, confirm=True, **kw):
        loan = self.env['account.loan'].with_user(self.user).create({
            'name': 'Kredit Modal Kerja', 'amount': 12000000, 'interest_rate': 12, 'duration': 12, 'date': date(2035, 1, 1), 'journal_id': self.general.id,
            'loan_account_id': self.liab.id, 'interest_account_id': self.exp.id, 'payment_account_id': self.bank.id, **kw})
        if confirm:
            loan.action_confirm()
        return loan

    def _owed(self):
        return -sum(self.env['account.move.line'].search([('account_id', '=', self.liab.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    def test_sign_disappears_once_the_mutation_is_booked(self):
        loan = self._loan()
        self.assertTrue(loan.disbursement_pending)
        self.assertEqual(loan.disbursement_note, 'Pencairan belum dicatat')
        self.assertEqual(self._owed(), 0, 'belum ada uang masuk yang dibukukan')
        self.assertFalse(loan.disbursement_mutation_ids)
        other, right = self._mutation(11000000), self._mutation(12000000)
        out = self._mutation(-12000000)
        loan.invalidate_recordset()
        self.assertEqual(loan.disbursement_mutation_ids, right)
        self.assertNotIn(other | out, loan.disbursement_mutation_ids)
        right.with_user(self.user).with_context(loan_id=loan.id).action_book_loan_disbursement()
        loan.invalidate_recordset()
        self.assertFalse(loan.disbursement_pending or loan.disbursement_note or loan.disbursement_mutation_ids)
        self.assertTrue(right.is_reconciled)
        self.assertEqual((self._owed(), right.move_id.loan_id), (12000000, loan))
        with self.assertRaisesRegex(UserError, 'sudah dicatat'):
            self._mutation(12000000).with_user(self.user).with_context(loan_id=loan.id).action_book_loan_disbursement()

    def test_booking_from_the_bank_screen_counts_too(self):
        loan, twin = self._loan(), self._loan(name='Kredit Kembar', date=date(2035, 1, 2))
        self._mutation(12000000).clickerp_set_account(self.liab.id)
        (loan | twin).invalidate_recordset()
        self.assertEqual((loan.disbursement_pending, twin.disbursement_pending), (False, True), 'satu uang masuk hanya untuk satu pinjaman')
        line = self.env['account.bank.statement.line'].search([('move_id.line_ids.account_id', '=', self.liab.id)])
        line.action_undo_reconciliation()
        loan.invalidate_recordset()
        self.assertTrue(loan.disbursement_pending, 'pembukuan yang dibatalkan memunculkan tandanya lagi')

    def test_disbursement_in_two_transfers(self):
        loan = self._loan()
        self._mutation(4000000).clickerp_set_account(self.liab.id)
        loan.invalidate_recordset()
        self.assertTrue(loan.disbursement_pending)
        self._mutation(8000000).clickerp_set_account(self.liab.id)
        loan.invalidate_recordset()
        self.assertFalse(loan.disbursement_pending)

    def test_installment_is_never_taken_for_the_disbursement(self):
        loan = self._loan(duration=1, interest_rate=0, date=date(2019, 1, 1))
        self.env['account.loan']._cron_post_installments()
        self.assertEqual(loan.line_ids.state, 'posted')
        loan.invalidate_recordset()
        self.assertTrue(loan.disbursement_pending)
        back = loan.line_ids.move_id._reverse_moves()   # angsuran yang dibalik mengkredit akun utang sebesar pinjamannya
        back.action_post()
        loan.invalidate_recordset()
        self.assertTrue(loan.disbursement_pending)

    def test_without_mutation_the_entry_is_made_as_before(self):
        """Rekening yang tidak memakai mutasi bank: Validasi tetap membukukan pencairannya."""
        cash = self.env['account.account'].create({'name': 'Kas Cair', 'code': '19970', 'account_type': 'asset_cash'})
        loan = self._loan(payment_account_id=cash.id)
        self.assertFalse(loan.disbursement_pending)
        self.assertEqual(self._owed(), 12000000)
        entry = self.env['account.move'].search([('loan_id', '=', loan.id), ('ref', '=', 'Pencairan Kredit Modal Kerja')])
        entry._reverse_moves()._post()
        loan.invalidate_recordset()
        self.assertTrue(loan.disbursement_pending, 'entri pencairan yang dibalik berarti belum dicatat')

    def test_record_without_mutation(self):
        loan = self._loan()
        loan.action_book_disbursement()
        self.assertFalse(loan.disbursement_pending)
        self.assertEqual(self._owed(), 12000000)
        with self.assertRaises(UserError):
            loan.action_book_disbursement()

    def test_money_already_booked_is_not_booked_again(self):
        self._mutation(12000000).clickerp_set_account(self.liab.id)
        cash = self.env['account.account'].create({'name': 'Kas Cair', 'code': '19970', 'account_type': 'asset_cash'})
        loan = self._loan(payment_account_id=cash.id)
        self.assertFalse(loan.disbursement_pending)
        self.assertEqual(self._owed(), 12000000)

    def test_old_loan_can_be_marked_done(self):
        loan = self._loan()
        loan.action_disbursement_before()
        self.assertFalse(loan.disbursement_pending)
        old = self._loan(confirm=False, name='Kredit Lama', disbursement_before=True, payment_account_id=self.liab.copy({'code': '19971', 'account_type': 'asset_cash'}).id)
        old.action_confirm()
        self.assertFalse(old.disbursement_pending)
        self.assertEqual(self._owed(), 0, 'yang sudah ada di saldo awal tidak dibukukan lagi')

    def test_back_to_draft_keeps_the_bank_mutation(self):
        loan, line = self._loan(), self._mutation(12000000)
        line.with_user(self.user).with_context(loan_id=loan.id).action_book_loan_disbursement()
        loan.action_draft()
        self.assertTrue(line.exists())
        self.assertFalse(line.is_reconciled or line.move_id.loan_id)
        self.assertEqual((loan.state, self._owed()), ('draft', 0))

    def test_screen_and_filter(self):
        loan = self._loan()
        self._mutation(12000000)
        with Form(loan) as form:
            self.assertEqual(len(form.disbursement_mutation_ids), 1)
        Loan = self.env['account.loan'].with_user(self.user)
        self.assertIn(loan, Loan.search([('disbursement_pending', '=', True)]))
        self.assertNotIn(loan, Loan.search([('disbursement_pending', '=', False)]))
        rules = self.env['clickerp.guide.rule'].search([('code', '=', 'guide_loan_disbursement')])
        self.assertEqual(len(rules), 1)
        self.assertFalse(rules.highlight_buttons, 'menyorot “Catat Tanpa Mutasi” menggiring ke pencatatan ganda selagi mutasinya bisa dicocokkan')
