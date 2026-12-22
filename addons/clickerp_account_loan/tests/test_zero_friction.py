from datetime import date

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_loan', 'zf1')
class TestLoanZeroFriction(TransactionCase):
    """Akun pinjaman terisi dari pinjaman terakhir dan baru wajib saat validasi (ZF-025)."""

    def test_accounts_required_on_confirm_and_remembered(self):
        A = self.env['account.account']
        accs = {'loan_account_id': A.create({'name': 'Hutang ZF', 'code': '29981', 'account_type': 'liability_non_current'}).id,
                'interest_account_id': A.create({'name': 'Bunga ZF', 'code': '69981', 'account_type': 'expense'}).id,
                'payment_account_id': A.create({'name': 'Bank ZF', 'code': '19981', 'account_type': 'asset_cash'}).id}
        Loan = self.env['account.loan']
        Loan.search([]).filtered(lambda l: l.state == 'draft').unlink()
        draft = Loan.create({'name': 'Draf', 'amount': 1000, 'interest_rate': 12, 'date': date(2035, 1, 1), **dict.fromkeys(accs, False)})
        with self.assertRaisesRegex(UserError, 'Akun Hutang Pinjaman'):
            draft.action_confirm()
        draft.write(accs)
        draft.action_confirm()
        self.assertEqual(draft.state, 'running')
        nxt = Loan.create({'name': 'Berikutnya', 'amount': 500, 'interest_rate': 12})
        self.assertEqual({k: nxt[k].id for k in accs}, accs)
