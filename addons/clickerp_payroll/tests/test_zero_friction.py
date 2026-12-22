from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_payroll', 'zf1')
class TestRunWizardDefault(TransactionCase):
    def test_structure_defaults_to_last_run(self):
        S = self.env['hr.payroll.structure']
        last = S.search([], limit=1).copy({'name': 'Struktur ZF'})
        self.env['hr.payslip.run'].create({'name': 'Run ZF', 'date_start': '2035-01-01', 'date_end': '2035-01-31', 'struct_id': last.id})
        self.assertEqual(self.env['hr.payslip.run.wizard'].create({}).struct_id, last)
