from datetime import timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import NIK, HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestLifecycle(HcmCase):

    def test_state_follows_the_data(self):
        today = self.today()
        self.assertEqual(self.staff.hcm_state, 'active')
        self.staff.contract_date_start = today + timedelta(days=3)
        self.assertEqual(self.staff.hcm_state, 'candidate')
        self.staff.write({'contract_date_start': today - timedelta(days=3), 'trial_date_end': today + timedelta(days=3)})
        self.assertEqual(self.staff.hcm_state, 'probation')
        with freeze_time(today + timedelta(days=5)):
            self.env['hr.employee']._cron_hcm_state()
            self.assertEqual(self.staff.hcm_state, 'active')

    def test_codes(self):
        self.assertTrue(self.staff.hcm_code.startswith('K'))
        self.assertNotEqual(self.staff.hcm_code, self.boss.hcm_code)
        code = self.staff.hcm_code
        self.staff._hcm_assign_code()
        self.assertEqual(self.staff.hcm_code, code)

    def test_manager_loop_and_company(self):
        with self.assertRaises(ValidationError):
            self.boss.parent_id = self.staff
        elsewhere = self.env['hr.employee'].create({'name': 'Dari Perusahaan Lain', 'company_id': self.env['res.company'].create({'name': 'Perusahaan Uji Empat'}).id})
        with self.assertRaises(ValidationError):
            self.staff.parent_id = elsewhere
        self.policy.manager_other_company = True
        self.staff.parent_id = elsewhere

    def test_contract_notes(self):
        self.staff.employee_type_id = self.env.ref('clickerp_hcm.employee_type_pkwt')
        self.assertIn('PKWT belum punya tanggal akhir', self.staff.hcm_contract_note)
        self.staff.contract_date_end = self.staff.contract_date_start + timedelta(days=365 * 6)
        self.assertIn('melewati batas', self.staff.hcm_contract_note)
        with self.assertRaises(ValidationError):
            self.staff.trial_date_end = self.staff.contract_date_start - timedelta(days=1)

    def test_history_survives_a_move(self):
        department = self.env['hr.department'].create({'name': 'Departemen Baru'})
        old = self.staff.version_id
        self.staff.create_version({'date_version': fields.Date.today(),       # versi inti dibaca menurut hari UTC
                                    'department_id': department.id})
        self.assertEqual(self.staff.department_id, department)
        self.assertFalse(old.department_id)

    # ------------------------------------------------------------------ masuk kerja
    def newcomer(self, **vals):
        return self.env['hr.employee'].with_user(self.hr_user).create({'name': 'Pendatang Uji', **vals})

    def test_onboarding_is_created_once(self):
        person = self.newcomer()
        onboarding = person.sudo().hcm_onboarding_ids
        self.assertEqual((len(onboarding), person.hcm_state), (1, 'onboarding'))
        self.assertEqual(self.env['hcm.onboarding']._ensure(person), onboarding)
        self.assertEqual(onboarding.line_ids.mapped('code'), ['identity', 'position', 'contract', 'payroll', 'account', 'schedule', 'asset', 'activities', 'tutorial', 'intro'])
        self.assertIn('Pendatang Uji', onboarding.intro_text)
        self.policy.onboarding_auto = False
        self.assertFalse(self.newcomer(name='Tanpa Daftar').sudo().hcm_onboarding_ids)
        self.policy.onboarding_auto = True
        self.assertFalse(self.newcomer(name='Karyawan Lama', contract_date_start='2020-01-01').sudo().hcm_onboarding_ids, 'data lama bukan karyawan baru')

    def test_steps_follow_facts(self):
        person = self.newcomer()
        onboarding = person.sudo().hcm_onboarding_ids.with_user(self.hr_user)
        line = {l.code: l for l in onboarding.line_ids}
        self.assertEqual(line['identity'].state, 'pending')
        self.assertIn('NIK', line['identity'].missing)
        with self.assertRaises(UserError):
            line['identity'].action_done()
        with self.assertRaises(UserError):
            onboarding.action_finish()
        with self.assertRaises(UserError):
            onboarding.state = 'done'
        person.write({'identification_id': '3170000101950005', 'birthday': '1995-01-01', 'private_phone': '081200009999', 'department_id': self.env['hr.department'].create({'name': 'D'}).id,
                      'job_id': self.env['hr.job'].create({'name': 'J'}).id, 'parent_id': self.boss.id, 'contract_date_start': self.today(), 'user_id': self.env['res.users'].create({'name': 'P', 'login': 'pendatang_uji'}).id})
        person.sudo().employee_type_id = self.env.ref('clickerp_hcm.employee_type_pkwtt')
        for code in ('identity', 'position', 'contract', 'account', 'schedule'):
            self.assertEqual(line[code].state, 'done', code)
        person.sudo().wage = 5000000
        if not person.sudo().work_contact_id:
            person.sudo()._create_work_contacts()
        bank = self.env['res.partner.bank'].create({'account_number': '1234567890', 'partner_id': person.sudo().work_contact_id.id, 'allow_out_payment': True})
        person.sudo().with_context(hcm_bank_approved=True).bank_account_ids = [(6, 0, bank.ids)]
        for code in ('asset', 'activities', 'tutorial'):
            line[code].action_done()
        line['intro'].skip_reason = 'Sudah dikenal tim'
        self.assertEqual((line['intro'].state, onboarding.progress), ('skipped', 100))
        onboarding.action_finish()
        self.assertEqual((onboarding.state, person.hcm_state), ('done', 'probation'))
        self.assertTrue(person.sudo().trial_date_end)

    def test_who_marks_a_step(self):
        person = self.newcomer(parent_id=self.boss.id)
        line = {l.code: l for l in person.sudo().hcm_onboarding_ids.line_ids}
        with self.assertRaises(UserError):
            line['tutorial'].with_user(self.boss_user).action_done()
        line['intro'].with_user(self.boss_user).action_done()
        self.assertEqual(line['intro'].done_by_id, self.boss_user)
        self.assertFalse(self.env['hcm.onboarding'].with_user(self.other_user).search([]))

    def test_steps_limited_to_a_department(self):
        department = self.env['hr.department'].create({'name': 'Gudang Uji'})
        self.policy.onboarding_step_ids = [(0, 0, {'name': 'Pengenalan gudang', 'department_ids': [(4, department.id)]})]
        names = lambda **v: self.newcomer(**v).sudo().hcm_onboarding_ids.line_ids.mapped('name')
        self.assertIn('Pengenalan gudang', names(department_id=department.id))
        self.assertNotIn('Pengenalan gudang', names())

    # ------------------------------------------------------------------ keluar kerja
    def leaving(self, **vals):
        return self.env['hcm.offboarding'].with_user(self.hr_user).create({'employee_id': self.boss.id, 'successor_id': self.other.id, **vals})

    def test_scan_transfer_and_schedule(self):
        activity = self.staff.activity_schedule('mail.mail_activity_data_todo', user_id=self.boss_user.id, summary='Tugas atasan')
        record = self.leaving()
        self.assertEqual(record.last_day, record.notice_date + timedelta(days=30))
        record.action_scan()
        impact = {i.key: i for i in record.impact_ids}
        self.assertEqual((impact['subordinate'].count, impact['activity'].count), (1, 1))
        ids = record.impact_ids.ids
        record.action_scan()
        self.assertEqual(record.impact_ids.ids, ids, 'pindai ulang tidak menggandakan')
        self.policy.impact_rule = 'block'
        with self.assertRaises(UserError):
            record.action_schedule()
        record.action_transfer_all()
        self.assertEqual((self.staff.parent_id, activity.user_id), (self.other, self.other_user))
        self.assertEqual((impact['subordinate'].decision, impact['subordinate'].moved), ('done', 1))
        record.action_schedule()
        self.assertEqual((record.state, self.boss.hcm_state), ('scheduled', 'notice'))
        self.assertTrue(self.boss_user.active)

    def test_access_ends_on_time_while_asset_holds_the_finish(self):
        laptop = self.env['maintenance.equipment'].create({'name': 'Laptop Atasan', 'equipment_assign_to': 'employee', 'employee_id': self.boss.id})
        record = self.leaving(reason_id=self.env.ref('hr.departure_resigned').id)
        record.action_schedule()
        self.assertEqual(laptop.hcm_handover_id.date_due, record.last_day)
        with freeze_time(record.last_day + timedelta(days=2)):
            self.env['hr.employee.departure']._cron_apply_departure()
            self.env['hr.employee.departure']._cron_apply_departure()
            self.assertEqual((self.boss.active, self.boss_user.active), (False, False))
            self.assertEqual((record.state, laptop.employee_id), ('scheduled', self.boss))
            self.assertIn('aset belum dikembalikan', record.blocker)
            self.env['hcm.offboarding']._cron_finish()
            self.assertEqual(record.state, 'scheduled')
            laptop.hcm_handover_id.with_user(self.hr_user).action_return()
            self.assertEqual((record.state, self.boss.hcm_state), ('done', 'resigned'))
        self.assertTrue(self.boss.exists(), 'data karyawan tidak dihapus')

    def test_warn_rule_does_not_hold(self):
        self.policy.asset_rule = 'warn'
        self.env['maintenance.equipment'].create({'name': 'Kunci Gudang', 'equipment_assign_to': 'employee', 'employee_id': self.boss.id})
        record = self.leaving()
        record.action_schedule()
        with freeze_time(record.last_day + timedelta(days=2)):
            self.env['hr.employee.departure']._cron_apply_departure()
            self.assertEqual(record.state, 'done')

    def test_cancel_restores(self):
        record = self.leaving()
        end = self.boss.contract_date_end
        record.action_schedule()
        record.action_cancel()
        self.assertEqual((record.state, self.boss.hcm_state, self.boss.contract_date_end), ('cancelled', 'active', end))

    def test_guards(self):
        record = self.leaving()
        with self.assertRaises(AccessError):
            record.with_user(self.boss_user).read(['note'])
        with self.assertRaises(UserError):
            record.state = 'done'
        mine = self.env['hr.employee'].create({'name': 'Staf SDM Uji', 'user_id': self.hr_user.id})
        own = self.env['hcm.offboarding'].with_user(self.hr_user).create({'employee_id': mine.id})
        with self.assertRaises(UserError):
            own.action_schedule()
        record.impact_ids.unlink()
        record.action_scan()
        record.successor_id = False
        with self.assertRaises(UserError):
            record.action_transfer_all()

    def test_company_isolation(self):
        company = self.env['res.company'].create({'name': 'Perusahaan Uji Lima'})
        person = self.env['hr.employee'].create({'name': 'Milik Lima', 'company_id': company.id, 'identification_id': NIK})
        self.env['hcm.document'].create({'employee_id': person.id, 'type_id': self.env.ref('clickerp_hcm.doctype_training').id})
        self.env['hcm.offboarding'].create({'employee_id': person.id})
        for model in ('hcm.document', 'hcm.offboarding', 'hcm.onboarding', 'hcm.policy', 'hcm.audit.log'):
            found = self.env[model].with_user(self.hr_manager).search([])
            self.assertNotIn(company, found.sudo().company_id, model)
        with self.assertRaises(AccessError):
            person.with_user(self.hr_manager).hcm_reveal('identification_id')
