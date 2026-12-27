"""Serah terima sampai tuntas: yang masuk belakangan, yang gagal dialihkan, dan akun yang dimatikan tanpa Proses Keluar."""
from datetime import timedelta

from freezegun import freeze_time

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged

from .common import HcmCase

TODO = 'mail.mail_activity_data_todo'


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestHandover(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.top_user = new_test_user(cls.env, 'hcm_puncak', groups='base.group_user')
        cls.top = cls.env['hr.employee'].with_context(hcm_no_onboarding=True).create({'name': 'Pimpinan Uji', 'user_id': cls.top_user.id})
        cls.boss.parent_id = cls.top

    def leaving(self, **vals):
        return self.env['hcm.offboarding'].with_user(self.hr_user).create({'employee_id': self.boss.id, 'successor_id': self.other.id, **vals})

    def last_day_passes(self, record):
        with freeze_time(record.last_day + timedelta(days=1)):
            self.env['hr.employee.departure']._cron_apply_departure()

    def job(self, summary='Tugas atasan', user=None):
        return self.staff.activity_schedule(TODO, user_id=(user or self.boss_user).id, summary=summary)

    def personal(self, user, summary='Telepon pelanggan'):
        return self.env['mail.activity'].with_user(user).create({'activity_type_id': self.env.ref(TODO).id, 'summary': summary, 'user_id': user.id}).sudo()

    # ------------------------------------------------------------------ hari terakhir
    def test_work_arriving_after_the_schedule_follows_the_heir(self):
        record = self.leaving()
        record.action_scan()
        record.action_transfer_all()
        record.action_schedule()
        late, own = self.job('Masuk belakangan'), self.personal(self.boss_user)
        self.last_day_passes(record)
        self.assertFalse(self.boss_user.active)
        self.assertEqual((late.exists().user_id, own.exists().user_id), (self.other_user, self.other_user))
        self.assertFalse(record.open_impacts)

    def test_undecided_work_moves_on_the_last_day(self):
        record = self.leaving()
        record.action_schedule()
        self.assertEqual(self.staff.parent_id, self.boss, 'belum berpindah sebelum harinya')
        self.last_day_passes(record)
        self.assertEqual(self.staff.parent_id, self.other)

    def test_kept_work_is_left_alone(self):
        self.env['hr.department'].create({'name': 'Bagian Uji', 'manager_id': self.boss.id})
        record = self.leaving()
        record.action_scan()
        record.impact_ids.filtered(lambda i: i.key == 'department').action_keep()
        record.action_schedule()
        self.last_day_passes(record)
        line = record.impact_ids.filtered(lambda i: i.key == 'department')
        self.assertEqual((line.decision, line.moved), ('keep', 0))

    def test_policy_can_turn_the_last_day_off(self):
        self.policy.final_handover = False
        department = self.env['hr.department'].create({'name': 'Bagian Uji', 'manager_id': self.boss.id})
        record = self.leaving()
        record.action_schedule()
        self.last_day_passes(record)
        self.assertEqual(department.manager_id, self.boss)
        self.assertTrue(record.open_impacts)

    def test_heir_who_left_is_replaced_by_the_superior(self):
        record = self.leaving()
        record.action_schedule()
        self.other.action_archive()
        self.last_day_passes(record)
        self.assertEqual(self.staff.parent_id, self.top)

    def test_what_nobody_can_take_is_reported(self):
        self.boss.parent_id = False
        record = self.leaving(successor_id=False)
        record.successor_id = False
        department = self.env['hr.department'].create({'name': 'Bagian Uji', 'manager_id': self.boss.id})
        record.action_schedule()
        self.last_day_passes(record)
        self.assertFalse(self.boss.active, 'akunnya tetap berakhir tepat waktu')
        self.assertEqual(department.manager_id, self.boss)
        self.assertTrue(record.open_impacts)
        self.assertEqual(record.activity_ids.user_id, self.hr_user)

    # ------------------------------------------------------------------ penerima
    def test_heir_from_the_team_reports_to_the_superior(self):
        record = self.leaving(successor_id=self.staff.id)
        colleague = self.env['hr.employee'].create({'name': 'Rekan Uji', 'parent_id': self.boss.id})
        record.action_scan()
        record.action_transfer_all()
        self.assertEqual((colleague.parent_id, self.staff.parent_id), (self.staff, self.top))
        self.assertFalse(record.open_impacts)

    def test_heir_gets_one_note(self):
        for number in range(3):
            self.job(f'Tugas {number}')
        self.env['hr.department'].create({'name': 'Bagian Uji', 'manager_id': self.boss.id})
        record = self.leaving()
        record.action_scan()
        for line in record.impact_ids.filtered('count'):
            line.action_transfer()
        notes = self.env['mail.activity'].search([('user_id', '=', self.other_user.id), ('res_model', '=', False)])
        self.assertEqual(len(notes), 1)
        self.assertIn('Atasan Uji', notes.summary)
        for text in ('Kegiatan yang belum selesai: 3', 'Bawahan langsung: 1', 'Departemen yang dipimpin: 1'):
            self.assertIn(text, notes.note)

    # ------------------------------------------------------------------ tanpa Proses Keluar
    def test_turning_the_account_off_keeps_the_activities(self):
        foreign, mine, own = self.job(user=self.staff_user), self.staff.with_user(self.hr_user).activity_schedule(TODO, user_id=self.staff_user.id), self.personal(self.staff_user)
        self.staff_user.active = False
        self.assertEqual((foreign | mine | own).exists().user_id, self.boss_user)
        self.assertEqual(len((foreign | mine | own).exists()), 3)

    def test_archiving_the_account_keeps_the_activities(self):
        own = self.personal(self.staff_user)
        self.staff_user.action_archive()
        self.assertEqual(own.exists().user_id, self.boss_user)

    def test_account_without_superior_behaves_as_before(self):
        own = self.personal(self.top_user)
        self.top_user.action_archive()
        self.assertFalse(own.exists())

    def test_archiving_the_employee_hands_the_team_to_the_superior(self):
        self.boss.action_archive()
        self.assertEqual(self.staff.parent_id, self.top)

    def test_archiving_two_levels_at_once(self):
        (self.boss | self.top).action_archive()
        self.assertFalse(self.staff.parent_id)

    # ------------------------------------------------------------------ satu pintu
    def test_end_of_collaboration_opens_the_same_process(self):
        action = self.boss.with_user(self.hr_user).action_new_departure()
        self.assertEqual((action['res_model'], action['context']['default_employee_id']), ('hcm.offboarding', self.boss.id))
        record = self.leaving()
        self.assertEqual(self.boss.with_user(self.hr_user).action_new_departure()['res_id'], record.id)

    def test_contract_end_date_becomes_the_last_day(self):
        day = self.today() + timedelta(days=9)
        record = self.env['hcm.offboarding'].with_user(self.hr_user).with_context(default_dismissal_date=day).create({'employee_id': self.boss.id})
        self.assertEqual((record.last_day, record.notice_date), (day, self.today()))
        past = self.today() - timedelta(days=9)
        record = self.env['hcm.offboarding'].with_user(self.hr_user).with_context(default_dismissal_date=past).create({'employee_id': self.staff.id})
        self.assertEqual((record.last_day, record.notice_date), (past, past))

    def test_reason_is_never_guessed(self):
        self.assertFalse(self.env['hr.employee.departure'].default_get(['departure_reason_id']).get('departure_reason_id'))

    def test_late_handover_keeps_the_real_last_day(self):
        left = self.today() - timedelta(days=40)
        self.boss.sudo().current_version_id.write({'contract_date_start': left - timedelta(days=300), 'contract_date_end': left})
        self.boss.action_archive()
        action = self.boss.with_user(self.hr_user).action_hcm_offboarding()
        record = self.env['hcm.offboarding'].with_user(self.hr_user).with_context(action['context']).create({'successor_id': self.other.id})
        self.assertEqual((record.last_day, record.is_late), (left, True))

    def test_handover_after_the_account_is_gone(self):
        department = self.env['hr.department'].create({'name': 'Bagian Uji', 'manager_id': self.boss.id})
        self.boss.action_archive()
        action = self.boss.with_user(self.hr_user).action_hcm_offboarding()
        record = self.env['hcm.offboarding'].with_user(self.hr_user).with_context(action['context']).create({'successor_id': self.other.id})
        self.assertTrue(record.is_late)
        with self.assertRaises(UserError):
            record.action_schedule()
        record.action_finish_late()
        self.assertEqual((record.state, department.manager_id), ('done', self.other))
        self.assertFalse(self.boss.active)
        self.assertFalse(record.departure_id)
