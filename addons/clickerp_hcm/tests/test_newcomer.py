"""Karyawan baru siap digaji sebelum hari gajian: yang kosong disebut, diisi dari satu jendela, dan tidak hilang diam-diam dari pay run."""
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger
from odoo.tools.mail import email_normalize

from odoo.addons.mail.models.mail_mail import MailDeliveryException
from odoo.addons.mail.tests.common import MailCase

from .common import NIK, HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestNewcomer(HcmCase, MailCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dept = cls.env['hr.department'].create({'name': 'Teknik Baru', 'company_id': cls.company.id, 'manager_id': cls.boss.id})
        cls.kind = cls.env['hr.payroll.structure.type'].create({'name': 'Bulanan Baru'})
        cls.struct = cls.env['hr.payroll.structure'].create({'name': 'Gaji Baru', 'type_id': cls.kind.id})
        cls.kind.default_struct_id = cls.struct

    def newcomer(self, **vals):
        person = self.env['hr.employee'].with_user(self.hr_user).create({'name': 'Pendatang Uji', **vals})
        person.sudo().structure_type_id = self.kind
        return person

    def account(self, person):
        if not person.sudo().work_contact_id:
            person.sudo()._create_work_contacts()
        bank = self.env['res.partner.bank'].create({'account_number': '1234567890', 'partner_id': person.sudo().work_contact_id.id, 'allow_out_payment': True})
        person.sudo().with_context(hcm_bank_approved=True).bank_account_ids = [(6, 0, bank.ids)]

    def setup_form(self, person, user):
        action = person.with_user(user).action_hcm_pay_setup()
        return Form(self.env[action['res_model']].with_user(user).with_context(**action['context']))

    # ------------------------------------------------------------------ yang masih kosong
    def test_the_gaps_are_named_then_disappear(self):
        person = self.newcomer()
        for word in ('atasan', 'tanggal mulai kontrak', 'gaji', 'NPWP / NIK', 'rekening'):
            self.assertIn(word, person.hcm_pay_missing)
        self.assertFalse(person.hcm_pay_ready)
        self.assertIn(person, self.env['hr.employee'].with_user(self.hr_user).search([('hcm_pay_ready', '=', False)]))
        person.write({'parent_id': self.boss.id, 'contract_date_start': self.today(), 'identification_id': '3170000101950005'})
        person.sudo().wage = 5000000
        self.assertEqual(person.hcm_pay_missing, 'rekening')
        self.account(person)
        self.assertFalse(person.hcm_pay_missing)
        self.assertTrue(person.hcm_pay_ready)
        self.assertIn(person, self.env['hr.employee'].with_user(self.hr_user).search([('hcm_pay_ready', '=', True)]))

    def test_the_top_person_needs_no_superior_and_a_freelancer_no_contract(self):
        self.assertNotIn('atasan', self.boss.hcm_pay_missing or '')
        person = self.newcomer()
        person.sudo().employee_type_id = self.env.ref('clickerp_hcm.employee_type_freelance')
        self.assertFalse(person.hcm_pay_missing)

    def test_the_onboarding_has_a_payroll_step(self):
        person = self.newcomer(contract_date_start=self.today(), identification_id='3170000101950005')
        line = person.sudo().hcm_onboarding_ids.line_ids.filtered(lambda l: l.code == 'payroll')
        self.assertEqual((line.state, line.missing), ('pending', 'gaji, rekening'))
        self.assertEqual(line.with_user(self.hr_user).action_open()['res_model'], 'hcm.pay.setup')
        person.sudo().wage = 5000000
        self.account(person)
        self.assertEqual(line.state, 'done')

    # ------------------------------------------------------------------ satu jendela
    def test_one_window_fills_everything(self):
        person = self.newcomer(department_id=self.dept.id, identification_id='3170000101950005')
        with self.setup_form(person, self.hr_manager) as form:
            self.assertEqual(form.parent_id, self.boss, 'atasannya diusulkan dari kepala departemen')
            form.contract_date_start = self.today()
            form.wage = 5500000
            form.l10n_id_ptkp = 'K/1'
            form.bank_name = 'Bank Uji'
            form.account_number = '1234567890'
        form.record.action_save()
        self.assertEqual((person.parent_id, person.contract_date_start), (self.boss, self.today()))
        self.assertEqual((person.sudo().wage, person.sudo().l10n_id_ptkp), (5500000, 'K/1'))
        change = self.env['hcm.bank.change'].search([('employee_id', '=', person.id)])
        self.assertEqual((change.state, change.holder_name, change.sudo().account_number), ('pending_verification', 'Pendatang Uji', '1234567890'))
        self.assertEqual(person.hcm_pay_missing, 'rekening (menunggu diperiksa)')
        change.with_user(self.finance).action_approve()
        self.assertFalse(person.hcm_pay_missing)

    def test_hr_staff_cannot_see_the_wage_and_passes_it_on(self):
        self.policy.reminder_user_id = self.hr_manager
        person = self.newcomer(identification_id='3170000101950005')
        form = self.setup_form(person, self.hr_user)
        self.assertNotIn('wage', form._view['fields'])
        form.contract_date_start = self.today()
        form.save().action_save()
        task = person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay')
        self.assertEqual(task.user_id, self.hr_manager)
        self.assertIn('gaji', task.summary)
        self.setup_form(person, self.hr_user).save().action_save()
        self.assertEqual(len(person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay')), 1, 'tidak menumpuk')
        person.with_user(self.hr_manager).wage = 5000000
        self.env['hcm.reminder']._cron_radar()
        self.assertFalse(person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay' and 'gaji,' in (a.summary or '')))

    def test_a_half_filled_account_is_refused(self):
        person = self.newcomer()
        form = self.setup_form(person, self.hr_user)
        form.account_number = '1234567890'
        with self.assertRaises(UserError):
            form.save().action_save()

    # ------------------------------------------------------------------ diingatkan sebelum gajian
    def test_reminded_once_before_payday(self):
        self.policy.reminder_user_id = self.hr_user
        soon = self.newcomer(contract_date_start=self.today() + timedelta(days=3))
        later = self.newcomer(name='Masih Lama', contract_date_start=self.today() + timedelta(days=60))
        tasks = lambda who: who.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay')
        self.env['hcm.reminder']._cron_radar()
        self.env['hcm.reminder']._cron_radar()
        self.assertEqual((len(tasks(soon)), len(tasks(later))), (1, 0))
        self.assertEqual(tasks(soon).user_id, self.hr_user)
        self.assertIn('rekening', tasks(soon).summary)
        soon.write({'parent_id': self.boss.id, 'identification_id': '3170000101950005'})
        soon.sudo().wage = 5000000
        self.account(soon)
        self.env['hcm.reminder']._cron_radar()
        self.assertFalse(tasks(soon), 'tugasnya selesai sendiri')

    def test_the_reminder_follows_the_policy(self):
        self.policy.reminder_user_id = self.hr_user
        person = self.newcomer(contract_date_start=self.today() + timedelta(days=10))
        tasks = lambda: person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay')
        self.env['hcm.reminder']._cron_radar()
        self.assertFalse(tasks(), 'bawaannya tujuh hari sebelumnya')
        self.policy.pay_remind_days = 14
        self.env['hcm.reminder']._cron_radar()
        self.assertEqual(len(tasks()), 1)

    def test_the_reminder_can_be_switched_off(self):
        self.policy.write({'reminder_user_id': self.hr_user.id, 'pay_remind': False})
        person = self.newcomer(contract_date_start=self.today() + timedelta(days=1))
        self.env['hcm.reminder']._cron_radar()
        self.assertFalse(person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay'))

    def test_the_window_asks_for_the_missing_identity_number(self):
        person = self.newcomer()
        with Form(self.env['hcm.pay.setup'].with_user(self.hr_user).with_context(person.action_hcm_pay_setup()['context'])) as form:
            self.assertTrue(form.need_tax)
            form.nik = '3170000101950007'
        form.record.action_save()
        self.assertNotIn('NIK', person.sudo().hcm_pay_missing or '')
        again = self.env['hcm.pay.setup'].with_user(self.hr_user).with_context(person.action_hcm_pay_setup()['context']).new({'employee_id': person.id})
        self.assertFalse(again.need_tax, 'yang sudah terisi tidak ditanyakan lagi')

    # ------------------------------------------------------------------ pay run
    def wizard(self):
        start = self.today().replace(day=1)
        return self.env['hr.payslip.run.wizard'].with_context(allowed_company_ids=self.company.ids).new(
            {'date_start': start, 'date_end': (start + timedelta(days=32)).replace(day=1) - timedelta(days=1), 'struct_id': self.struct.id})

    def test_the_pay_run_says_who_is_left_out(self):
        absent = self.newcomer(name='Tanpa Kontrak Uji')
        zero = self.newcomer(name='Gaji Nol Uji', contract_date_start=self.today().replace(day=1))
        later = self.newcomer(name='Masuk Nanti Uji', contract_date_start=self.today() + timedelta(days=90))
        gone = self.newcomer(name='Kontrak Lama Uji', contract_date_start='2020-01-01', contract_date_end='2020-12-31')
        wizard = self.wizard()
        self.assertIn('Tanpa Kontrak Uji', wizard.unready_note)
        self.assertIn('Gaji Nol Uji', wizard.unready_note)
        self.assertNotIn('Masuk Nanti Uji', wizard.unready_note)
        self.assertNotIn('Kontrak Lama Uji', wizard.unready_note)
        found = self.env['hr.employee'].browse(wizard.action_open_unready()['domain'][0][2])
        self.assertTrue(absent <= found and zero <= found)
        self.assertFalse((later | gone) & found)

    # ------------------------------------------------------------------ akun
    def test_hr_asks_the_administrator_for_an_account(self):
        admin = new_test_user(self.env, 'pembuat_akun', groups='base.group_user,base.group_erp_manager,hr.group_hr_user')
        self.policy.account_user_id = admin
        person = self.newcomer()
        line = person.sudo().hcm_onboarding_ids.line_ids.filtered(lambda l: l.code == 'account').with_user(self.hr_user)
        with self.assertRaisesRegex(UserError, 'email kerja'):        # email kerjanya menjadi nama masuk
            line.action_open()
        person.work_email = 'pendatang@contoh.test'
        line.action_open()
        line.action_open()
        task = person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_account')
        self.assertEqual((len(task), task.user_id), (1, admin))
        self.assertIn('pendatang@contoh.test', task.summary)
        self.assertIn('sudah diminta', line.missing)
        person.sudo().user_id = self.env['res.users'].create({'name': 'P', 'login': 'pendatang_uji_2'})
        self.assertFalse(person.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_account'))
        self.assertEqual(line.state, 'done')

    def assertInvitationFailed(self, person):
        with mute_logger('odoo.addons.mail.models.mail_mail'):
            result = person.sudo().action_send_invitation()
        self.assertTrue(person.sudo().user_id, 'akunnya tetap jadi')
        self.assertEqual((result['tag'], result['params'].get('type'), result['params']['sticky']), ('display_notification', 'danger', True))
        self.assertIn('belum terkirim', result['params']['message'])
        self.assertIn('Salin Link Undangan', result['params']['message'])
        self.assertTrue(person.sudo().action_copy_invitation_link())

    def test_an_invitation_refused_by_the_server_is_told(self):
        person = self.newcomer(work_email='gagal@contoh.test')
        with self.mock_mail_gateway():
            self.send_email_mocked.side_effect = MailDeliveryException('ditolak')
            self.assertInvitationFailed(person)

    def test_an_invitation_without_a_mail_server_is_told(self):
        person = self.newcomer(work_email='mati@contoh.test')
        failure = MailDeliveryException('Unable to connect to SMTP Server', ConnectionRefusedError('mati'))
        with patch.object(type(self.env['mail.mail']), 'send', side_effect=failure):
            self.assertInvitationFailed(person)

    def test_a_sent_invitation_is_told_as_sent(self):
        person = self.newcomer(work_email='berhasil@contoh.test')
        with self.mock_mail_gateway():
            result = person.sudo().action_send_invitation()
        self.assertEqual(email_normalize(person.sudo().user_id.login), 'berhasil@contoh.test')
        self.assertNotEqual(result['params'].get('type'), 'danger')

    # ------------------------------------------------------------------ batal bergabung
    def test_cancelling_before_the_first_day_stops_the_pay(self):
        person = self.newcomer(contract_date_start=self.today() + timedelta(days=5))
        person.sudo().hcm_onboarding_ids.with_user(self.hr_user).action_cancel()
        self.assertFalse(person.contract_date_start)
        working = self.newcomer(name='Sudah Bekerja', contract_date_start=self.today() - timedelta(days=2))
        working.sudo().hcm_onboarding_ids.with_user(self.hr_user).action_cancel()
        self.assertTrue(working.contract_date_start)

    def test_the_owner_is_asked_for_the_account_number(self):
        person = self.newcomer(user_id=self.env['res.users'].create({'name': 'Baru', 'login': 'baru_masuk_uji', 'group_ids': [(6, 0, self.env.ref('base.group_user').ids)]}).id)
        profile = lambda: {s['key']: s for s in self.env['hcm.my.space'].with_user(person.user_id).get_data()['sections']}['profile']
        self.assertIn('rekening gaji', profile()['note'])
        self.account(person)
        self.assertNotIn('rekening gaji', profile()['note'] or '')

    def test_nik_is_enough_for_tax(self):
        self.assertNotIn('NPWP', self.newcomer(identification_id=NIK[:-1] + '9').hcm_pay_missing)
