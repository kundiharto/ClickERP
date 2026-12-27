from datetime import date, datetime

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


class PayrollCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.st = cls.env.ref('clickerp_payroll.structure_type_employee')
        cls.struct = cls.st.default_struct_id
        cls.Employee = cls.env['hr.employee']
        cls.Slip = cls.env['hr.payslip']
        cls.start = date(2037, 1, 1)
        cls.end = date(2037, 1, 31)
        # jadwal Senin–Jumat 8 jam, supaya hasil tes stabil
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'Tes 5 hari',
            'attendance_ids': [Command.create({'dayofweek': str(i), 'hour_from': 8, 'hour_to': 12}) for i in range(5)] +
                              [Command.create({'dayofweek': str(i), 'hour_from': 13, 'hour_to': 17}) for i in range(5)],
        })

    def _emp(self, name='Budi', wage=8000000, start=None, **kw):
        return self.Employee.create({
            'name': name, 'contract_date_start': start or self.start, 'wage': wage,
            'structure_type_id': self.st.id, 'resource_calendar_id': self.calendar.id, **kw})

    def _slip(self, emp, **kw):
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': self.start, 'date_to': self.end,
                                 'struct_id': self.struct.id, **kw})
        slip.action_compute_sheet()
        return slip

    def _line(self, slip, code):
        return slip.line_ids.filtered(lambda l: l.code == code).total


@tagged('post_install', '-at_install', 'clickerp_payroll')
class TestPayroll(PayrollCommon):

    # ------------------------------------------------------------------ dasar
    def test_full_month_equals_wage(self):
        slip = self._slip(self._emp())
        self.assertEqual(self._line(slip, 'BASIC'), 8000000)
        self.assertEqual(slip.net_wage, 8000000)
        self.assertEqual(slip.gross_wage, 8000000)
        self.assertEqual(slip.worked_hours_total, 22 * 8)

    def test_prorated_when_contract_starts_mid_month(self):
        slip = self._slip(self._emp(start=date(2037, 1, 16)))
        # Januari 2037: 22 hari kerja; mulai 16 Jan (Jumat) → 11 hari kerja
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 8000000 * 11 / 22, places=2)

    def test_hr_reopens_a_slip_while_its_entry_is_a_draft(self):
        """Petugas gaji tidak membaca jurnal, tetapi tombol yang tampil baginya harus bekerja."""
        self._accounts()
        officer = new_test_user(self.env, 'petugas_draf', groups='clickerp_payroll.group_payroll_manager,hr.group_hr_manager')
        slip = self._slip(self._emp())
        slip.action_validate()
        self.assertTrue(slip.move_id)
        slip.with_user(officer).action_payslip_draft()
        self.assertEqual((slip.state, bool(slip.move_id)), ('draft', False))
        slip.action_validate()
        slip.move_id.state = 'posted'
        with self.assertRaisesRegex(UserError, 'Perbarui Slip Gaji'):
            slip.with_user(officer).action_payslip_draft()

    def test_no_contract_blocks_compute(self):
        emp = self._emp(start=date(2040, 1, 1))
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': self.start, 'date_to': self.end, 'struct_id': self.struct.id})
        with self.assertRaises(UserError):
            slip.action_compute_sheet()

    def test_public_holiday_is_paid_time(self):
        self.env['resource.calendar.leaves'].create({
            'name': 'Libur Tes', 'calendar_id': self.calendar.id, 'resource_id': False,
            'date_from': datetime(2037, 1, 14, 0, 0), 'date_to': datetime(2037, 1, 14, 23, 59)})
        slip = self._slip(self._emp())
        types = slip.worked_days_line_ids.mapped('work_entry_type_id.code')
        self.assertIn('006.00', types)
        self.assertEqual(self._line(slip, 'BASIC'), 8000000)

    def _leave(self, emp, wet, d1, d2):
        leave = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True, mail_notrack=True).create({
            'employee_id': emp.id, 'work_entry_type_id': wet.id,
            'request_date_from': d1, 'request_date_to': d2})
        leave.sudo().write({'state': 'validate'})
        return leave

    def test_new_employee_follows_company_timezone(self):
        self.env.user.tz = False
        self.company.tz = 'Asia/Makassar'
        emp = self._emp()
        self.assertEqual((emp.tz, emp.resource_id.tz), ('Asia/Makassar', 'Asia/Makassar'))

    def test_unpaid_leave_reduces_basic(self):
        emp = self._emp()
        self._leave(emp, self.env.ref('hr_work_entry.generic_work_entry_type_unpaid_leave'), date(2037, 1, 5), date(2037, 1, 6))
        slip = self._slip(emp)
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 8000000 * 20 / 22, places=2)
        unpaid = slip.worked_days_line_ids.filtered(lambda w: w.work_entry_type_id.code == '158.00')
        self.assertEqual(unpaid.number_of_days, 2)
        self.assertEqual(unpaid.amount, 0)

    # ------------------------------------------------------------------ input & penyesuaian
    def test_one_time_attachment_applies_then_closes(self):
        emp = self._emp()
        att = self.env['hr.salary.attachment'].create({
            'employee_id': emp.id, 'salary_rule_id': self.env.ref('clickerp_payroll.rule_bonus').id,
            'amount': 500000, 'date_start': self.start})
        slip = self._slip(emp)
        self.assertEqual(self._line(slip, 'BONUS'), 500000)
        self.assertEqual(slip.net_wage, 8500000)
        slip.action_validate()
        slip.action_payslip_done()
        self.assertEqual(att.state, 'close')
        self.assertEqual(att.paid_amount, 500000)
        slip2 = self.Slip.create({'employee_id': emp.id, 'date_from': date(2037, 2, 1), 'date_to': date(2037, 2, 28), 'struct_id': self.struct.id})
        slip2.action_compute_sheet()
        self.assertFalse(slip2.line_ids.filtered(lambda l: l.code == 'BONUS'))

    def test_recurring_attachment_deduction_until_date(self):
        emp = self._emp()
        self.env['hr.salary.attachment'].create({
            'employee_id': emp.id, 'salary_rule_id': self.env.ref('clickerp_payroll.rule_deduction').id,
            'amount': 250000, 'date_start': self.start, 'is_recurring': True, 'date_end': date(2037, 1, 31)})
        slip = self._slip(emp)
        self.assertEqual(self._line(slip, 'DEDUCTION'), -250000)
        self.assertEqual(slip.net_wage, 7750000)
        feb = self.Slip.create({'employee_id': emp.id, 'date_from': date(2037, 2, 1), 'date_to': date(2037, 2, 28), 'struct_id': self.struct.id})
        feb.action_compute_sheet()
        mar = self.Slip.create({'employee_id': emp.id, 'date_from': date(2037, 3, 1), 'date_to': date(2037, 3, 31), 'struct_id': self.struct.id})
        mar.action_compute_sheet()
        self.assertFalse(mar.line_ids.filtered(lambda l: l.code == 'DEDUCTION'))

    def test_payslip_level_input(self):
        slip = self._slip(self._emp())
        slip.input_line_ids = [Command.create({'salary_rule_id': self.env.ref('clickerp_payroll.rule_commission').id, 'amount': 300000})]
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'COMMISSION'), 300000)
        self.assertEqual(slip.net_wage, 8300000)

    # ------------------------------------------------------------------ mesin aturan
    def test_python_rule_with_parameter(self):
        self.env['hr.rule.parameter'].create({
            'name': 'Tarif Uji', 'code': 'tarif_uji',
            'parameter_version_ids': [Command.create({'date_from': date(2030, 1, 1), 'parameter_value': '0.05'}),
                                      Command.create({'date_from': date(2037, 1, 1), 'parameter_value': '0.10'})]})
        self.env['hr.salary.rule'].create({
            'name': 'Iuran Uji', 'code': 'IUJI', 'sequence': 70, 'struct_id': self.struct.id,
            'category_id': self.env.ref('clickerp_payroll.categ_ded').id, 'amount_select': 'code',
            'amount_python_compute': "result = -categories['GROSS'] * payslip.rule_parameter('tarif_uji')"})
        # NET (99) dihitung setelah IUJI (70) sehingga ikut berkurang
        slip = self._slip(self._emp())
        self.assertAlmostEqual(self._line(slip, 'IUJI'), -800000, places=2)
        self.assertAlmostEqual(slip.net_wage, 7200000, places=2)

    def test_rule_error_reports_rule_code(self):
        self.env['hr.salary.rule'].create({
            'name': 'Rusak', 'code': 'RUSAK', 'sequence': 70, 'struct_id': self.struct.id,
            'category_id': self.env.ref('clickerp_payroll.categ_ded').id, 'amount_select': 'code',
            'amount_python_compute': 'result = 1 / 0'})
        emp = self._emp()
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': self.start, 'date_to': self.end, 'struct_id': self.struct.id})
        with self.assertRaisesRegex(UserError, 'RUSAK'):
            slip.action_compute_sheet()

    def test_manual_total_survives_recompute(self):
        slip = self._slip(self._emp())
        basic = slip.line_ids.filtered(lambda l: l.code == 'BASIC')
        basic.write({'total': 9000000})
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'BASIC'), 9000000)
        self.assertEqual(slip.net_wage, 9000000)        # aturan setelahnya ikut dihitung ulang

    def test_hourly_wage(self):
        st = self.env['hr.payroll.structure.type'].create({'name': 'Pekerja Per Jam', 'wage_type': 'hourly', 'country_id': False})
        struct = self.env['hr.payroll.structure'].create({'name': 'Per Jam', 'type_id': st.id})
        st.default_struct_id = struct
        self.env['hr.salary.rule'].create({
            'name': 'Gaji Pokok', 'code': 'BASIC', 'sequence': 1, 'struct_id': struct.id,
            'category_id': self.env.ref('clickerp_payroll.categ_basic').id, 'amount_select': 'code',
            'amount_python_compute': 'result = sum(w.amount for w in worked_days.values())'})
        emp = self.Employee.create({'name': 'Per Jam', 'contract_date_start': self.start, 'wage': 0,
                                    'structure_type_id': st.id, 'resource_calendar_id': self.calendar.id, 'hourly_wage': 50000})
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': self.start, 'date_to': self.end, 'struct_id': struct.id})
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'BASIC'), 50000 * 22 * 8)

    # ------------------------------------------------------------------ alur & akuntansi
    def _accounts(self):
        exp = self.env['account.account'].search([('account_type', '=', 'expense'), ('company_ids', 'in', self.company.id)], limit=1)
        pay = self.env['account.account'].search([('account_type', '=', 'liability_current'), ('company_ids', 'in', self.company.id)], limit=1)
        journal = self.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', self.company.id)], limit=1)
        self.struct.journal_id = journal
        self.env.ref('clickerp_payroll.rule_gross').account_debit_id = exp
        self.env.ref('clickerp_payroll.rule_net').account_credit_id = pay
        return exp, pay

    def test_validate_creates_balanced_move_and_pay(self):
        exp, pay = self._accounts()
        slip = self._slip(self._emp())
        slip.action_validate()
        self.assertEqual(slip.state, 'validated')
        self.assertTrue(slip.number)
        move = slip.move_id
        self.assertTrue(move)
        self.assertEqual(sum(move.line_ids.mapped('debit')), 8000000)
        self.assertEqual(sum(move.line_ids.mapped('credit')), 8000000)
        with self.assertRaises(UserError):
            slip.unlink()
        wiz = self.env['hr.payslip.pay.wizard'].create({'payslip_ids': [Command.set(slip.ids)], 'mode': 'csv', 'include_unpaid': True, 'payment_date': date(2037, 2, 1)})
        wiz.action_pay()
        self.assertEqual(slip.state, 'paid')
        self.assertEqual(slip.paid_date, date(2037, 2, 1))
        self.assertTrue(wiz.file)
        slip.action_mark_unpaid()
        self.assertEqual(slip.state, 'validated')

    def test_unbalanced_move_gets_adjustment_line(self):
        exp, pay = self._accounts()
        self.env.ref('clickerp_payroll.rule_net').account_credit_id = False   # kredit hilang → harus ada baris penyesuaian
        journal = self.struct.journal_id
        if not journal.default_account_id:
            journal.default_account_id = pay
        slip = self._slip(self._emp())
        slip.action_validate()
        self.assertEqual(sum(slip.move_id.line_ids.mapped('debit')), sum(slip.move_id.line_ids.mapped('credit')))

    def test_pay_run_flow(self):
        e1, e2 = self._emp('Ani', 6000000), self._emp('Candra', 9000000)
        outsider = self._emp('Tanpa Kontrak', start=date(2040, 1, 1))
        wiz = self.env['hr.payslip.run.wizard'].create({
            'date_start': self.start, 'date_end': self.end, 'struct_id': self.struct.id})
        action = wiz.action_create()
        run = self.env['hr.payslip.run'].search([('struct_id', '=', self.struct.id)], order='id desc', limit=1)
        slips = run.slip_ids
        self.assertIn(e1, slips.employee_id)
        self.assertIn(e2, slips.employee_id)
        self.assertNotIn(outsider, slips.employee_id)
        self.assertEqual(run.state, 'draft')
        self.assertEqual(sum(slips.filtered(lambda s: s.employee_id in (e1 | e2)).mapped('net_wage')), 15000000)
        run.action_validate()
        self.assertEqual(run.state, 'validated')
        slips.with_context(payment_date=self.end).action_payslip_done()
        self.assertEqual(run.state, 'paid')
        run.action_mark_unpaid()
        self.assertEqual(run.state, 'validated')
        with self.assertRaises(UserError):
            run.unlink()

    def test_add_employees_does_not_duplicate(self):
        self._emp('Ani')
        run = self.env['hr.payslip.run'].create({'name': 'Tes', 'date_start': self.start, 'date_end': self.end, 'struct_id': self.struct.id})
        run.action_generate_slips()
        n = len(run.slip_ids)
        run.action_generate_slips()
        self.assertEqual(len(run.slip_ids), n)

    def test_leave_after_validation_flags_and_correct(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        self._leave(emp, self.env.ref('hr_work_entry.generic_work_entry_type_unpaid_leave'), date(2037, 1, 26), date(2037, 1, 26))
        # penandaan terjadi lewat write(state) pada hr.leave
        leave = self.env['hr.leave'].search([('employee_id', '=', emp.id)], limit=1)
        leave.sudo().write({'state': 'refuse'})
        leave.sudo().write({'state': 'validate'})
        self.assertTrue(slip.leave_modified)
        wiz = self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]})
        wiz.action_correct()
        refunds = self.Slip.search([('refund_of_id', '=', slip.id)])
        self.assertEqual(len(refunds), 1)
        self.assertEqual(refunds.net_wage, -8000000)
        new = self.Slip.search([('employee_id', '=', emp.id), ('id', '!=', slip.id), ('refund_of_id', '=', False)])
        self.assertAlmostEqual(new.net_wage, 8000000 * 21 / 22, places=2)
        self.assertFalse(slip.leave_modified)

    def test_dashboard_warnings_count(self):
        self._emp(start=date(2020, 1, 1))
        w = self.env.ref('clickerp_payroll.warning_no_bank')
        before = w.count
        self._emp('Lain', start=date(2020, 1, 1))
        w.invalidate_recordset()
        self.assertEqual(w.count, before + 1)

    def test_employee_sees_only_own_validated_payslip(self):
        user = self.env['res.users'].create({'name': 'Karyawan Tes', 'login': 'karyawan_tes_payroll',
                                             'group_ids': [Command.set([self.env.ref('base.group_user').id])]})
        emp = self._emp()
        emp.user_id = user
        other = self._emp('Lain')
        s1, s2 = self._slip(emp), self._slip(other)
        s1.action_validate(); s2.action_validate()
        visible = self.Slip.with_user(user).search([])
        self.assertEqual(visible, s1)

    def test_print_payslip_report_renders(self):
        slip = self._slip(self._emp())
        slip.action_validate()
        self.company.external_report_layout_id = self.env.ref('web.external_layout_standard')
        html, _ = self.env['ir.actions.report']._render_qweb_html('clickerp_payroll.action_report_payslip', slip.ids)
        self.assertIn(b'Budi', html)
        self.assertIn(b'Gaji Bersih', html)

    # ------------------------------------------------------------------ karyawan keluar
    def _depart(self, emp, day):
        """Akhiri kontrak lewat alur resmi, lalu arsipkan seperti yang dilakukan jadwal harian sesudah tanggal keluar."""
        self.env['hr.employee.departure'].create({'employee_id': emp.id, 'dismissal_date': day, 'departure_date': day, 'departure_reason_id': self.env.ref('hr.departure_resigned').id})
        emp.action_archive()
        return emp

    def _run(self, **kw):
        run = self.env['hr.payslip.run'].create({
            'name': 'Tes', 'date_start': self.start, 'date_end': self.end, 'struct_id': self.struct.id, **kw})
        run.action_generate_slips()
        return run

    def test_employee_who_left_is_still_paid(self):
        """Keluar tanggal 9 (hari kerja ke-7) dan sudah diarsipkan: tetap masuk pay run bulan terakhirnya, dibayar menurut hari kontrak."""
        emp = self._depart(self._emp(), date(2037, 1, 9))
        slip = self._run().slip_ids.filtered(lambda s: s.employee_id == emp)
        self.assertEqual(len(slip), 1)
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 8000000 * 7 / 22, places=2)
        self.assertIn('Keluar', slip.basis_note)
        slip.action_validate()
        self.assertEqual(slip.state, 'validated')

    def test_employee_who_left_is_paid_once(self):
        emp = self._depart(self._emp(), date(2037, 1, 9))
        first, second = self._run(), self._run(name='Kedua')
        self.assertIn(emp, first.slip_ids.employee_id)
        self.assertNotIn(emp, second.slip_ids.employee_id)

    def test_employee_who_left_earlier_is_not_paid_again(self):
        emp = self._depart(self._emp(start=date(2036, 1, 1)), date(2036, 12, 31))
        self.assertNotIn(emp, self._run().slip_ids.employee_id)

    def test_archived_without_end_date_is_reported_not_paid(self):
        """Tanpa tanggal keluar, gaji terakhirnya tidak bisa dihitung; jangan sampai dibayar penuh terus-menerus."""
        warning = self.env.ref('clickerp_payroll.warning_left_unpaid')
        emp = self._emp(start=date(2020, 1, 1))
        emp.action_archive()
        self.assertNotIn(emp, self._run().slip_ids.employee_id)
        self.assertIn(emp, warning._get_records()[0])

    def test_archived_before_the_contract_ends_is_reported_not_paid(self):
        """Kontrak berjangka yang ditinggalkan lebih awal: diarsipkan begitu saja, tanggal keluarnya tidak pernah dicatat."""
        emp = self._emp(start=date(2020, 1, 1), contract_date_end=date(2037, 6, 30))
        emp.action_archive()
        self.assertNotIn(emp, self._run().slip_ids.employee_id)
        self.assertIn(emp, self.env.ref('clickerp_payroll.warning_left_unpaid')._get_records()[0])

    def test_january_is_paid_after_leaving_in_february(self):
        emp = self._depart(self._emp(), date(2037, 2, 5))
        slip = self._run().slip_ids.filtered(lambda s: s.employee_id == emp)
        self.assertEqual(self._line(slip, 'BASIC'), 8000000)

    def test_warning_when_last_salary_is_missing(self):
        warning = self.env.ref('clickerp_payroll.warning_left_unpaid')
        today = date.today()
        emp = self._depart(self._emp(start=date(2020, 1, 1)), today)
        stays = self._emp('Tetap', start=date(2020, 1, 1))
        self.assertIn(emp, warning._get_records()[0])
        self.assertNotIn(stays, warning._get_records()[0])
        action = warning.action_open()
        self.assertIn(emp, self.Employee.with_context(action.get('context') or {}).search(action['domain']), 'daftarnya harus menampilkan yang diarsipkan')
        self._run(date_start=today.replace(day=1), date_end=today)
        self.assertNotIn(emp, warning._get_records()[0])

    # ------------------------------------------------------------------ gaji berubah di tengah periode
    def _raise(self, emp, day, **vals):
        emp.create_version({'date_version': day, **vals})
        return emp

    def test_raise_in_the_middle_of_the_month(self):
        """8 juta untuk 11 hari kerja, lalu 10 juta untuk 11 hari kerja berikutnya."""
        slip = self._slip(self._raise(self._emp(), date(2037, 1, 16), wage=10000000))
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 9000000, places=2)
        self.assertAlmostEqual(slip.net_wage, 9000000, places=2)
        self.assertEqual(slip.worked_days_total, 22)
        for text in ('8.000.000', '10.000.000', '11 hari'):
            self.assertIn(text, slip.basis_note)

    def test_raise_on_the_first_or_the_next_month(self):
        self.assertEqual(self._line(self._slip(self._raise(self._emp(start=date(2036, 1, 1)), self.start, wage=10000000)), 'BASIC'), 10000000)
        later = self._slip(self._raise(self._emp('Nanti'), date(2037, 2, 1), wage=10000000))
        self.assertEqual(self._line(later, 'BASIC'), 8000000)
        self.assertFalse(later.basis_note)

    def test_new_version_with_the_same_wage_changes_nothing(self):
        slip = self._slip(self._raise(self._emp(), date(2037, 1, 16), job_title='Kepala Regu'))
        self.assertEqual(self._line(slip, 'BASIC'), 8000000)
        self.assertFalse(slip.basis_note)

    def test_raise_with_leave_uses_the_wage_of_each_day(self):
        """Satu hari cuti tanpa gaji sebelum kenaikan memotong gaji lama, bukan gaji baru."""
        emp = self._raise(self._emp(), date(2037, 1, 16), wage=10000000)
        self._leave(emp, self.env.ref('hr_work_entry.generic_work_entry_type_unpaid_leave'), date(2037, 1, 5), date(2037, 1, 5))
        self.assertAlmostEqual(self._line(self._slip(emp), 'BASIC'), 8000000 * 10 / 22 + 10000000 * 11 / 22, places=2)

    def test_hourly_raise(self):
        self.st.wage_type = 'hourly'
        emp = self._raise(self._emp(wage_type='hourly', hourly_wage=50000), date(2037, 1, 16), hourly_wage=60000)
        self.assertAlmostEqual(self._line(self._slip(emp), 'BASIC'), 11 * 8 * 50000 + 11 * 8 * 60000, places=2)

    def test_only_draft_slips_are_recomputed(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        self._raise(emp, date(2037, 1, 16), wage=10000000)
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'BASIC'), 8000000)
