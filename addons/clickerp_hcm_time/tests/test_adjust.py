from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from .test_attendance import TimeCase


@tagged('post_install', '-at_install')
class TestTimeAdjust(TimeCase):
    """Cuti, lembur, dan koreksi absen: yang diminta tetap tercatat, karyawannya dikabari atau dimintai persetujuan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kind, cls.sick = cls.env['hr.work.entry.type'].create([
            {'name': name, 'code': code, 'count_as': 'absence', 'requires_allocation': False, 'leave_validation_type': 'manager'} for name, code in (('Cuti Uji', 'CUTIUJI'), ('Izin Uji', 'IZINUJI'))])
        cls.staff.leave_manager_id = cls.boss_user
        cls.Change = cls.env['clickerp.approval.change']

    def leave(self, first='2026-06-15', last='2026-06-19'):
        return self.env['hr.leave'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'work_entry_type_id': self.kind.id, 'request_date_from': first, 'request_date_to': last})

    def labels(self, record):
        return set(self.Change.search([('res_model', '=', record._name), ('res_id', '=', record.id)]).mapped('label'))

    def told(self, record):
        """Kabar ke karyawannya, lewat riwayat dokumen atau langsung."""
        return self.env['mail.message'].sudo().search([('partner_ids', 'in', self.staff_user.partner_id.ids), ('model', 'in', [record._name, False]), ('body', 'ilike', 'dengan perubahan')])

    # ------------------------------------------------------------------ cuti
    def test_leave_waits_for_the_employee(self):
        leave = self.leave()
        mine = leave.with_user(self.boss_user)
        mine.write({'request_date_to': '2026-06-17'})
        self.assertTrue(mine.adjust_changed)
        mine.action_approve()
        self.assertEqual((leave.state, leave.adjust_waiting), ('confirm', True))
        self.assertEqual(len(self.told(leave)), 1)
        mine.action_approve()
        self.assertEqual(len(self.told(leave)), 1, 'diklik lagi: tidak dikabarkan dua kali')
        with self.assertRaises(UserError):
            mine.action_adjust_accept()
        leave.action_adjust_accept()
        self.assertEqual((leave.state, leave.adjust_waiting, leave.request_date_to), ('validate', False, date(2026, 6, 17)))
        self.assertEqual(self.labels(leave), {'Sampai', 'Lama'})
        self.assertEqual(self.Change.search([('res_model', '=', 'hr.leave'), ('res_id', '=', leave.id)]).user_id, self.boss_user)

    def test_leave_changed_again_while_waiting(self):
        leave = self.leave()
        mine = leave.with_user(self.boss_user)
        mine.request_date_to = '2026-06-17'
        mine.action_approve()
        mine.request_date_to = '2026-06-16'
        self.assertFalse(leave.adjust_waiting, 'yang dilihat karyawan sudah tidak berlaku')
        with self.assertRaises(UserError):
            leave.action_adjust_accept()

    def test_leave_counter_offer_by_the_employee(self):
        leave = self.leave()
        mine = leave.with_user(self.boss_user)
        mine.request_date_to = '2026-06-17'
        mine.action_approve()
        leave.request_date_to = '2026-06-18'
        self.assertEqual((leave.adjust_waiting, leave.adjust_changed), (False, False), 'pengajuan baru dari karyawannya')
        mine.action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_leave_applies_at_once_when_set_so(self):
        self.policy.adjust_confirm_leave = False
        leave = self.leave()
        leave.with_user(self.boss_user).work_entry_type_id = self.sick
        leave.with_user(self.boss_user).action_approve()
        self.assertEqual((leave.state, leave.work_entry_type_id), ('validate', self.sick))
        self.assertIn('Jenis', self.labels(leave))
        self.assertEqual(len(self.told(leave)), 1)

    def test_leave_untouched_or_edited_by_its_owner(self):
        leave = self.leave()
        leave.request_date_to = '2026-06-16'
        self.assertFalse(leave.adjust_changed, 'dibetulkan karyawannya sendiri')
        leave.with_user(self.boss_user).action_approve()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(self.labels(leave))

    def test_leave_refused_while_waiting(self):
        leave = self.leave()
        mine = leave.with_user(self.boss_user)
        mine.request_date_to = '2026-06-17'
        mine.action_approve()
        mine.action_refuse()
        self.assertFalse(leave.adjust_waiting)
        self.assertFalse(leave.sudo().activity_ids.filtered(lambda a: a.user_id == self.staff_user))

    # ------------------------------------------------------------------ koreksi absen
    def correction(self, **vals):
        rec = self.env['hcm.attendance.correction'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'date': '2026-06-08', 'hour_in': 8, 'hour_out': 17, 'reason': 'Mesin mati', **vals})
        rec.action_submit()
        return rec

    def test_correction_shortened(self):
        self.staff.attendance_manager_id = self.boss_user
        rec = self.correction()
        mine = rec.with_user(self.boss_user)
        with Form(mine) as form:
            form.hour_in = 8.5
            self.assertTrue(form.adjust_changed)
        mine.action_approve()
        self.assertEqual((rec.state, rec.hour_in), ('approved', 8.5))
        start, _stop = self.span()
        self.assertEqual((start.hour, start.minute), (1, 30), '08.30 WIB')
        self.assertEqual(self.labels(rec), {'Jam Masuk', 'Lama di Kantor'})
        self.assertEqual(len(self.told(rec)), 1)

    def test_correction_not_longer_and_not_by_others(self):
        self.staff.attendance_manager_id = self.boss_user
        rec = self.correction()
        with self.assertRaisesRegex(UserError, 'tidak boleh lebih besar'), self.cr.savepoint():
            rec.with_user(self.boss_user).hour_out = 19
        with self.assertRaises(UserError), self.cr.savepoint():
            rec.hour_out = 16
        for vals in ({'date': '2026-06-07'}, {'reason': 'x'}, {'hour_in': 9, 'reason': 'x'}, {'employee_id': self.other.id}):
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                rec.with_user(self.boss_user).write(vals)
        self.policy.adjust_mode = 'no'
        with self.assertRaises(UserError), self.cr.savepoint():
            rec.with_user(self.boss_user).hour_in = 9

    def test_correction_waits_when_set_so(self):
        self.staff.attendance_manager_id = self.boss_user
        self.policy.adjust_confirm_correction = True
        rec = self.correction()
        rec.with_user(self.boss_user).hour_in = 9
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual(rec.state, 'submitted')
        self.assertFalse(self.rows(), 'absensinya belum berubah')
        rec.action_adjust_accept()
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(self.span()[0].hour, 2, '09.00 WIB')

    def test_withdrawn_starts_clean(self):
        self.staff.attendance_manager_id = self.boss_user
        rec = self.correction()
        rec.with_user(self.boss_user).hour_in = 9
        rec.action_reset()
        self.assertFalse(rec.adjust_changed)
        rec.hour_in = 8
        rec.action_submit()
        self.assertFalse(rec.adjust_changed)

    # ------------------------------------------------------------------ lembur
    def overtime(self):
        rec = self.env['hr.overtime.request'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'date': '2026-06-09', 'hour_from': 17, 'hour_to': 21, 'reason': 'Stok opname'})
        rec.action_submit()
        return rec

    def test_overtime(self):
        rec = self.overtime()
        self.assertEqual(rec.approver_id, self.boss_user)
        rec.with_user(self.boss_user).hour_to = 19
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual((rec.state, rec.hours), ('approved', 2))
        self.assertEqual(self.labels(rec), {'Sampai Jam', 'Lama'})
        self.assertEqual(len(self.told(rec)), 1)

    def test_overtime_may_still_be_raised(self):
        """Sejak dulu boleh; tidak menjadi lebih ketat."""
        rec = self.overtime()
        rec.with_user(self.boss_user).hour_to = 22
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual(rec.state, 'approved')
        self.assertIn('up', self.Change.search([('res_model', '=', rec._name), ('res_id', '=', rec.id)]).mapped('move'))

    def test_overtime_approved_from_draft(self):
        rec = self.env['hr.overtime.request'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'date': '2026-06-09', 'hour_from': 17, 'hour_to': 21, 'reason': 'Stok opname'})
        rec.with_user(self.boss_user).action_approve()
        self.assertEqual(rec.state, 'approved')
        self.assertFalse(self.labels(rec))
