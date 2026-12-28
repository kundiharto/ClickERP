from datetime import timedelta

from freezegun import freeze_time
from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger
from odoo.tools.binary import BinaryBytes

from .common import HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestDocument(HcmCase):

    def document(self, days=None, kind='certificate', **vals):
        expiry = self.today() + timedelta(days=days) if days is not None else False
        return self.env['hcm.document'].create({'employee_id': self.staff.id, 'type_id': self.env.ref(f'clickerp_hcm.doctype_{kind}').id, 'date_expiry': expiry, **vals})

    def test_states(self):
        for days, state in ((61, 'valid'), (60, 'expiring'), (0, 'expiring'), (-1, 'expired'), (None, 'incomplete')):
            self.assertEqual(self.document(days).state, state, days)
        self.assertEqual(self.document(kind='training').state, 'valid')
        due = self.env['hcm.document'].search([('state', 'in', ['expired'])])
        self.assertTrue(due and all(d.state == 'expired' for d in due))

    def test_renewal_keeps_history(self):
        old = self.document(5, number='A-1')
        new = self.env['hcm.document'].browse(old.with_user(self.hr_user).action_renew()['res_id'])
        self.assertEqual((new.version, new.previous_id, old.is_latest, old.state), (2, old, False, 'replaced'))
        with self.assertRaises(UserError):
            old.with_user(self.hr_manager).number = 'B-2'
        with self.assertRaises(UserError):
            old.with_user(self.hr_manager).unlink()
        with self.assertRaises(UserError):
            old.action_renew()
        with self.assertRaises(UserError):
            new.with_user(self.hr_manager).is_latest = False

    def test_radar_reminds_once_per_threshold(self):
        self.policy.reminder_user_id = self.hr_user
        document = self.document(45)
        radar = self.env['hcm.reminder']
        radar._cron_radar()
        activity = document.activity_ids
        self.assertEqual((len(activity), activity.user_id), (1, self.hr_user))
        radar._cron_radar()
        self.assertEqual(document.activity_ids, activity, 'pengulangan tidak menambah apa pun')
        with freeze_time(self.today() + timedelta(days=20)):
            self.env.invalidate_all()
            radar._cron_radar()
        self.assertEqual(document.activity_ids, activity, 'ambang berikutnya memperbarui kegiatan yang sama')
        self.assertIn('25 hari', activity.summary)
        activity.unlink()
        radar._cron_radar()
        self.assertFalse(document.activity_ids, 'yang sudah ditutup tidak dibuka lagi pada ambang yang sama')
        self.assertEqual(self.env['hcm.reminder'].search_count([('key', '=like', f'document:{document.id}:%')]), 2)

    def _only_managers(self, users):
        """Database yang sudah dipakai punya Manajer SDM lain."""
        (self.policy._hr_managers() - users - self.env.user).active = False

    def _contract_task(self):
        self.env['hcm.reminder']._cron_radar()
        return self.staff.activity_ids.filtered(lambda a: a.technical_usage == 'hr_expiring_contract')

    def test_without_a_receiver_the_hr_manager_is_told(self):
        """Data hasil impor tertulis atas nama akun sistem, yang tidak dibaca siapa pun. Pengingatnya tidak boleh hilang diam-diam."""
        self._only_managers(self.hr_manager)
        self.staff.write({'contract_date_end': self.today() + timedelta(days=20), 'hr_responsible_id': self.env.ref('base.user_root').id})
        self.assertEqual(self._contract_task().user_id, self.hr_manager)
        self.assertIn(self.hr_manager.name, self.policy.reminder_now)

    def test_a_reminder_left_with_the_system_account_moves(self):
        """Pengingat bawaan bisa lebih dulu terbit atas nama akun sistem; pemiliknya harus ikut dibetulkan."""
        self._only_managers(self.hr_manager)
        root = self.env.ref('base.user_root')
        self.staff.write({'contract_date_end': self.today() + timedelta(days=20), 'hr_responsible_id': root.id})
        self.staff.activity_schedule('mail.mail_activity_data_todo', user_id=root.id, summary='Bawaan', technical_usage='hr_expiring_contract')
        task = self._contract_task()
        self.assertEqual((len(task), task.user_id), (1, self.hr_manager))

    def test_a_closed_account_is_skipped(self):
        """Penerimanya sudah keluar: lanjut ke penanggung jawab, lalu ke Manajer SDM."""
        self._only_managers(self.hr_manager)
        self.staff.write({'contract_date_end': self.today() + timedelta(days=20), 'hr_responsible_id': self.hr_user.id})
        self.policy.reminder_user_id = self.other_user
        self.other_user.active = False
        self.assertEqual(self._contract_task().user_id, self.hr_user)
        self.assertNotIn(self.other_user.name, self.policy.reminder_now)

    def test_the_hr_manager_comes_before_the_administrator(self):
        admin = new_test_user(self.env, 'hcm_admin', groups='base.group_user,base.group_system,hr.group_hr_manager')
        self._only_managers(admin | self.hr_manager)
        self.assertEqual(self.policy._hr_managers()[:1], self.hr_manager)
        self.policy.reminder_user_id = self.hr_user
        self.assertIn(self.hr_user.name, self.policy.reminder_now)

    def test_own_threshold_per_type(self):
        self.env.ref('clickerp_hcm.doctype_certificate').reminder_days = '10'
        self.assertEqual(self.document(45).state, 'valid')

    def test_probation_review_goes_to_manager(self):
        self.staff.write({'contract_date_start': self.today() - timedelta(days=31), 'trial_date_end': self.today() + timedelta(days=60)})
        self.env['hcm.reminder']._cron_radar()
        self.env['hcm.reminder']._cron_radar()
        activity = self.staff.activity_ids.filtered(lambda a: a.technical_usage == 'hcm_probation')
        self.assertEqual((len(activity), activity.user_id), (1, self.boss_user))
        self.assertEqual(self.staff.hcm_state, 'probation')

    def test_contract_reminder_does_not_double_the_core_one(self):
        self.staff.write({'contract_date_end': self.today() + timedelta(days=20), 'hr_responsible_id': self.hr_user.id})
        self.env['hcm.reminder']._cron_radar()
        self.env['hr.employee'].notify_expiring_contract_work_permit()
        self.env['hcm.reminder']._cron_radar()
        self.assertEqual(len(self.staff.activity_ids.filtered(lambda a: a.technical_usage == 'hr_expiring_contract')), 1)

    def test_medical_is_stricter(self):
        medical, plain = self.document(kind='medical', file=BinaryBytes(b'isi'), file_name='surat.pdf'), self.document(30)
        Document = self.env['hcm.document']
        mine = [('employee_id', '=', self.staff.id)]
        self.assertEqual(Document.with_user(self.hr_user).search(mine), plain)
        with self.assertRaises(AccessError):
            medical.with_user(self.hr_user).read(['file'])
        with self.assertRaises(AccessError):
            medical.with_user(self.hr_user).action_open_medical()
        medical.with_user(self.hr_manager).action_open_medical()
        self.assertEqual(self.env['hcm.audit.log'].search([], limit=1).action, 'view_medical')
        self.policy.medical_user_ids = self.hr_user
        self.assertIn(medical, Document.with_user(self.hr_user).search(mine))

    def test_employee_reads_only_own_visible_documents(self):
        mine = self.document(30)
        Document = self.env['hcm.document']
        self.assertEqual(Document.with_user(self.staff_user).search([]), mine)
        self.assertFalse(Document.with_user(self.other_user).search([]))
        with self.assertRaises(AccessError):
            mine.with_user(self.other_user).read(['number'])
        with self.assertRaises(AccessError):
            mine.with_user(self.staff_user).number = 'x'
        mine.type_id.employee_visible = False
        self.assertFalse(Document.with_user(self.staff_user).search([]))

    def test_dates(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.document(1, date_issue=self.today() + timedelta(days=5)).flush_recordset()


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestAsset(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.laptop = cls.env['maintenance.equipment'].create({'name': 'Laptop Uji', 'equipment_assign_to': 'other'})

    def test_handover_and_return(self):
        handover = self.env['hcm.asset.handover'].with_user(self.hr_user).create({'equipment_id': self.laptop.id, 'employee_id': self.staff.id})
        self.assertEqual(self.laptop.employee_id, self.staff)
        self.assertEqual(len(self.laptop.hcm_handover_ids), 1)
        handover.condition_in = 'worn'
        handover.action_return()
        self.assertEqual((handover.state, handover.officer_in_id, self.laptop.employee_id.id), ('returned', self.hr_user, False))
        with self.assertRaises(UserError):
            handover.action_return()

    def test_change_in_equipment_leaves_history(self):
        self.laptop.write({'equipment_assign_to': 'employee', 'employee_id': self.staff.id})
        self.laptop.write({'employee_id': self.other.id})
        self.assertEqual(sorted(self.laptop.hcm_handover_ids.mapped('state')), ['held', 'returned'])
        self.assertEqual(self.laptop.hcm_handover_id.employee_id, self.other)

    def test_one_holder_and_no_shortcuts(self):
        handover = self.env['hcm.asset.handover'].create({'equipment_id': self.laptop.id, 'employee_id': self.staff.id})
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env['hcm.asset.handover'].create({'equipment_id': self.laptop.id, 'employee_id': self.other.id}).flush_recordset()
        for vals in ({'state': 'returned'}, {'employee_id': self.other.id}):
            with self.assertRaises(UserError):
                handover.with_user(self.hr_manager).write(vals)
        with self.assertRaises(UserError):
            handover.unlink()
        self.assertFalse(self.env['hcm.asset.handover'].with_user(self.other_user).search([]))

    def test_waive(self):
        handover = self.env['hcm.asset.handover'].create({'equipment_id': self.laptop.id, 'employee_id': self.staff.id})
        with self.assertRaises(UserError):
            handover.with_user(self.hr_user).action_waive()
        with self.assertRaises(UserError):
            handover.with_user(self.hr_manager).action_waive()
        handover.with_user(self.hr_manager).waive_reason = 'Dibeli karyawan'
        handover.with_user(self.hr_manager).action_waive()
        self.assertEqual(handover.state, 'waived')
        self.assertEqual(self.env['hcm.audit.log'].search([], limit=1).action, 'waive_asset')

    def test_adopt_existing_is_repeatable(self):
        self.laptop.with_context(hcm_handover=True).write({'equipment_assign_to': 'employee', 'employee_id': self.staff.id})
        self.assertFalse(self.laptop.hcm_handover_ids)
        self.env['hcm.asset.handover']._adopt_existing()
        self.env['hcm.asset.handover']._adopt_existing()
        self.assertEqual(self.laptop.hcm_handover_ids.mapped('condition_out'), ['unknown'])
