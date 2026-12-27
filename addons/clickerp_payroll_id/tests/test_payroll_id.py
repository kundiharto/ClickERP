import calendar
from datetime import date

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'clickerp_payroll_id')
class TestPayrollId(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.st = cls.env.ref('clickerp_payroll_id.structure_type_id_employee')
        cls.struct = cls.st.default_struct_id
        cls.Slip = cls.env['hr.payslip']

    def _emp(self, wage=10000000, **kw):
        vals = {'name': 'Pegawai ID', 'contract_date_start': date(2037, 1, 1), 'wage': wage,
                'structure_type_id': self.st.id}
        vals.update(kw)
        return self.env['hr.employee'].create(vals)

    def _slip(self, emp, month, **kw):
        last = calendar.monthrange(2037, month)[1]
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': date(2037, month, 1),
                                 'date_to': date(2037, month, last), 'struct_id': self.struct.id, **kw})
        slip.action_compute_sheet()
        return slip

    def _l(self, slip, code):
        return slip.line_ids.filtered(lambda l: l.code == code).total

    def test_bpjs_and_ter_monthly(self):
        slip = self._slip(self._emp(), 1)
        self.assertEqual(self._l(slip, 'BASIC'), 10000000)
        self.assertAlmostEqual(self._l(slip, 'JKK'), 24000)
        self.assertAlmostEqual(self._l(slip, 'JKM'), 30000)
        self.assertAlmostEqual(self._l(slip, 'BPJS_KES_CO'), 400000)
        self.assertAlmostEqual(self._l(slip, 'JHT_CO'), 370000)
        self.assertAlmostEqual(self._l(slip, 'JP_CO'), 200000)
        self.assertAlmostEqual(self._l(slip, 'BPJS_KES_EMP'), -100000)
        self.assertAlmostEqual(self._l(slip, 'JHT_EMP'), -200000)
        self.assertAlmostEqual(self._l(slip, 'JP_EMP'), -100000)
        self.assertAlmostEqual(self._l(slip, 'BRUTO_PAJAK'), 10454000)
        # bruto 10.454.000 kategori A → 2,5%
        self.assertAlmostEqual(self._l(slip, 'PPH21'), -261350)
        self.assertAlmostEqual(slip.net_wage, 10000000 - 100000 - 200000 - 100000 - 261350)
        self.assertAlmostEqual(slip.employer_cost, 11024000)

    def test_bpjs_caps_apply(self):
        slip = self._slip(self._emp(wage=30000000), 1)
        self.assertAlmostEqual(self._l(slip, 'BPJS_KES_CO'), 480000)      # 4% × 12 juta
        self.assertAlmostEqual(self._l(slip, 'BPJS_KES_EMP'), -120000)    # 1% × 12 juta
        self.assertAlmostEqual(self._l(slip, 'JP_EMP'), -110863)          # 1% × 11.086.300
        self.assertAlmostEqual(self._l(slip, 'JHT_EMP'), -600000)         # JHT tanpa batas

    def test_opt_out_of_bpjs(self):
        slip = self._slip(self._emp(l10n_id_bpjs_kes=False, l10n_id_bpjs_tk=False), 1)
        for code in ('JKK', 'JKM', 'BPJS_KES_CO', 'JHT_CO', 'JP_CO', 'BPJS_KES_EMP', 'JHT_EMP', 'JP_EMP'):
            self.assertFalse(slip.line_ids.filtered(lambda l: l.code == code), code)
        self.assertAlmostEqual(self._l(slip, 'BRUTO_PAJAK'), 10000000)

    def test_no_npwp_surcharge(self):
        slip = self._slip(self._emp(l10n_id_has_npwp=False), 1)
        self.assertAlmostEqual(self._l(slip, 'PPH21'), -261350 * 1.2, delta=1)

    def test_ter_category_depends_on_ptkp_status(self):
        # K/3 → kategori C; bruto 10.454.000 → baris ≤ 10.950.000 → 1,5%
        emp = self._emp(l10n_id_ptkp='K/3')
        self.assertEqual(emp.version_id.l10n_id_ter_category, 'C')
        self.assertAlmostEqual(self._l(self._slip(emp, 1), 'PPH21'), -round(10454000 * 0.015))

    def test_thr_is_taxed_in_its_month(self):
        emp = self._emp()
        slip = self._slip(emp, 3)
        slip.input_line_ids = [Command.create({'salary_rule_id': self.env.ref('clickerp_payroll_id.rule_id_thr').id, 'amount': 10000000})]
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._l(slip, 'GROSS'), 20000000)
        # bruto 20.454.000 → TER A baris ≤ 24.150.000 → 9%
        self.assertAlmostEqual(self._l(slip, 'PPH21'), -round(20454000 * 0.09))

    def test_december_true_up_pasal17(self):
        emp = self._emp()
        for m in range(1, 12):
            self._slip(emp, m).action_validate()
        dec = self._slip(emp, 12)
        # bruto setahun 125.448.000; biaya jabatan maks 6.000.000; iuran pensiun 3.600.000; PTKP 54.000.000
        # PKP 61.848.000 → 5% × 60 juta + 15% × 1.848.000 = 3.277.200; sudah dipotong 11 × 261.350 = 2.874.850
        self.assertAlmostEqual(self._l(dec, 'PPH21'), -(3277200 - 2874850))

    def test_december_refunds_overwithholding(self):
        emp = self._emp(wage=5000000)
        for m in range(1, 12):
            slip = self._slip(emp, m)
            if m == 6:       # bonus Juni → TER bulan itu tinggi, setahun ternyata lebih rendah
                slip.input_line_ids = [Command.create({'salary_rule_id': self.env.ref('clickerp_payroll_id.rule_id_bonus').id, 'amount': 8000000})]
                slip.action_compute_sheet()
            slip.action_validate()
        withheld = -sum(self._l(s, 'PPH21') for s in self.Slip.search([('employee_id', '=', emp.id), ('state', '=', 'validated')]))
        self.assertAlmostEqual(withheld, 661350)         # 5% × 13.227.000 pada bulan Juni
        dec = self._slip(emp, 12)
        # bruto setahun 70.724.000 − biaya jabatan 3.536.200 − iuran pensiun 1.800.000 = 65.387.800
        # PKP (− PTKP 54 juta, dibulatkan ke ribuan) = 11.387.000 × 5% = 569.350 → lebih potong 92.000 dikembalikan
        self.assertAlmostEqual(self._l(dec, 'PPH21'), 92000)

    def test_partial_year_hire_prorates(self):
        emp = self._emp(contract_date_start=date(2037, 12, 1))
        dec = self._slip(emp, 12)
        # satu bulan bekerja: neto disetahunkan ×12 lalu pajaknya × 1/12
        br = 10454000
        biaya = min(br * 0.05, 500000)
        neto = br - biaya - 300000
        pkp = int(max(neto * 12 - 54000000, 0) / 1000) * 1000
        tax = (min(pkp, 60000000) * 0.05 + max(min(pkp, 250000000) - 60000000, 0) * 0.15) / 12
        self.assertAlmostEqual(self._l(dec, 'PPH21'), -round(tax), delta=1)

    def test_archived_employee_gets_the_final_tax_calculation(self):
        """Keluar bulan Maret dan sudah diarsipkan: pay run memakai hitungan PPh 21 masa pajak terakhir, bukan tarif bulanan."""
        emp = self._emp()
        for month in (1, 2):
            self._slip(emp, month).action_validate()
        self.env['hr.employee.departure'].create({'employee_id': emp.id, 'departure_reason_id': self.env.ref('hr.departure_resigned').id,
                                                   'dismissal_date': date(2037, 3, 13), 'departure_date': date(2037, 3, 13)})
        emp.action_archive()
        run = self.env['hr.payslip.run'].create({
            'name': 'Maret', 'date_start': date(2037, 3, 1), 'date_end': date(2037, 3, 31), 'struct_id': self.struct.id})
        run.action_generate_slips()
        slip = run.slip_ids.filtered(lambda s: s.employee_id == emp)
        self.assertEqual(len(slip), 1)
        ytd = lambda code: sum(self.Slip.search([('employee_id', '=', emp.id), ('id', '!=', slip.id)]).line_ids.filtered(lambda l: l.code == code).mapped('total'))
        gross = ytd('BRUTO_PAJAK') + self._l(slip, 'BRUTO_PAJAK')
        net = gross - min(gross * 0.05, 1500000) - ytd('IURAN_PENSIUN') - self._l(slip, 'IURAN_PENSIUN')
        taxable = int(max(net * 4 - 54000000, 0) / 1000) * 1000
        tax = (min(taxable, 60000000) * 0.05 + max(taxable - 60000000, 0) * 0.15) / 4
        self.assertAlmostEqual(self._l(slip, 'PPH21') + ytd('PPH21'), -round(tax), delta=1)

    def test_contributions_follow_the_wage_actually_paid(self):
        """Gaji naik di tengah bulan: iuran dihitung dari gaji pokok gabungan bulan itu."""
        emp = self._emp(wage=8000000)
        emp.create_version({'date_version': date(2037, 1, 16), 'wage': 10000000})
        slip = self._slip(emp, 1)
        basic = self._l(slip, 'BASIC')
        self.assertTrue(8000000 < basic < 10000000)
        self.assertAlmostEqual(self._l(slip, 'JHT_EMP'), -basic * 0.02, delta=1)
        self.assertAlmostEqual(self._l(slip, 'BPJS_KES_CO'), basic * 0.04, delta=1)

    def test_tax_status_change_is_in_the_audit_trail(self):
        employee = self._emp(l10n_id_ptkp='TK/0')
        employee.l10n_id_ptkp = 'K/2'
        self.env.flush_all()
        self.cr.precommit.run()
        domain = safe_eval(self.env.ref('clickerp_payroll.action_audit_trail').domain)
        found = self.env['mail.message'].search(domain + [('model', '=', 'hr.employee'), ('res_id', '=', employee.id)])
        self.assertTrue(found.filtered(lambda m: 'K/2' in (m.body or '')))
