import calendar
import io
from datetime import date

from openpyxl import load_workbook

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_payroll_id')
class TestTaxRecap(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.struct_type = cls.env.ref('clickerp_payroll_id.structure_type_id_employee')

    def _employee(self, name, start=date(2037, 1, 1), months=range(1, 13), **vals):
        employee = self.env['hr.employee'].create({'name': name, 'contract_date_start': start, 'wage': 10000000, 'structure_type_id': self.struct_type.id, **vals})
        for month in months:
            slip = self.env['hr.payslip'].create({
                'employee_id': employee.id, 'date_from': date(2037, month, 1), 'date_to': date(2037, month, calendar.monthrange(2037, month)[1]), 'struct_id': self.struct_type.default_struct_id.id})
            slip.action_compute_sheet()
            slip.action_validate()
        return employee

    def _recap(self):
        return self.env['hr.payroll.tax.recap'].create({'year': 2037})

    def test_full_year_equals_what_the_slips_withheld(self):
        employee = self._employee('Setahun', l10n_id_npwp='3171010101900001')
        line = self._recap().line_ids.filtered(lambda l: l.employee_id == employee)
        self.assertAlmostEqual(line.gross, 125448000)
        self.assertAlmostEqual((line.salary, line.premium), (120000000, 5448000))
        self.assertAlmostEqual(line.occupational_cost, 6000000)
        self.assertAlmostEqual(line.net, 115848000)
        self.assertAlmostEqual(line.taxable, 61848000)
        self.assertAlmostEqual(line.tax_due, 3277200)
        self.assertAlmostEqual(line.difference, 0)
        self.assertFalse(line.problem)

    def test_joining_midyear_is_not_annualized_unless_marked(self):
        employee = self._employee('Pertengahan', start=date(2037, 9, 1), months=range(9, 13))
        recap = self._recap()
        line = recap.line_ids.filtered(lambda l: l.employee_id == employee)
        self.assertAlmostEqual(line.gross, 4 * 10454000)
        self.assertEqual((line.taxable, line.tax_due), (0, 0))           # neto empat bulan masih di bawah PTKP setahun
        self.assertIn('Masuk di tengah tahun', line.problem.replace('masuk di', 'Masuk di'))
        line.annualized = True
        self.assertAlmostEqual(line.difference, 0, delta=1)              # cara yang dipakai slip saat ini
        recap.action_compute()
        self.assertTrue(recap.line_ids.filtered(lambda l: l.employee_id == employee).annualized)

    def test_unfinished_year_and_export(self):
        employee = self._employee('Belum selesai', months=range(1, 3))
        recap = self._recap()
        self.assertIn('belum final', recap.line_ids.filtered(lambda l: l.employee_id == employee).problem)
        attachment = self.env['ir.attachment'].browse(int(recap.action_export()['url'].split('/')[3].split('?')[0]))
        rows = list(load_workbook(io.BytesIO(attachment.raw)).active.values)
        self.assertEqual(rows[0][0], 'Nama')
        self.assertIn('Belum selesai', [row[0] for row in rows])

    def test_only_payroll_managers(self):
        self._recap()
        officer = new_test_user(self.env, 'petugas_rekap', groups='clickerp_payroll.group_payroll_user')
        with self.assertRaises(AccessError):
            self.env['hr.payroll.tax.recap'].with_user(officer).search([]).mapped('gross_total')
            self.env['hr.payroll.tax.recap'].with_user(officer).create({'year': 2036})
        manager = new_test_user(self.env, 'admin_rekap', groups='clickerp_payroll.group_payroll_manager')
        self.assertTrue(self.env['hr.payroll.tax.recap'].with_user(manager).search([('year', '=', 2037)]).display_name)
