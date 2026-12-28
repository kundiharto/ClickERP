from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.loan import compute_schedule


@tagged('post_install', '-at_install', 'clickerp_account_loan')
class TestLoanSchedule(TransactionCase):
    def test_annuity_sums_and_zero_remaining(self):
        rows = compute_schedule(12000000, 12, 12, date(2035, 1, 31), 'annuity')
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(r['principal'] for r in rows), 12000000)
        self.assertEqual(rows[-1]['remaining'], 0)
        pays = [round(r['principal'] + r['interest'], 0) for r in rows[:-1]]
        self.assertEqual(len(set(pays)), 1)                      # angsuran tetap
        self.assertAlmostEqual(rows[0]['interest'], 120000.0, places=2)   # 12000000 × 1%
        self.assertEqual(rows[0]['date'], date(2035, 2, 28))

    def test_fixed_principal(self):
        rows = compute_schedule(1200, 12, 12, date(2035, 1, 1), 'fixed_principal')
        self.assertTrue(all(r['principal'] == 100 for r in rows))
        self.assertGreater(rows[0]['interest'], rows[-1]['interest'])
        self.assertEqual(rows[-1]['remaining'], 0)

    def test_zero_interest_and_rounding(self):
        rows = compute_schedule(1000, 0, 3, date(2035, 1, 1), 'annuity')
        self.assertEqual(sum(r['principal'] for r in rows), 1000)
        self.assertTrue(all(r['interest'] == 0 for r in rows))
        self.assertEqual(compute_schedule(1000, 5, 0, date(2035, 1, 1)), [])


@tagged('post_install', '-at_install', 'clickerp_account_loan')
class TestLoan(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.liab = A.create({'name': 'Hutang Bank Uji', 'code': '29990', 'account_type': 'liability_non_current'})
        cls.exp = A.create({'name': 'Beban Bunga Uji', 'code': '69990', 'account_type': 'expense'})
        cls.bank = A.create({'name': 'Bank Uji Pinjaman', 'code': '19990', 'account_type': 'asset_cash'})
        cls.journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)

    def _loan(self, **kw):
        vals = {'name': 'Pinjaman Uji', 'amount': 12000000, 'interest_rate': 12, 'duration': 12, 'date': date(2035, 1, 1), 'journal_id': self.journal.id,
                'loan_account_id': self.liab.id, 'interest_account_id': self.exp.id, 'payment_account_id': self.bank.id}
        vals.update(kw)
        return self.env['account.loan'].create(vals)

    def test_full_flow(self):
        loan = self._loan()
        loan.action_compute()
        self.assertEqual(len(loan.line_ids), 12)
        self.assertEqual(loan.total_payment, loan.total_interest + 12000000)
        loan.action_confirm()
        self.assertEqual(loan.state, 'running')
        moves = self.env['account.move'].search([('loan_id', '=', loan.id)])
        self.assertEqual(len(moves), 13)                          # 1 pencairan + 12 angsuran
        disb = moves.filtered(lambda m: m.ref.startswith('Pencairan'))
        self.assertEqual((disb.state, sum(disb.line_ids.filtered(lambda l: l.account_id == self.bank).mapped('debit'))), ('posted', 12000000))
        self.assertTrue(all(m.state == 'draft' for m in moves - disb))
        self.assertEqual(loan.outstanding, 12000000)
        with self.assertRaises(UserError):
            loan.action_close()                                   # angsuran draf belum diposting
        for m in moves - disb:
            m.action_post()
        loan.invalidate_recordset()
        self.assertEqual(loan.outstanding, 0)
        self.assertEqual(set(loan.line_ids.mapped('state')), {'posted'})
        loan.action_close()
        self.assertEqual(loan.state, 'closed')

    def test_installment_entry_balanced_with_interest_and_principal(self):
        loan = self._loan(duration=6)
        loan.action_confirm()
        first = loan.line_ids[0]
        move = first.move_id
        self.assertEqual(sum(move.line_ids.mapped('debit')), sum(move.line_ids.mapped('credit')))
        self.assertEqual(move.line_ids.filtered(lambda l: l.account_id == self.exp).debit, first.interest)
        self.assertEqual(move.line_ids.filtered(lambda l: l.account_id == self.liab).debit, first.principal)
        self.assertEqual(move.line_ids.filtered(lambda l: l.account_id == self.bank).credit, first.payment)

    def test_cron_posts_only_due(self):
        loan = self._loan(date=date(2019, 1, 1), duration=6)        # semua jatuh tempo di masa lalu
        loan.action_confirm()
        self.env['account.loan']._cron_post_installments()
        self.assertEqual(set(loan.line_ids.mapped('state')), {'posted'})
        future = self._loan(name='Masa Depan', date=date(2040, 1, 1), duration=3)
        future.action_confirm()
        self.env['account.loan']._cron_post_installments()
        self.assertEqual(set(future.line_ids.mapped('state')), {'draft'})

    def test_reset_to_draft_removes_entries(self):
        loan = self._loan(date=date(2041, 1, 1), duration=3)
        loan.action_confirm()
        loan.action_draft()
        self.assertEqual((loan.state, self.env['account.move'].search_count([('loan_id', '=', loan.id)])), ('draft', 0))
        loan.action_confirm()
        loan.line_ids[0].move_id.action_post()
        with self.assertRaises(UserError):
            loan.action_draft()                                   # ada angsuran yang sudah diposting

    def test_reset_to_draft_keeps_the_audit_trail(self):
        """Selama riwayat jurnal tidak boleh dihapus, entri yang pernah diposting dibatalkan dan pinjamannya tetap bisa disusun ulang."""
        self.env.company.restrictive_audit_trail = True
        loan = self._loan(date=date(2041, 1, 1), duration=3)
        loan.action_confirm()
        before = self.env['account.move'].search([('loan_id', '=', loan.id)])
        loan.action_draft()
        self.assertEqual(set(before.exists().mapped('state')) - {'cancel'}, set())
        loan.action_confirm()
        self.assertEqual((loan.state, len(loan.line_ids.move_id & before)), ('running', 0))

    def test_guards(self):
        with self.assertRaises(ValidationError):
            self._loan(amount=0)
        loan = self._loan()
        loan.action_confirm()
        with self.assertRaises(UserError):
            loan.action_compute()
        with self.assertRaises(UserError):
            loan.action_confirm()
        u = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_loan', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['account.loan'].with_user(u).search([])

    def test_analysis_action(self):
        loan = self._loan(duration=4)
        loan.action_confirm()
        act = self.env.ref('clickerp_account_loan.action_loan_analysis')
        self.assertEqual(act.res_model, 'account.loan.line')
        grouped = self.env['account.loan.line']._read_group([('loan_id', '=', loan.id)], ['loan_id'], ['principal:sum'])
        self.assertEqual(round(grouped[0][1], 2), 12000000)
