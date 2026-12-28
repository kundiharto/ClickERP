from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_loan')
class TestLoanCompany(TransactionCase):

    def test_loan_and_schedule_of_another_company_are_hidden(self):
        """Pinjaman dan angsurannya hanya terbaca di perusahaan peminjamnya."""
        other = self.env['res.company'].create({'name': 'Perusahaan Pinjaman Lain'})
        loans = self.env['account.loan']
        for company in (self.env.company, other):
            journal = self.env['account.journal'].create({'name': 'Umum Uji', 'code': 'UUJ', 'type': 'general', 'company_id': company.id})
            loans |= loans.create({'name': 'Pinjaman Uji', 'amount': 1200, 'interest_rate': 12, 'duration': 2, 'date': date(2035, 1, 1), 'journal_id': journal.id, 'company_id': company.id,
                                   'line_ids': [(0, 0, {'sequence': 1, 'date': date(2035, 2, 1), 'principal': 600, 'interest': 12, 'remaining': 600})]})
        ours, theirs = loans
        user = new_test_user(self.env, 'pinjaman_a', groups='base.group_user,account.group_account_user')
        for mine, foreign, field in ((ours, theirs, 'amount'), (ours.line_ids, theirs.line_ids, 'principal')):
            with self.subTest(model=mine._name):
                Model = self.env[mine._name].with_user(user)
                self.assertEqual(Model.search([('id', 'in', (mine | foreign).ids)]), mine)
                with self.assertRaises(AccessError):
                    Model.browse(foreign.id).read([field])
