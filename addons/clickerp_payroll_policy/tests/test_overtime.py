from datetime import date, datetime, timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import PolicyCase


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestOvertime(PolicyCase):

    def test_paid_hours_are_both_approved_and_attended(self):
        self._policy(overtime_mode='approved')
        self._attend(date(2025, 6, 2), 8, 19)            # disetujui 3 jam, dijalani 2 jam
        request = self._overtime(date(2025, 6, 2))
        self._attend(date(2025, 6, 3), 8, 22)            # tinggal lama tanpa pengajuan
        slip = self._slip()
        day = slip.policy_day_ids.filtered('overtime_hours')
        self.assertEqual((day.date, day.overtime_hours, day.overtime_weighted), (date(2025, 6, 2), 2.0, 3.5))
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 350000)
        self.assertIn('Disetujui 3 jam, tercatat di absensi 2 jam', day.note)
        self.assertFalse(request.payslip_id)
        slip.action_validate()
        request.invalidate_recordset()
        self.assertEqual(request.payslip_id, slip)
        with self.assertRaises(UserError):
            request.action_reset()

    def test_rest_day_and_break(self):
        self._policy(overtime_mode='approved')
        self._attend(date(2025, 6, 7), 8, 17)            # Sabtu 9 jam, istirahat 1 jam
        self._overtime(date(2025, 6, 7), 8, 17)
        self.assertAlmostEqual(self._line(self._slip(), 'LEMBUR'), 1600000)

    def test_six_day_schedule_and_short_holiday(self):
        calendar = self._calendar(6)
        self.employee.resource_calendar_id = calendar
        self.env['resource.calendar.leaves'].create({'name': 'Libur Sabtu', 'calendar_id': calendar.id, 'date_from': datetime(2025, 6, 6, 17), 'date_to': datetime(2025, 6, 7, 16, 59)})
        self._policy(overtime_mode='approved', overtime_break_after=0)
        self._attend(date(2025, 6, 7), 8, 15)
        self._overtime(date(2025, 6, 7), 8, 15)
        self.assertAlmostEqual(self._slip().policy_day_ids.filtered('overtime_hours').overtime_weighted, 17)

    def test_past_midnight(self):
        self._policy(overtime_mode='approved', overtime_break_after=0)
        self._attend(date(2025, 6, 2), 8, 25)
        self._overtime(date(2025, 6, 2), 22, 1)
        self.assertAlmostEqual(self._slip().policy_day_ids.filtered('overtime_hours').overtime_hours, 3)

    def test_seventy_five_percent_floor(self):
        policy = self._policy(overtime_mode='approved')
        variable = self.env.ref('clickerp_payroll_id.rule_id_tunj_tidak_tetap')
        self._attend(date(2025, 6, 2), 8, 18)
        self._overtime(date(2025, 6, 2), 17, 18)
        slip = self._slip()
        slip.input_line_ids = [Command.create({'salary_rule_id': variable.id, 'amount': 17300000})]
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 225000)      # 75% × 34,6 juta / 173 × 1,5
        policy.overtime_min_base = False
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 150000)

    def test_fixed_allowance_is_part_of_the_base(self):
        self._policy(overtime_mode='approved')
        self._attend(date(2025, 6, 2), 8, 18)
        self._overtime(date(2025, 6, 2), 17, 18)
        slip = self._slip()
        slip.input_line_ids = [Command.create({'salary_rule_id': self.env.ref('clickerp_payroll_id.rule_id_tunj_tetap').id, 'amount': 1730000})]
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 165000)

    def test_limits(self):
        policy = self._policy(overtime_mode='approved', overtime_break_after=0)
        self._attend(date(2025, 6, 2), 8, 23)
        self._overtime(date(2025, 6, 2), 17, 23)
        slip = self._slip()
        self.assertEqual(sum(slip.policy_day_ids.mapped('overtime_hours')), 6)
        self.assertIn('batas jam per hari', slip.warning_text)
        policy.overtime_limit_action = 'cap'
        slip.action_compute_sheet()
        self.assertEqual(sum(slip.policy_day_ids.mapped('overtime_hours')), 4)

    def test_other_rates_and_sources(self):
        policy = self._policy(overtime_mode='attendance', overtime_rate='fixed', overtime_fixed_workday=20000, overtime_fixed_rest=30000, overtime_round_minutes=30, overtime_min_minutes=30)
        self._attend(date(2025, 6, 2), 8, 18 + 50 / 60)  # 1 jam 50 menit → 1,5 jam
        self._attend(date(2025, 6, 3), 7, 17 + 20 / 60)  # datang awal tidak dihitung, 20 menit terlalu singkat
        self._attend(date(2025, 6, 7), 8, 11)
        slip = self._slip()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 1.5 * 20000 + 3 * 30000)
        policy.write({'overtime_rate': 'tiers', 'overtime_tier_ids': [Command.create({'day_kind': 'workday', 'hour_from': 0, 'multiplier': 1}), Command.create({'day_kind': 'rest', 'hour_from': 0, 'multiplier': 2})]})
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 750000)
        policy.overtime_mode = 'manual'
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'LEMBUR'), 0)

    def test_excluded_employee(self):
        self._policy(overtime_mode='approved', overtime_excluded_employee_ids=[Command.set(self.employee.ids)])
        request = self._overtime(date(2025, 6, 2), approve=False)
        self.assertIn('tidak mendapat upah lembur', request.policy_hint)
        with self.assertRaises(UserError):
            request.with_user(self.staff_user).action_submit()

    def test_late_approval_goes_to_the_next_slip_once(self):
        self._policy(overtime_mode='approved')
        self._attend(date(2025, 6, 2), 8, 18)
        request = self._overtime(date(2025, 6, 2), 17, 18, approve=False)
        request.with_user(self.staff_user).action_submit()
        june = self._slip()
        self.assertIn('masih menunggu persetujuan', june.warning_text)
        self.assertEqual(self._line(june, 'LEMBUR'), 0)
        june.action_validate()
        request.with_user(self.boss_user).action_approve()
        july = self._slip(first=date(2025, 7, 1), last=date(2025, 7, 31))
        self.assertAlmostEqual(self._line(july, 'LEMBUR'), 150000)
        self.assertTrue(july.policy_day_ids.filtered('overtime_hours').late_claim)
        july.action_validate()
        self.assertEqual(self._line(self._slip(first=date(2025, 8, 1), last=date(2025, 8, 31)), 'LEMBUR'), 0)

    def test_draft_slip_is_marked_not_silently_changed(self):
        self._policy(overtime_mode='approved')
        self._attend(date(2025, 6, 2), 8, 18)
        slip = self._slip()
        self._overtime(date(2025, 6, 2), 17, 18, approve=False).with_user(self.boss_user).action_approve()
        slip.invalidate_recordset()
        self.assertEqual(self._line(slip, 'LEMBUR'), 0)
        self.assertIn('Klik “Hitung”', slip.warning_text)
        slip.action_compute_sheet()
        self.assertAlmostEqual(self._line(slip, 'LEMBUR'), 150000)
        self.assertFalse(slip.policy_stale)

    def test_attendance_split_by_core_overtime_rules(self):
        """Inti memecah absensi yang lebih dari 8 jam menjadi beberapa baris; jam hadirnya tetap harus utuh."""
        self._policy(overtime_mode='approved', late_mode='minute')
        source = self._attend(date(2025, 6, 2), 8, 16)
        self._attend(date(2025, 6, 2), 16, 19).source_attendance_id = source
        self._overtime(date(2025, 6, 2), 17, 19)
        day = self._slip().policy_day_ids
        self.assertEqual(len(day), 1)
        self.assertAlmostEqual(day.attended_hours, 11)
        self.assertAlmostEqual(day.overtime_hours, 2)
        self.assertFalse(day.late_minutes)

    # ------------------------------------------------------------------ lewat tengah malam
    def _attend_past_midnight(self, day):
        """Hadir 08.00–01.00. Dipastikan benar-benar dipecah inti pada pukul 00.00, supaya tesnya tidak lulus tanpa menguji apa pun."""
        source = self._attend(day, 8, 25)
        pieces = self.env['hr.attendance'].search([('source_attendance_id', '=', source.id)])
        self.assertIn(day + timedelta(days=1), pieces.mapped('date'))
        return source

    def _rows(self, slip):
        return slip.policy_day_ids.grouped('date')

    def test_after_midnight_is_not_an_arrival_the_next_day(self):
        self._policy(overtime_mode='approved', overtime_break_after=0, late_mode='minute', absence_mode='auto')
        self._attend_past_midnight(date(2025, 6, 2))
        self._attend_past_midnight(date(2025, 6, 4))
        self._attend(date(2025, 6, 5), 9, 17)
        rows = self._rows(self._slip())
        self.assertAlmostEqual(rows[date(2025, 6, 2)].attended_hours, 17)
        self.assertEqual((rows[date(2025, 6, 3)].arrival, rows[date(2025, 6, 3)].attended_hours, rows[date(2025, 6, 3)].absence_days), (False, 0, 1))
        self.assertEqual((rows[date(2025, 6, 5)].arrival, rows[date(2025, 6, 5)].late_minutes), ('09.00', 55))    # toleransi 5 menit
        self.assertAlmostEqual(rows[date(2025, 6, 5)].attended_hours, 8)

    def test_past_midnight_at_the_edge_of_the_period(self):
        """Hari terakhir periode tetap utuh, dan sisanya tidak terbawa ke slip bulan berikutnya."""
        self._policy(overtime_mode='approved', overtime_break_after=0, absence_mode='auto')
        self._attend_past_midnight(date(2025, 6, 30))
        self._overtime(date(2025, 6, 30), 22, 1)
        self._attend(date(2025, 7, 2))
        june = self._slip()
        last = self._rows(june)[date(2025, 6, 30)]
        self.assertAlmostEqual(last.attended_hours, 17)
        self.assertAlmostEqual(last.overtime_hours, 3)
        june.action_validate()
        july = self._slip(first=date(2025, 7, 1), last=date(2025, 7, 31))
        first = self._rows(july)[date(2025, 7, 1)]
        self.assertEqual((first.arrival, first.attended_hours, first.absence_days), (False, 0, 1))
        self.assertFalse(july.policy_day_ids.filtered('overtime_hours'))

    def test_request_dated_after_midnight(self):
        """Lembur 00.00–01.00 boleh diajukan dengan tanggal keesokan harinya, juga pada hari pertama periode."""
        self._policy(overtime_mode='approved', overtime_break_after=0)
        for day in (date(2025, 6, 2), date(2025, 6, 30)):
            self._attend_past_midnight(day)
            self._overtime(day + timedelta(days=1), 0, 1)
        self.assertAlmostEqual(self._rows(self._slip())[date(2025, 6, 3)].overtime_hours, 1)
        july = self._slip(first=date(2025, 7, 1), last=date(2025, 7, 31))
        self.assertAlmostEqual(self._rows(july)[date(2025, 7, 1)].overtime_hours, 1)

    def test_overtime_straight_from_attendance_past_midnight(self):
        self._policy(overtime_mode='attendance', overtime_break_after=0)
        self._attend_past_midnight(date(2025, 6, 2))
        overtime = self._slip().policy_day_ids.filtered('overtime_hours')
        self.assertEqual(overtime.date, date(2025, 6, 2))
        self.assertAlmostEqual(overtime.overtime_hours, 8)

    def test_missing_hours_are_not_attendance(self):
        """Aturan waktu “kurang dari” mencatat jam yang kurang sebagai baris absensi; itu bukan kehadiran."""
        self._policy(overtime_mode='approved', overtime_break_after=0, absence_mode='auto')
        self.env['hr.time.rule'].create({
            'name': 'Jam kurang (uji)', 'threshold_operator': 'less_than', 'calendar_source': 'employee', 'quantity_period': 'day',
            'condition_work_entry_type_ids': [Command.set(self.company.attendance_work_entry_type_id.ids)],
            'work_entry_type_id': self.env.ref('hr_work_entry.generic_work_entry_type_overtime').id})
        short = self._attend(date(2025, 6, 3), 8, 10)
        # Penanda satu detik pada hari tanpa absensi, seperti yang dibuat pendeteksi ketidakhadiran bawaan.
        absent = self.env['hr.attendance'].create({
            'employee_id': self.employee.id, 'check_in': datetime(2025, 6, 3, 17), 'check_out': datetime(2025, 6, 3, 17, 0, 1),
            'in_mode': 'technical', 'out_mode': 'technical', 'state': 'validated'})
        for source in (short, absent):
            self.assertEqual(source.overtime_attendance_ids.time_rule_id.mapped('threshold_operator'), ['less_than'])
        rows = self._rows(self._slip())
        self.assertAlmostEqual(rows[date(2025, 6, 3)].attended_hours, 2)
        self.assertEqual((rows[date(2025, 6, 4)].arrival, rows[date(2025, 6, 4)].absence_days), (False, 1))

    # ------------------------------------------------------------------ siapa boleh apa
    def test_employee_asks_and_the_superior_decides(self):
        Request = self.env['hr.overtime.request'].with_user(self.staff_user)
        request = Request.create({'date': date(2025, 6, 2), 'hour_from': 17, 'hour_to': 19, 'reason': 'Kejar tenggat'})
        self.assertEqual((request.employee_id, request.approver_id), (self.employee, self.boss_user))
        request.action_submit()
        self.assertTrue(request.sudo().activity_ids.filtered(lambda a: a.user_id == self.boss_user))
        with self.assertRaises(UserError):
            request.action_approve()
        with self.assertRaises(UserError):
            request.write({'state': 'approved'})
        mine = request.with_user(self.boss_user)
        self.assertTrue(mine.can_approve)
        mine.write({'hour_to': 18})
        mine.action_approve()
        self.assertEqual((request.state, request.decided_by_id), ('approved', self.boss_user))
        self.assertFalse(request.sudo().activity_ids)
        with self.assertRaises((AccessError, UserError)):
            request.write({'hour_to': 23})
        with self.assertRaises(UserError):
            mine.write({'hour_to': 23})
        with self.assertRaises(UserError):
            mine.unlink()

    def test_others_cannot_see_or_ask_for_someone_else(self):
        request = self._overtime(date(2025, 6, 2), approve=False)
        stranger = self.env['res.users'].create({'name': 'Orang Lain', 'login': 'orang_lain_uji', 'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.assertFalse(self.env['hr.overtime.request'].with_user(stranger).search([('id', '=', request.id)]))
        with self.assertRaises(AccessError):
            self.env['hr.overtime.request'].with_user(stranger).create({'employee_id': self.employee.id, 'date': date(2025, 6, 3), 'hour_from': 17, 'hour_to': 18, 'reason': 'x', 'approver_id': stranger.id})
        with self.assertRaises(AccessError):
            self.env['hr.payroll.policy'].with_user(self.staff_user).search([]).mapped('name')
            self.env['hr.payroll.policy'].with_user(self.staff_user).create({'name': 'x'})

    def test_superior_enters_for_the_team(self):
        request = self.env['hr.overtime.request'].with_user(self.boss_user).create({'employee_id': self.employee.id, 'date': date(2025, 6, 2), 'hour_from': 17, 'hour_to': 18, 'reason': 'Stok opname'})
        request.action_approve()
        self.assertEqual(request.state, 'approved')

    def test_overlapping_requests(self):
        self._overtime(date(2025, 6, 2), 22, 2, approve=False)
        with self.assertRaises(ValidationError):
            self._overtime(date(2025, 6, 3), 1, 3, approve=False)
        self._overtime(date(2025, 6, 3), 2, 3, approve=False)

    def test_every_employee_finds_the_overtime_menu(self):
        staff = new_test_user(self.env, 'staf_menu_lembur', groups='base.group_user')
        self.assertFalse(staff.has_group('hr_attendance.group_hr_attendance_own'))
        visible = self.env['ir.ui.menu'].with_user(staff)._visible_menu_ids()
        for menu in ('hr_attendance.menu_hr_attendance_root', 'clickerp_payroll_policy.menu_attendance_overtime'):
            self.assertIn(self.env.ref(menu).id, visible)
        self.assertNotIn(self.env.ref('clickerp_payroll_policy.menu_payroll_policy').id, visible)
