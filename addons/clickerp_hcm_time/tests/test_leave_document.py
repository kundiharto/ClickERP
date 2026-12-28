from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from .test_attendance import TimeCase

MINE, HR = 'hcm_leave_document', 'hcm_leave_document_hr'


@tagged('post_install', '-at_install')
class TestLeaveDocument(TimeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer_leave = new_test_user(cls.env, 'surat_petugas', groups='base.group_user,hr.group_hr_manager,hr_holidays.group_hr_holidays_user')
        cls.sick = cls.env['hr.work.entry.type'].create({'name': 'Demam Berdarah Uji', 'code': 'SURATUJI', 'count_as': 'absence', 'requires_allocation': False, 'support_document': True, 'leave_validation_type': 'manager'})
        cls.staff.leave_manager_id = cls.boss_user
        cls.policy.write({'reminder_user_id': cls.officer_leave.id, 'leave_document_days': 3})

    def leave(self, day='2026-06-10', user=None, **vals):
        return self.env['hr.leave'].with_user(user or self.staff_user).create({'employee_id': self.staff.id, 'work_entry_type_id': self.sick.id, 'request_date_from': day, 'request_date_to': day, **vals})

    def open(self, leave, usage):
        self.env.invalidate_all()
        return leave.sudo().activity_ids.filtered(lambda a: a.technical_usage == usage)

    def radar(self, day):
        with freeze_time(f'{day} 03:00:00'):
            self.env['hcm.reminder']._cron_radar()

    def attach(self, leave, user=None):
        return self.env['hcm.leave.document'].with_user(user or self.staff_user).create({'leave_id': leave.id, 'file': BinaryBytes(b'surat'), 'file_name': 'surat.pdf'}).action_save()

    def test_saved_and_reminded(self):
        leave = self.leave()
        todo = self.open(leave, MINE)
        self.assertEqual((leave.state, todo.user_id, str(todo.date_deadline)), ('confirm', self.staff_user, '2026-06-13'))
        self.assertTrue(leave.hcm_document_missing)
        self.assertFalse(self.open(leave, HR), 'SDM belum perlu tahu sebelum batasnya')

    def test_hr_sees_it_after_the_limit(self):
        leave = self.leave()
        self.radar('2026-06-13')
        self.assertFalse(self.open(leave, HR))
        self.radar('2026-06-14')
        self.radar('2026-06-14')
        self.assertEqual(self.open(leave, HR).user_id, self.officer_leave)
        self.assertEqual(len(self.open(leave, MINE)), 1)

    def test_limit_is_a_company_setting(self):
        self.policy.leave_document_days = 10
        leave = self.leave()
        self.assertEqual(str(self.open(leave, MINE).date_deadline), '2026-06-20')
        self.radar('2026-06-14')
        self.assertFalse(self.open(leave, HR))
        self.policy.leave_document_days = 0
        self.assertEqual(str(self.open(leave, MINE).date_deadline), '2026-06-10')
        self.radar('2026-06-11')
        self.assertTrue(self.open(leave, HR))

    def test_gone_after_the_file(self):
        """Juga setelah cutinya disetujui, saat karyawan tidak lagi boleh mengubah pengajuannya."""
        leave = self.leave()
        leave.with_user(self.boss_user).action_approve()
        self.radar('2026-06-14')
        self.assertEqual((leave.state, len(self.open(leave, MINE)), len(self.open(leave, HR))), ('validate', 1, 1))
        self.attach(leave)
        self.assertFalse(self.open(leave, MINE) | self.open(leave, HR))
        self.assertFalse(leave.hcm_document_missing)
        self.radar('2026-06-15')
        self.assertFalse(self.open(leave, MINE) | self.open(leave, HR))
        leave.sudo().attachment_ids.unlink()
        self.assertTrue(self.open(leave, MINE), 'berkas yang dihapus lagi kembali ditagih')

    def test_file_from_the_request_or_the_chatter(self):
        file = self.env['ir.attachment'].with_user(self.staff_user).create({'name': 'surat.pdf', 'raw': b'x', 'res_model': 'hr.leave', 'res_id': 0})     # begini formulir mengunggahnya
        self.assertFalse(self.open(self.leave(supported_attachment_ids=[(6, 0, file.ids)]), MINE))
        later = self.leave('2026-06-11')
        later.with_user(self.staff_user).message_post(body='Suratnya', attachments=[('surat.pdf', b'x')])
        self.assertFalse(self.open(later, MINE))

    def test_gone_when_no_longer_needed(self):
        refused, cancelled, changed = self.leave('2026-06-10'), self.leave('2026-06-11'), self.leave('2026-06-12')
        refused.with_user(self.boss_user).action_refuse()
        cancelled.sudo().state = 'cancel'
        self.assertFalse(self.open(refused, MINE) | self.open(cancelled, MINE))
        self.assertTrue(self.open(changed, MINE))
        self.sick.support_document = False
        self.assertFalse(self.open(changed, MINE))

    def test_dismissed_reminder_comes_back(self):
        leave = self.leave()
        self.open(leave, MINE).with_user(self.staff_user).action_done()
        self.radar('2026-06-11')
        self.assertEqual(len(self.open(leave, MINE)), 1)

    def test_hr_can_waive_it(self):
        leave = self.leave()
        with self.assertRaises((AccessError, UserError)):
            leave.with_user(self.staff_user).action_hcm_waive_document()
        with self.assertRaises((AccessError, UserError)):
            leave.with_user(self.staff_user).hcm_document_waived = True
        leave.with_user(self.officer_leave).action_hcm_waive_document()
        self.assertFalse(self.open(leave, MINE) | self.open(leave, HR))
        self.radar('2026-06-20')
        self.assertFalse(self.open(leave, MINE) | self.open(leave, HR))

    def test_illness_is_not_spread(self):
        leave = self.leave()
        self.radar('2026-06-14')
        for todo in self.open(leave, MINE) | self.open(leave, HR):
            self.assertNotIn('Demam', f'{todo.summary} {todo.note}')
        self.policy.reminder_user_id = self.hr_user         # petugas tanpa hak cuti tidak menerimanya
        other = self.leave('2026-06-09')
        self.radar('2026-06-14')
        self.assertTrue(self.open(other, HR).user_id.has_group('hr_holidays.group_hr_holidays_user'))

    def test_only_the_owner_or_hr_attaches(self):
        leave = self.leave()
        with self.assertRaises((AccessError, UserError)):
            self.attach(leave, self.other_user)
        self.attach(leave, self.officer_leave)
        self.assertEqual(leave.sudo().attachment_ids.name, 'surat.pdf')

    def test_card_and_forgotten_past(self):
        leave = self.leave()
        data = self.env['hcm.my.space'].with_user(self.staff_user).get_data()
        row = next(r for s in data['sections'] if s['key'] == 'leave' for r in s['rows'] if r['badge'] == 'berkas belum ada')
        self.assertEqual((row['action']['res_model'], row['action']['context']['default_leave_id']), ('hcm.leave.document', leave.id))
        old = self.leave('2026-01-05', user=self.env.user)      # sebelum fitur ini ada: tidak ditagih mundur
        old.sudo().activity_ids.unlink()
        self.radar('2026-06-14')
        self.assertFalse(self.open(old, MINE) | self.open(old, HR))
