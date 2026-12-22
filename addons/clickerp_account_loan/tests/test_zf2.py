from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_loan', 'zf2')
class TestLoanSmartFill(TransactionCase):
    """Pinjaman memakai fondasi SmartFill: tingkat kolom, kelengkapan per tahap, preset (ZF-042/043)."""

    def test_stage_and_preset(self):
        Loan = self.env['account.loan']
        self.assertEqual(set(Loan.zf_manifest()['required_on_stage']['confirm']), {'loan_account_id', 'interest_account_id', 'payment_account_id'})
        lender = self.env['res.partner'].create({'name': 'Bank Preset ZF'})
        base = {'amount': 1000, 'interest_rate': 10}
        first = Loan.create({'name': 'A', 'partner_id': lender.id, 'method': 'fixed_principal', **base})
        first.action_zf_save_preset()
        second = Loan.create({'name': 'B', 'partner_id': lender.id, **base})
        second.action_zf_apply_preset()
        self.assertEqual(second.method, 'fixed_principal')
        other = Loan.create({'name': 'C', 'partner_id': self.env['res.partner'].create({'name': 'Bank Lain ZF'}).id, **base})
        with self.assertRaises(UserError):
            other.action_zf_apply_preset()
