from datetime import date, datetime

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PolicyCase


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestPolicy(PolicyCase):

    # ------------------------------------------------------------------ memilih kebijakan
    def test_installing_changes_nobody_s_pay(self):
        default = self.env.ref('clickerp_payroll_policy.policy_default')
        self.assertEqual(default.state, 'draft')
        self.assertEqual((default.work_start, default.late_grace, default.late_mode, default.overtime_mode, default.overtime_rate, default.absence_mode, default.slip_password),
                         (8.0, 5, 'minute', 'approved', 'government', 'decide', 'birthday'))
        slip = self._slip()
        self.assertFalse(slip.policy_id)
        self.assertFalse(slip.input_line_ids.filtered('from_policy'))
        self.assertEqual(self._line(slip, 'GROSS'), 17300000)

    def test_most_specific_policy_wins_then_the_newest(self):
        parent = self.env['hr.department'].create({'name': 'Operasi'})
        child = self.env['hr.department'].create({'name': 'Gudang', 'parent_id': parent.id})
        job = self.env['hr.job'].create({'name': 'Operator'})
        self.employee.write({'department_id': child.id})
        general, older = self._policy(name='Umum'), self._policy(name='Umum lama', date_from=date(2024, 1, 1))
        pick = lambda day=date(2025, 6, 2): self.env['hr.payroll.policy']._for_company(self.company)._pick(self.employee.version_id, day)
        self.assertEqual(pick(), general)
        self.assertEqual(pick(date(2024, 6, 1)), older)
        self.assertFalse(pick(date(2023, 6, 1)))
        by_department = self._policy(name='Operasi', department_ids=[Command.set(parent.ids)])
        self.assertEqual(pick(), by_department)
        self.employee.job_id = job
        by_job = self._policy(name='Operator', job_ids=[Command.set(job.ids)])
        self.assertEqual(pick(), by_job)
        by_person = self._policy(name='Budi', employee_ids=[Command.set(self.employee.ids)])
        self.assertEqual(pick(), by_person)
        by_person.state = 'draft'
        self.assertEqual(pick(), by_job)

    def test_same_scope_and_date_cannot_apply_twice(self):
        self._policy()
        twin = self._policy(state='draft')
        with self.assertRaises(UserError):
            twin.action_activate()
        twin.date_from = date(2025, 7, 1)
        twin.action_activate()
        with self.assertRaises(UserError):
            twin.unlink()

    def test_new_version_leaves_the_running_one(self):
        policy = self._policy(allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 25000})])
        new = self.env['hr.payroll.policy'].browse(policy.action_new_version()['res_id'])
        self.assertEqual((new.state, policy.state, new.allowance_ids.amount), ('draft', 'active', 25000))
        self.assertGreater(new.date_from, date.today())

    def test_notes_below_the_government_rate(self):
        policy = self._policy(overtime_mode='approved', overtime_rate='tiers', overtime_tier_ids=[Command.create({'day_kind': 'workday', 'hour_from': 0, 'multiplier': 1.0})])
        self.assertIn('di bawah ketentuan pemerintah', policy.compliance_note)
        policy.overtime_rate = 'government'
        self.assertFalse(policy.compliance_note)

    # ------------------------------------------------------------------ terlambat
    def test_late_minutes_after_the_grace_period(self):
        self._policy(late_mode='minute')
        self._attend(date(2025, 6, 2), 8 + 20 / 60)     # 15 menit sesudah toleransi
        self._attend(date(2025, 6, 3), 8 + 5 / 60)      # masih dalam toleransi
        self._attend(date(2025, 6, 4), 7.5)
        slip = self._slip()
        self.assertEqual(slip.policy_day_ids.filtered('late_minutes').mapped('late_minutes'), [15])
        self.assertAlmostEqual(self._line(slip, 'POT_TERLAMBAT'), -25000)
        self.assertAlmostEqual(self._line(slip, 'GROSS'), 17300000 - 25000)
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 17300000)

    def test_ways_to_deduct_lateness(self):
        policy = self._policy(late_mode='minute', late_count_from='start')
        self._attend(date(2025, 6, 2), 8 + 20 / 60)
        slip = self._slip()
        self.assertAlmostEqual(self._line(slip, 'POT_TERLAMBAT'), -33333.33, delta=1)
        for vals, expected in [
                ({'late_mode': 'fixed', 'late_fixed_amount': 50000}, -50000),
                ({'late_mode': 'tiers', 'late_tier_ids': [Command.create({'minutes_from': 1, 'amount': 10000}), Command.create({'minutes_from': 16, 'amount': 30000}),
                                                          Command.create({'minutes_from': 60, 'amount': 90000})]}, -30000),
                ({'late_mode': 'report'}, 0)]:
            policy.write(vals)
            slip.action_compute_sheet()
            self.assertAlmostEqual(self._line(slip, 'POT_TERLAMBAT'), expected, msg=str(vals))
        self.assertEqual(slip.policy_day_ids.late_minutes, 20)

    def test_hr_can_excuse_lateness_and_the_draft_follows(self):
        self._policy(late_mode='minute')
        self._attend(date(2025, 6, 2), 9)
        slip = self._slip()
        self.assertLess(self._line(slip, 'POT_TERLAMBAT'), 0)
        row = self.env['hr.attendance.exception'].search([('employee_id', '=', self.employee.id)])
        self.assertEqual((row.kind, row.decision, row.arrival), ('late', 'deduct', '09.00'))
        row.with_user(self.payroll_user).action_excuse()
        self.assertEqual(self._line(slip, 'POT_TERLAMBAT'), 0)
        self.assertEqual(row.decided_by_id, self.payroll_user)
        with self.assertRaises(UserError):
            row.action_forgot()

    def test_half_day_leave_is_not_lateness(self):
        self._policy(late_mode='minute')
        kind = self.env['hr.work.entry.type'].search([('requires_allocation', '=', False), ('count_as', '=', 'absence')], limit=1)
        leave = self.env['hr.leave'].with_context(leave_skip_state_check=True).create({
            'employee_id': self.employee.id, 'work_entry_type_id': kind.id, 'request_date_from': date(2025, 6, 2), 'request_date_to': date(2025, 6, 2)})
        leave.write({'state': 'validate'})
        self._attend(date(2025, 6, 2), 13)
        self.assertFalse(self._slip().policy_day_ids.filtered('late_minutes'))

    # ------------------------------------------------------------------ tidak hadir
    def test_absence_waits_for_hr(self):
        self._policy(absence_mode='decide')
        self._attend_month(skip=(date(2025, 6, 10), date(2025, 6, 11)))
        slip = self._slip()
        self.assertEqual(self._line(slip, 'POT_TIDAK_HADIR'), 0)
        self.assertIn('2 hari tidak hadir belum diputuskan', slip.warning_text)
        rows = self.env['hr.attendance.exception'].search([('employee_id', '=', self.employee.id)], order='date')
        rows[0].action_deduct()
        rows[1].action_duty()
        self.assertAlmostEqual(self._line(slip, 'POT_TIDAK_HADIR'), -17300000 / 21, delta=1)
        self.assertNotIn('belum diputuskan', slip.warning_text or '')
        self.assertAlmostEqual(self._line(slip, 'BASIC'), 17300000)

    def test_absence_deducted_automatically_with_a_fixed_divisor(self):
        self._policy(absence_mode='auto', absence_divisor=25)
        self._attend_month(skip=(date(2025, 6, 10),))
        self.assertAlmostEqual(self._line(self._slip(), 'POT_TIDAK_HADIR'), -692000)

    def test_whole_month_without_attendance_is_never_deducted_by_itself(self):
        self._policy(absence_mode='auto')
        slip = self._slip()
        self.assertEqual(self._line(slip, 'POT_TIDAK_HADIR'), 0)
        self.assertIn('Tidak ada satu pun absensi', slip.warning_text)

    def test_completing_the_attendance_clears_the_record(self):
        self._policy(absence_mode='auto')
        self._attend_month(skip=(date(2025, 6, 10),))
        slip = self._slip()
        self.assertLess(self._line(slip, 'POT_TIDAK_HADIR'), 0)
        self._attend(date(2025, 6, 10))
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'POT_TIDAK_HADIR'), 0)
        self.assertFalse(self.env['hr.attendance.exception'].search([('employee_id', '=', self.employee.id)]))

    def test_public_holiday_and_leave_are_not_absence(self):
        self._policy(absence_mode='auto')
        self.env['resource.calendar.leaves'].create({'name': 'Libur', 'calendar_id': self.calendar.id, 'date_from': datetime(2025, 6, 9, 17), 'date_to': datetime(2025, 6, 10, 16, 59)})
        self._attend_month(skip=(date(2025, 6, 10),))
        self.assertEqual(self._line(self._slip(), 'POT_TIDAK_HADIR'), 0)

    def test_exempt_employee(self):
        self._policy(absence_mode='auto', late_mode='minute', exempt_employee_ids=[Command.set(self.employee.ids)],
                     allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 10000})])
        slip = self._slip()
        self.assertFalse(slip.policy_day_ids.filtered('absence_days'))
        self.assertAlmostEqual(self._line(slip, 'UANG_HARIAN'), 210000)

    # ------------------------------------------------------------------ uang harian
    def test_daily_allowance(self):
        policy = self._policy(late_mode='minute', allowance_ids=[
            Command.create({'name': 'Uang Makan', 'amount': 20000, 'min_hours': 6}), Command.create({'name': 'Uang Transport', 'amount': 15000, 'skip_when_late': True})])
        self._attend(date(2025, 6, 2))
        self._attend(date(2025, 6, 3), 8, 11)           # terlalu singkat untuk uang makan
        self._attend(date(2025, 6, 4), 9, 18)           # terlambat: uang transport hangus
        self._attend(date(2025, 6, 7), 9, 17)           # Sabtu
        slip = self._slip()
        self.assertAlmostEqual(self._line(slip, 'UANG_HARIAN'), 2 * 20000 + 2 * 15000)
        self.assertEqual(sorted(slip.input_line_ids.filtered('from_policy').mapped('description'))[1:], ['Uang Makan, 2 hari', 'Uang Transport, 2 hari'])
        policy.allowance_ids[0].write({'on_rest_days': True, 'rate_ids': [Command.create({'employee_id': self.employee.id, 'amount': 30000})]})
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'UANG_HARIAN'), 3 * 30000 + 2 * 15000)
        policy.late_mode = 'allowance'
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'UANG_HARIAN'), 2 * 30000 + 2 * 15000)

    # ------------------------------------------------------------------ periode
    def test_cutoff_and_no_day_counted_twice(self):
        policy = self._policy(cutoff_day=20, allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 1000})])
        self._attend_month(first=date(2025, 5, 1), last=date(2025, 7, 31))
        june = self._slip()
        self.assertEqual(min(june.policy_day_ids.mapped('date')), date(2025, 5, 21))
        self.assertEqual(june.policy_until, date(2025, 6, 20))
        june.action_validate()
        policy.cutoff_day = 0                            # tanggal tutup diganti: Juli melanjutkan dari 21 Juni
        july = self._slip(first=date(2025, 7, 1), last=date(2025, 7, 31))
        self.assertEqual(min(july.policy_day_ids.mapped('date')), date(2025, 6, 23))
        self.assertFalse(set(june.policy_day_ids.mapped('date')) & set(july.policy_day_ids.mapped('date')))

    def test_correction_counts_the_same_days_again(self):
        self._policy(allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 1000})])
        self._attend_month()
        slip = self._slip()
        slip.action_validate()
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        refund = self.env['hr.payslip'].search([('refund_of_id', '=', slip.id)])
        new = self.env['hr.payslip'].search([('employee_id', '=', self.employee.id), ('id', 'not in', (slip | refund).ids)])
        self.assertAlmostEqual(self._line(refund, 'UANG_HARIAN'), -21000)
        self.assertAlmostEqual(self._line(new, 'UANG_HARIAN'), 21000)
        self.assertEqual(len(new.input_line_ids.filtered('from_policy')), 1)

    def test_structure_without_the_rule_warns(self):
        self._policy(allowance_ids=[Command.create({'name': 'Uang Makan', 'amount': 1000})])
        self._attend(date(2025, 6, 2))
        self.env.ref('clickerp_payroll_policy.rule_daily').active = False
        self.assertIn('UANG_HARIAN', self._slip().warning_text)

    def test_daily_job_records_only_days_under_a_policy(self):
        today = date.today()
        self._policy(absence_mode='auto', late_mode='minute', date_from=today.replace(day=1))
        self.env['hr.attendance.exception']._cron_sync()
        rows = self.env['hr.attendance.exception'].search([('employee_id', '=', self.employee.id)])
        self.assertTrue(all(row.decision == 'pending' and row.date >= today.replace(day=1) for row in rows))
        before = rows.ids
        self.env['hr.attendance.exception']._cron_sync()
        self.assertEqual(self.env['hr.attendance.exception'].search([('employee_id', '=', self.employee.id)]).ids, before)
