from datetime import date, datetime

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.clickerp_hcm.tests.common import HcmCase

NOW = '2026-06-10 10:00:00'     # Rabu 17.00 WIB


class TimeCase(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer = new_test_user(cls.env, 'waktu_petugas', groups='base.group_user,hr_attendance.group_hr_attendance_user')
        for name in ('hr_attendance.group_hr_attendance_own', 'hr_holidays.group_hr_holidays_employee'):       # sama dengan akun baru sungguhan
            cls.env.ref(name).user_ids |= cls.staff_user | cls.boss_user | cls.other_user | cls.officer
        cls.company.country_id = cls.env.ref('base.id')         # aturan waktu bawaan yang memecah jam lembur hanya berjalan bila negaranya terisi
        (cls.staff | cls.boss | cls.other).write({'tz': 'Asia/Jakarta'})
        cls.staff.hcm_code, cls.boss.hcm_code = 'UJI-7', 'UJI-8'
        cls.Attendance = cls.env['hr.attendance']

    def setUp(self):
        super().setUp()
        freezer = freeze_time(NOW)
        freezer.start()
        self.addCleanup(freezer.stop)

    def rows(self, employee=None):
        return self.Attendance.search([('employee_id', '=', (employee or self.staff).id)], order='check_in')

    def span(self, employee=None):
        """Satu-satunya kehadiran yang tercatat: (masuk, keluar), setelah pecahan lemburnya disatukan."""
        (_row, start, stop), = self.rows(employee)._hcm_spans()
        return start, stop


@tagged('post_install', '-at_install')
class TestImport(TimeCase):

    def load(self, *lines, header='Kode;Waktu', **vals):
        return self.env['hcm.attendance.import'].with_user(self.officer).create({'file': BinaryBytes('\n'.join([header, *lines]).encode()), 'file_name': 'uji.csv', **vals})

    def test_import_in_company_time(self):
        run = self.load('UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 07:59', 'UJI-7;08/06/2026 17:03', 'UJI-9;08/06/2026 08:00')
        self.assertEqual((run.ready_count, run.error_count, len(self.rows())), (1, 1, 0))
        run.action_import()
        self.assertEqual(self.span(), (datetime(2026, 6, 8, 0, 58), datetime(2026, 6, 8, 10, 3)))
        self.assertEqual((run.state, run.done_count, run.error_count), ('done', 1, 1))
        with self.assertRaises(UserError):
            run.action_import()

    def test_same_file_twice_changes_nothing(self):
        lines = ['UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 17:03', 'UJI-7;09/06/2026 08:01']
        self.load(*lines).action_import()
        before = [(r.check_in, r.check_out) for r in self.rows()]
        again = self.load(*lines)
        self.assertEqual((again.ready_count, again.duplicate_count), (0, 2))
        with self.assertRaises(UserError):
            again.action_import()
        self.assertEqual([(r.check_in, r.check_out) for r in self.rows()], before)

    def test_two_open_drafts_do_not_double(self):
        lines = ['UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 17:03', 'UJI-8;08/06/2026 08:00']
        first, second = self.load(*lines), self.load(*lines)
        first.action_import()
        with self.assertRaises(UserError):
            second.action_import()
        self.assertEqual(self.span(), (datetime(2026, 6, 8, 0, 58), datetime(2026, 6, 8, 10, 3)))

    def test_single_punch_then_completed(self):
        self.load('UJI-7;08/06/2026 07:58').action_import()
        row = self.rows()
        self.assertTrue(row.hcm_single)
        self.assertEqual(row.worked_hours, 0)
        issue = self.env['hcm.attendance.issue'].search([('employee_id', '=', self.staff.id), ('kind', '=', 'single')])
        self.assertEqual(issue.state, 'open')
        self.load('UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 17:03').action_import()
        self.assertEqual((self.rows()._hcm_spans()[0][0], row.hcm_single, self.span()[1], issue.state), (row, False, datetime(2026, 6, 8, 10, 3), 'resolved'))

    def test_manual_attendance_wins(self):
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-08 01:30:00', 'check_out': '2026-06-08 09:00:00'})
        run = self.load('UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 17:03')
        self.assertEqual((run.ready_count, run.duplicate_count), (0, 1))
        self.assertIn('08.30–16.00', run.line_ids.message)

    def test_night_shift_and_future(self):
        run = self.load('UJI-7;08/06/2026 21:55', 'UJI-7;09/06/2026 03:10', 'UJI-7;11/06/2026 08:00')
        self.assertEqual((run.ready_count, run.error_count), (1, 1))
        run.action_import()
        self.assertEqual(self.span(), (datetime(2026, 6, 8, 14, 55), datetime(2026, 6, 8, 20, 10)))

    def test_paid_day_is_refused(self):
        day = self.env['hr.payslip.policy.day']
        self.patch(type(day), '_counted_dates', lambda s, employee, first, last: {date(2026, 6, 8)})
        run = self.load('UJI-7;08/06/2026 07:58', 'UJI-7;08/06/2026 17:03')
        self.assertEqual((run.ready_count, run.error_count), (0, 1))

    def test_two_people_with_one_code_match_nobody(self):
        self.staff.barcode = 'UJI-8'        # kode yang sama sudah menjadi Kode Karyawan orang lain
        run = self.load('UJI-8;08/06/2026 07:58')
        self.assertEqual(run.line_ids.employee_id, self.staff)      # Nomor Badge didahulukan

    def test_error_report_is_safe(self):
        run = self.load('=1+1;08/06/2026 07:58', 'UJI-7;08/06/2026 07:58')
        attachment = self.env['ir.attachment'].browse(int(run.action_errors()['url'].split('/')[3].split('?')[0]))
        text = bytes(attachment.raw).decode('utf-8-sig')
        self.assertIn("'=1+1", text)
        self.assertNotIn(';=1+1', text)

    def test_only_officers(self):
        with self.assertRaises(AccessError):
            self.env['hcm.attendance.import'].with_user(self.staff_user).create({'file': BinaryBytes(b'Kode;Waktu\nUJI-7;08/06/2026 07:58')})
        with self.assertRaises(UserError):
            self.load('UJI-7;08/06/2026 07:58').write({'state': 'done'})


@tagged('post_install', '-at_install')
class TestCorrection(TimeCase):

    def correction(self, user=None, **vals):
        return self.env['hcm.attendance.correction'].with_user(user or self.staff_user).create({'employee_id': self.staff.id, 'date': '2026-06-08', 'hour_in': 8, 'hour_out': 17, 'reason': 'Mesin mati', **vals})

    def test_flow(self):
        old = self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-08 03:00:00', 'check_out': '2026-06-08 10:00:00'})
        rec = self.correction()
        self.assertEqual((rec.approver_id, rec.recorded), (self.boss_user, '10.00–17.00'))
        rec.action_submit()
        self.assertEqual(rec.sudo().activity_ids.user_id, self.boss_user)
        with self.assertRaises(UserError):
            rec.action_approve()
        with self.assertRaises(UserError):
            rec.write({'hour_in': 7})
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual((rec.state, rec.attendance_id, self.span(), rec.before), ('approved', old, (datetime(2026, 6, 8, 1), datetime(2026, 6, 8, 10)), '10.00–17.00'))
        self.assertFalse(rec.sudo().activity_ids)
        with self.assertRaises(UserError):
            rec.with_user(self.boss_user).action_approve()

    def test_day_with_overtime_is_one_span(self):
        """Lembur bawaan memecah harinya. Koreksi tetap melihat dan meninggalkan satu kehadiran."""
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-08 01:00:00', 'check_out': '2026-06-08 13:00:00'})
        self.assertGreater(len(self.rows()), 1)
        rec = self.correction(hour_out=19)
        self.assertEqual(rec.recorded, '08.00–20.00')
        rec.action_submit()
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual(self.span(), (datetime(2026, 6, 8, 1), datetime(2026, 6, 8, 12)))
        self.assertAlmostEqual(sum((r.check_out - r.check_in).total_seconds() for r in self.rows()) / 3600, 11)

    def test_missing_day_is_created(self):
        rec = self.correction(hour_in=22, hour_out=6)
        rec.action_submit()
        rec.with_user(self.officer).action_approve()
        self.assertEqual(self.span(), (datetime(2026, 6, 8, 15), datetime(2026, 6, 8, 23)))

    def test_officer_cannot_decide_own(self):
        self.other.user_id = self.officer
        rec = self.correction(self.officer, employee_id=self.other.id)
        rec.action_submit()
        with self.assertRaises(UserError):
            rec.action_approve()

    def test_strangers(self):
        rec = self.correction()
        rec.action_submit()
        with self.assertRaises(AccessError):
            rec.with_user(self.other_user).read(['reason'])
        with self.assertRaises(AccessError):
            self.correction(self.other_user)
        with self.assertRaises(UserError):
            rec.write({'state': 'approved'})

    def test_limits(self):
        with self.assertRaises(ValidationError):
            self.correction(date='2026-05-01').action_submit()
        with self.assertRaises(ValidationError):
            self.correction(date='2026-06-11').action_submit()
        self.correction(self.officer, date='2026-05-04').action_submit()
        self.patch(type(self.env['hr.payslip.policy.day']), '_counted_dates', lambda s, employee, first, last: {date(2026, 6, 8)})
        with self.assertRaises(ValidationError):
            self.correction().action_submit()

    def test_refuse_needs_a_reason(self):
        rec = self.correction()
        rec.action_submit()
        with self.assertRaises(UserError):
            rec.with_user(self.boss_user).action_refuse()
        rec.with_user(self.boss_user).refuse_reason = 'Jamnya keliru'
        rec.with_user(self.boss_user).action_refuse()
        self.assertEqual((rec.state, len(self.rows())), ('refused', 0))
        rec.action_reset()
        self.assertEqual(rec.state, 'draft')

    def test_substitute_decides_while_the_boss_is_away(self):
        rec = self.correction()
        rec.action_submit()
        self.env['clickerp.approval.delegation'].with_user(self.boss_user).create({'user_id': self.boss_user.id, 'substitute_id': self.other_user.id, 'date_from': '2026-06-10', 'date_to': '2026-06-12', 'reason': 'Cuti'})
        self.env.invalidate_all()
        self.assertEqual(rec.sudo().activity_ids.user_id, self.other_user)
        self.assertEqual(self.env['hcm.attendance.correction'].with_user(self.other_user).search([('can_decide', '=', True)]), rec)
        rec.with_user(self.other_user).action_approve()
        self.assertEqual((rec.state, rec.decided_by_id), ('approved', self.other_user))


@tagged('post_install', '-at_install')
class TestOwnAttendance(TimeCase):

    def test_own_times_are_locked(self):
        mine = self.Attendance.with_user(self.staff_user)
        with self.assertRaises(UserError):
            mine.create({'employee_id': self.staff.id, 'check_in': '2026-06-08 01:00:00', 'check_out': '2026-06-08 10:00:00'})
        row = mine.create({'employee_id': self.staff.id, 'check_in': NOW})
        for vals in ({'check_in': '2026-06-10 01:00:00'}, {'check_out': '2026-06-10 11:00:00'}):
            with self.assertRaises(UserError):
                row.write(vals)
        with self.assertRaises(UserError):
            row.unlink()
        row.write({'check_out': NOW})
        with self.assertRaises(UserError):
            row.write({'check_out': NOW})

    def test_policy_can_open_the_lock(self):
        self.policy.self_edit_lock = False
        self.Attendance.with_user(self.staff_user).create({'employee_id': self.staff.id, 'check_in': '2026-06-08 01:00:00', 'check_out': '2026-06-08 10:00:00'})

    def press(self, latitude=-6.2, longitude=106.8, mode='systray'):
        return self.staff.with_user(self.staff_user).sudo()._attendance_action_change({'mode': mode, 'latitude': latitude, 'longitude': longitude})

    def test_location_needs_consent(self):
        self.policy.location_mode = 'record'
        self.assertTrue(self.company.attendance_device_tracking)
        self.press()
        self.assertFalse(self.rows().in_latitude or self.rows().in_longitude)
        self.staff.with_user(self.staff_user)._hcm_set_location_consent(True)
        self.press()
        self.assertAlmostEqual(self.rows().out_latitude, -6.2, 3)
        self.staff.with_user(self.staff_user)._hcm_set_location_consent(False)
        self.assertFalse(self.staff.hcm_location_consent)
        with self.assertRaises(UserError):
            self.staff.with_user(self.hr_manager)._hcm_set_location_consent(True)

    def test_area(self):
        self.policy.write({'area_ids': [(0, 0, {'name': 'Kantor Uji', 'latitude': -6.2, 'longitude': 106.8, 'radius': 100})], 'location_mode': 'area', 'area_rule': 'block'})
        with self.assertRaises(UserError):
            self.press()
        self.staff.with_user(self.staff_user)._hcm_set_location_consent(True)
        with self.assertRaises(UserError):
            self.press(longitude=106.81)
        with self.assertRaises(UserError):
            self.press(latitude=0, longitude=0)
        self.assertFalse(self.rows())
        self.press()
        self.assertEqual(self.rows().hcm_area, 'inside')
        self.policy.area_rule = 'warn'
        self.assertEqual(self.press(longitude=106.81)['type'], 'warning')
        self.assertEqual(self.rows().hcm_area, 'outside')

    def test_kiosk_is_not_measured(self):
        self.policy.write({'area_ids': [(0, 0, {'name': 'Kantor Uji', 'latitude': -6.2, 'longitude': 106.8, 'radius': 100})], 'location_mode': 'area', 'area_rule': 'block'})
        self.press(latitude=0, longitude=0, mode='kiosk')
        self.assertFalse(self.rows().hcm_area)

    def test_block_needs_an_area(self):
        with self.assertRaises(ValidationError):
            self.policy.write({'location_mode': 'area', 'area_rule': 'block'})


@tagged('post_install', '-at_install')
class TestIssues(TimeCase):

    def issues(self, kind):
        self.env['hcm.attendance.issue']._sync(self.company)
        return self.env['hcm.attendance.issue'].search([('employee_id', '=', self.staff.id), ('kind', '=', kind)])

    def test_forgotten_checkout_closes_itself(self):
        row = self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-09 01:00:00'})
        issue = self.issues('open')
        self.assertEqual((issue.state, issue.date), ('open', date(2026, 6, 9)))
        self.assertEqual(self.issues('open'), issue)
        row.check_out = '2026-06-09 10:00:00'
        self.assertEqual(self.issues('open').state, 'resolved')

    def test_recent_checkin_is_fine(self):
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-10 01:00:00'})
        self.assertFalse(self.issues('open'))

    def test_ignored_stays_ignored(self):
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-09 01:00:00'})
        issue = self.issues('open')
        issue.with_user(self.officer).action_ignore()
        self.assertEqual((self.issues('open').state, issue.decided_by_id), ('ignored', self.officer))

    def test_double_checkin(self):
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-09 01:00:00', 'check_out': '2026-06-09 01:01:00'})
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-09 01:03:00', 'check_out': '2026-06-09 10:00:00'})
        self.assertEqual(len(self.issues('duplicate')), 1)
