from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .test_payroll import PayrollCommon


@tagged('post_install', '-at_install', 'clickerp_payroll')
class TestPayslipPartCompany(PayrollCommon):

    def test_parts_of_a_slip_of_another_company_are_hidden(self):
        """Slipnya sudah dibatasi per perusahaan; komponen, hari kerja, dan inputnya harus ikut."""
        other = self.env['res.company'].create({'name': 'Perusahaan Gaji Lain'})
        self.calendar.company_id = False
        rule = self.struct.rule_ids.filtered(lambda r: r.input_usage in ('payslip', 'both'))[:1]
        slips = self.Slip
        for company in (self.company, other):
            slips |= self._slip(self._emp(company_id=company.id), company_id=company.id, input_line_ids=[(0, 0, {'salary_rule_id': rule.id, 'amount': 1000})])
        ours, theirs = slips
        officer = new_test_user(self.env, 'gaji_a', groups='base.group_user,clickerp_payroll.group_payroll_user')
        for field, value in (('line_ids', 'total'), ('worked_days_line_ids', 'amount'), ('input_line_ids', 'amount')):
            mine, foreign = ours[field], theirs[field]
            with self.subTest(model=mine._name):
                self.assertTrue(mine and foreign)
                Part = self.env[mine._name].with_user(officer)
                self.assertEqual(Part.search([('id', 'in', (mine | foreign).ids)]), mine)
                with self.assertRaises(AccessError):
                    Part.browse(foreign.ids).read([value])
