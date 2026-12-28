from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'clickerp_payment_batch')
class TestBatchCompany(TransactionCase):

    def test_batch_of_another_company_is_hidden(self):
        """Batch memuat penerima, rekening, dan nilainya, jadi mengikuti perusahaan yang boleh dibuka penggunanya."""
        other = self.env['res.company'].create({'name': 'Perusahaan Batch Lain'})
        journal = self.env['account.journal'].with_company(other).create({'name': 'Bank Lain', 'code': 'BLN', 'type': 'bank', 'company_id': other.id})
        batch = self.env['account.batch.payment'].with_company(other).create({
            'batch_type': 'outbound', 'journal_id': journal.id, 'payment_method_line_id': journal.outbound_payment_method_line_ids[:1].id})
        user = new_test_user(self.env, 'batch_a', 'base.group_user,account.group_account_user', company_id=self.env.company.id, company_ids=[(6, 0, self.env.company.ids)])
        Batch = self.env['account.batch.payment'].with_user(user)
        self.assertFalse(Batch.search([('id', '=', batch.id)]))
        with self.assertRaises(AccessError):
            Batch.browse(batch.id).read(['name'])
