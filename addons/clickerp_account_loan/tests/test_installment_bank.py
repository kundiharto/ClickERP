from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_loan', 'clickerp_loan_installment')
class TestLoanInstallmentBank(TransactionCase):
    """Angsuran lewat rekening bermutasi dibukukan tepat sekali (LOAN-02)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.liab = A.create({'name': 'Utang Bank Angsur', 'code': '29960', 'account_type': 'liability_non_current'})
        cls.exp = A.create({'name': 'Bunga Angsur', 'code': '69960', 'account_type': 'expense'})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'Bank Angsur', 'code': 'BAN', 'type': 'bank'})
        cls.bank = cls.bank_journal.default_account_id
        cls.general = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.user = new_test_user(cls.env, 'akuntan_angsur', groups='base.group_user,account.group_account_user')
        cls.start = date(2019, 1, 1)
        cls._mutation(5000, day=date(2018, 12, 1))   # banknya memang memakai mutasi

    @classmethod
    def _mutation(cls, amount, day=date(2019, 2, 3), text='ANGSURAN KREDIT'):
        return cls.env['account.bank.statement.line'].create({'journal_id': cls.bank_journal.id, 'date': day, 'amount': amount, 'payment_ref': text})

    def _loan(self, **kw):
        loan = self.env['account.loan'].with_user(self.user).create({
            'name': 'Kredit Mesin', 'amount': 12000000, 'interest_rate': 12, 'duration': 3, 'date': self.start, 'journal_id': self.general.id, 'method': 'fixed_principal',
            'loan_account_id': self.liab.id, 'interest_account_id': self.exp.id, 'payment_account_id': self.bank.id, 'disbursement_before': True, **kw})
        loan.action_confirm()
        return loan

    def _cron(self):
        self.env['account.loan']._cron_post_installments()
        self.env.invalidate_all()

    def _balance(self, account):
        return sum(self.env['account.move.line'].search([('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    def _match(self, loan, mutation):
        mutation.with_user(self.user).with_context(loan_id=loan.id).action_book_loan_installment()
        self.env.invalidate_all()

    # ------------------------------------------------------------------ menunggu
    def test_due_installment_waits_for_the_mutation(self):
        loan = self._loan()
        self._cron()
        self.assertEqual(self._balance(self.liab), 0, 'mutasinya nanti membukukannya; entri terjadwal akan membuatnya dua kali')
        self.assertEqual(set(loan.line_ids.mapped('state')), {'waiting'})
        self.assertEqual(loan.outstanding, 12000000)
        self.assertTrue(loan.installment_pending)
        self.assertIn('3 angsuran menunggu mutasi bank', loan.installment_note)

    def test_cash_and_transit_account_post_as_before(self):
        A = self.env['account.account']
        for code, name in (('19960', 'Kas Angsur'), ('19961', 'Dana Dalam Perjalanan Uji')):
            account = A.create({'name': name, 'code': code, 'account_type': 'asset_cash'})
            loan = self._loan(name=name, payment_account_id=account.id)
            self._cron()
            self.assertEqual(set(loan.line_ids.mapped('state')), {'posted'})
            self.assertFalse(loan.installment_pending)
            self.assertEqual(loan.outstanding, 0)

    def test_already_posted_installment_is_left_alone(self):
        loan = self._loan()
        first = loan.line_ids[0]
        first.action_book_without_mutation()
        entry = first.move_id
        self._cron()
        mutation = self._mutation(-first.payment)
        mutation.with_user(self.user).clickerp_set_account(self.liab.id)
        self._cron()
        self.assertEqual((first.move_id, first.state, entry.state), (entry, 'posted', 'posted'))
        self.assertFalse(mutation.move_id.loan_id)

    # ------------------------------------------------------------------ mencocokkan
    def test_matching_books_principal_and_interest_once(self):
        loan = self._loan()
        self._cron()
        first, draft = loan.line_ids[0], loan.line_ids[0].move_id
        other, right, incoming = self._mutation(-first.payment - 1), self._mutation(-first.payment), self._mutation(first.payment)
        self.env.invalidate_all()
        self.assertEqual(loan.installment_mutation_ids, right)
        self.assertNotIn(other | incoming, loan.installment_mutation_ids)
        before = self._balance(self.bank)
        self._match(loan, right)
        self.assertFalse(draft.exists(), 'entri drafnya tidak boleh bisa diposting juga')
        self.assertEqual((first.move_id, first.state, right.move_id.loan_id), (right.move_id, 'posted', loan))
        self.assertTrue(right.is_reconciled)
        self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (first.principal, first.interest))
        self.assertEqual(self._balance(self.bank), before, 'uangnya sudah keluar saat mutasinya diimpor')
        self.assertEqual(loan.outstanding, 12000000 - first.principal)
        self._cron()
        self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (first.principal, first.interest))
        with self.assertRaises(UserError):
            self._match(loan, right)

    def test_each_mutation_takes_the_installment_of_its_month(self):
        """Angsuran tetap: jumlahnya sama tiap bulan, jadi tanggal mutasi yang menentukan bulannya."""
        loan = self._loan(method='annuity')
        self._cron()
        jan, feb, _mar = loan.line_ids
        self.assertEqual(jan.payment, feb.payment)
        self._match(loan, self._mutation(-feb.payment, day=date(2019, 3, 2)))
        self.assertEqual((jan.state, feb.state), ('waiting', 'posted'))
        self._match(loan, self._mutation(-jan.payment, day=date(2019, 2, 2)))
        self.assertEqual(jan.state, 'posted')

    def test_mutation_before_the_due_date(self):
        """Jatuh tempo besok, bank sudah mendebit hari ini."""
        today = fields.Date.context_today(self.env.user)
        loan = self._loan(date=today + timedelta(days=2) - (date(2019, 3, 1) - date(2019, 2, 1)), duration=1)
        line = loan.line_ids
        line.date = line.move_id.date = today + timedelta(days=2)
        mutation = self._mutation(-line.payment, day=today)
        self.env.invalidate_all()
        self.assertEqual(loan.installment_mutation_ids, mutation)
        self._match(loan, mutation)
        self.assertEqual(loan.outstanding, 0)

    def test_without_mutation(self):
        loan = self._loan()
        self._cron()
        first = loan.line_ids[0]
        mutation = self._mutation(-first.payment)
        self.env.invalidate_all()
        loan.action_book_installments()          # semua yang menunggu, kecuali yang mutasinya sudah ada
        self.assertEqual(loan.line_ids.mapped('state'), ['waiting', 'posted', 'posted'])
        self.assertEqual(loan.installment_mutation_ids, mutation)
        with self.assertRaisesRegex(UserError, 'Cocokkan'):
            loan.action_book_installments()
        first.action_book_without_mutation()
        self.assertEqual((loan.outstanding, self._balance(self.liab), loan.installment_pending), (0, 12000000, False))
        loan.action_close()
        self.assertEqual(loan.state, 'closed')

    def test_already_in_the_books(self):
        """Angsuran yang sudah ada di pembukuan dengan jumlah lain (mis. bunga mengambang) ditutup tanpa entri baru."""
        loan = self._loan()
        self._cron()
        first, draft = loan.line_ids[0], loan.line_ids[0].move_id
        first.action_mark_booked()
        self.assertFalse(draft.exists())
        self.assertEqual((first.state, self._balance(self.liab), loan.outstanding), ('before', 0, 8000000))
        self._cron()
        self.assertEqual((first.state, self._balance(self.liab)), ('before', 0))

    def test_draft_entry_cannot_be_posted_around_the_loan(self):
        """Memposting massal entri draf di akhir bulan akan mencatat uangnya sebelum mutasinya datang."""
        loan = self._loan()
        with self.assertRaisesRegex(UserError, 'mutasi bank'):
            loan.line_ids[0].move_id.with_user(self.user).action_post()

    # ------------------------------------------------------------------ dibukukan langsung dari Rekonsiliasi
    def test_split_booked_by_hand_is_recognised(self):
        loan = self._loan()
        self._cron()
        first, draft = loan.line_ids[0], loan.line_ids[0].move_id
        model = self.env['account.reconcile.model'].create({'name': 'Angsuran', 'line_ids': [
            (0, 0, {'account_id': self.liab.id, 'amount_type': 'fixed', 'amount_string': str(-first.principal), 'label': 'Pokok'}),
            (0, 0, {'account_id': self.exp.id, 'amount_type': 'percentage', 'amount_string': '100', 'label': 'Bunga'})]})
        mutation = self._mutation(-first.payment)
        mutation.with_user(self.user).clickerp_apply_model(model.id)
        self.env.invalidate_all()
        self.assertEqual((first.move_id, first.state), (mutation.move_id, 'posted'))
        self.assertFalse(draft.exists())
        self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (first.principal, first.interest))

    def test_whole_amount_booked_to_the_debt_is_split(self):
        """Seluruh angsuran dibukukan ke akun utang: jumlahnya persis satu angsuran, jadi bunganya dipisahkan."""
        loan = self._loan()
        self._cron()
        first = loan.line_ids[0]
        mutation = self._mutation(-first.payment)
        mutation.with_user(self.user).clickerp_set_account(self.liab.id)
        self.env.invalidate_all()
        self.assertEqual((first.state, first.move_id), ('posted', mutation.move_id))
        self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (first.principal, first.interest))

    def test_nothing_is_guessed_between_two_loans(self):
        loan, twin = self._loan(), self._loan(name='Kredit Kembar')
        self._cron()
        mutation = self._mutation(-loan.line_ids[0].payment)
        mutation.with_user(self.user).clickerp_set_account(self.liab.id)
        self._cron()
        self.assertEqual({loan.line_ids[0].state, twin.line_ids[0].state}, {'waiting'})
        self.assertEqual((loan.installment_mutation_ids, twin.installment_mutation_ids), (mutation, mutation), 'orang yang memilih pinjamannya')
        self._match(twin, mutation)
        self.assertEqual((loan.line_ids[0].state, twin.line_ids[0].state), ('waiting', 'posted'))
        self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (twin.line_ids[0].principal, twin.line_ids[0].interest))
        self.assertFalse(loan.installment_mutation_ids)

    def test_locked_period_does_not_stop_the_daily_job(self):
        """Jumlahnya baru jelas milik satu pinjaman setelah periodenya dikunci: tetap menunggu orang, pinjaman lain tetap diproses."""
        loan, twin = self._loan(), self._loan(name='Kredit Kembar')
        cash = self.env['account.account'].create({'name': 'Kas Kunci', 'code': '19962', 'account_type': 'asset_cash'})
        self._cron()
        self._mutation(-loan.line_ids[0].payment).with_user(self.user).clickerp_set_account(self.liab.id)
        twin.line_ids.action_mark_booked()
        for rest in self.env['account.bank.statement.line'].search([('is_reconciled', '=', False), ('company_id', '=', self.env.company.id), ('date', '<', date(2020, 1, 1))]):
            rest.clickerp_set_account(self.exp.id)      # inti hanya mau mengunci periode yang mutasinya sudah selesai
        self.env.company.fiscalyear_lock_date = date(2019, 12, 31)
        other = self._loan(name='Kredit Kas', payment_account_id=cash.id, date=date(2020, 1, 1))
        self._cron()
        self.assertEqual((loan.line_ids[0].state, other.line_ids[0].state), ('waiting', 'posted'))
        self.assertTrue(loan.installment_mutation_ids)

    def test_unrelated_payment_to_the_debt_is_not_taken(self):
        loan = self._loan()
        self._cron()
        self._mutation(-1500000).with_user(self.user).clickerp_set_account(self.liab.id)
        self._cron()
        self.assertEqual(set(loan.line_ids.mapped('state')), {'waiting'})

    # ------------------------------------------------------------------ dibatalkan
    def test_undoing_the_match_waits_again(self):
        loan = self._loan(duration=1)
        self._cron()
        line = loan.line_ids
        for undo in (lambda m: m.with_user(self.user).clickerp_undo(), lambda m: m.unlink()):
            mutation = self._mutation(-line.payment)
            self._match(loan, mutation)
            loan.action_close()
            undo(mutation)
            self.env.invalidate_all()
            self.assertEqual((line.state, line.move_id.state, loan.state, loan.outstanding), ('waiting', 'draft', 'running', 12000000))
            self.assertEqual((self._balance(self.liab), self._balance(self.exp)), (0, 0))
            self.assertEqual(sum(line.move_id.line_ids.mapped('debit')), line.payment)
            if mutation.exists():
                self.assertFalse(mutation.move_id.loan_id)
                mutation.unlink()

    def test_matched_installment_blocks_back_to_draft(self):
        loan = self._loan()
        self._cron()
        self._match(loan, self._mutation(-loan.line_ids[0].payment))
        with self.assertRaises(UserError):
            loan.action_draft()
        loan.line_ids[0].move_id.statement_line_id.action_undo_reconciliation()
        loan.action_draft()
        self.assertEqual((loan.state, self.env['account.move'].search_count([('loan_id', '=', loan.id)])), ('draft', 0))

    def test_installment_is_not_the_disbursement(self):
        loan = self._loan(disbursement_before=False)
        self._cron()
        self._match(loan, self._mutation(-loan.line_ids[0].payment))
        self.assertTrue(loan.disbursement_pending)

    # ------------------------------------------------------------------ pengingat dan layar
    def test_reminder_comes_once(self):
        self.env.company.clickerp_loan_wait_days = 5
        today = fields.Date.context_today(self.env.user)
        loan = self._loan(duration=1)
        loan.line_ids.date = loan.line_ids.move_id.date = today - timedelta(days=4)
        self._cron()
        self.assertFalse(loan.activity_ids)
        loan.line_ids.date = loan.line_ids.move_id.date = today - timedelta(days=6)
        self._cron()
        self.assertEqual((len(loan.activity_ids), loan.activity_ids.user_id), (1, self.user))
        loan.activity_ids.unlink()
        self._cron()
        self.assertFalse(loan.activity_ids, 'satu angsuran diingatkan sekali saja')
        loan.line_ids.reminded = False
        self._cron()
        self._match(loan, self._mutation(-loan.line_ids.payment, day=today))
        self.assertFalse(loan.activity_ids, 'tugasnya selesai sendiri begitu mutasinya dicocokkan')

    def test_reminder_can_be_turned_off(self):
        self.env.company.clickerp_loan_wait_days = 0
        loan = self._loan()
        self._cron()
        self.assertFalse(loan.activity_ids)

    def test_month_closing_still_shows_the_waiting_installment(self):
        if 'clickerp.closing' not in self.env:
            self.skipTest('Penutupan pembukuan tidak terpasang')
        loan = self._loan()
        self._cron()
        waiting = self.env['account.move'].search([('loan_id', '=', loan.id), ('state', '=', 'draft'), ('date', '<=', date(2019, 12, 31))])
        self.assertEqual(len(waiting), 3)

    def test_screen_filter_and_guide(self):
        loan = self._loan()
        self._cron()
        self._mutation(-loan.line_ids[0].payment)
        with Form(loan) as form:
            self.assertEqual(len(form.installment_mutation_ids), 1)
        Loan = self.env['account.loan'].with_user(self.user)
        self.assertIn(loan, Loan.search([('installment_pending', '=', True)]))
        self.assertNotIn(loan, Loan.search([('installment_pending', '=', False)]))
        rule = self.env['clickerp.guide.rule'].search([('code', '=', 'guide_loan_installment')])
        self.assertEqual(len(rule), 1)
        self.assertFalse(rule.highlight_buttons, 'menyorot “Catat Tanpa Mutasi” menggiring ke pencatatan ganda selagi mutasinya bisa dicocokkan')
