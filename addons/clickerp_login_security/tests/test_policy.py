from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import SANDI, LoginCommon


@tagged('post_install', '-at_install', 'clickerp_login_security')
class TestPolicy(LoginCommon):

    def test_nothing_changes_until_chosen(self):
        self.assertEqual(self.policy.password_length, 0)
        self.assertEqual(set(self.policy.rule_ids.mapped('second_step')), {'off'})
        self.assertFalse(any(self.policy.rule_ids.mapped('lock_minutes')))
        self.assertFalse(self.clerk._login_setup())
        self.assertIsNone(self.clerk._mfa_type())

    def test_values_live_where_the_engine_reads_them(self):
        with Form(self.policy) as form:
            form.password_length = 12
            form.attempts = 4
            form.attempts_wait = 15
            form.session_days = 2
        get = self.Param.get_int
        self.assertEqual((get('auth_password_policy.minlength'), get('base.login_cooldown_after'), get('base.login_cooldown_duration'), get('sessions.max_inactivity_seconds')),
                         (12, 4, 900, 172800))
        self.assertEqual(self.env['res.users'].get_password_policy()['minlength'], 12)
        self.Param.set_int('auth_password_policy.minlength', 9)
        self.policy.invalidate_recordset()
        self.assertEqual(self.policy.password_length, 9, 'yang diubah di Pengaturan umum ikut terbaca')

    def test_only_the_changed_value_is_written(self):
        self.Param.set_int('sessions.max_inactivity_seconds', 3600)
        self.policy.invalidate_recordset()
        with Form(self.policy) as form:
            form.password_length = 12
        self.assertEqual(self.Param.get_int('sessions.max_inactivity_seconds'), 3600)

    def test_changes_are_kept_in_the_history(self):
        self.policy.password_length = 12
        self.rule().second_step = 'required'
        text = ' '.join(self.policy.message_ids.mapped('body'))
        self.assertIn('Panjang Minimum: 0 → 12', text)
        self.assertIn('Peran Uang Uji, Kode Masuk: Tidak diminta → Wajib', text)

    def test_unusable_numbers_are_refused(self):
        for values in ({'password_length': 65}, {'attempts_wait': 0}, {'session_days': 0}, {'device_days': 0}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.policy.write(values)
        for values in ({'lock_minutes': 1}, {'lock_minutes': -5}, {'logout_hours': -1}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.rule().write(values)

    def test_times_reach_the_engine(self):
        self.rule().write({'lock_minutes': 30, 'lock_code': True, 'logout_hours': 12})
        self.assertEqual(self.clerk._get_lock_timeouts(), {'lock_timeout': [(43200, False)], 'lock_timeout_inactivity': [(1800, True)]})
        self.assertFalse(any(self.other._get_lock_timeouts().values()))

    def test_removed_row_leaves_no_hidden_rule(self):
        rule = self.rule()
        rule.write({'second_step': 'required', 'lock_minutes': 30, 'logout_hours': 12})
        rule.unlink()
        self.assertEqual((self.role.login_second_step, self.role.lock_timeout_inactivity, self.role.lock_timeout), ('off', 0, 0))

    def test_preset_only_touches_sensitive_roles(self):
        self.policy.action_preset_remind()
        system, everyone = self.rule(self.env.ref('base.group_system')), self.rule(self.env.ref('base.group_user'))
        self.assertEqual((system.second_step, system.lock_minutes, everyone.second_step, everyone.lock_minutes), ('remind', 30, 'off', 0))
        self.assertEqual((self.policy.password_length, self.policy.password_personal, self.policy.password_old), (10, True, 'remind'))
        system.lock_minutes = 15
        self.policy.password_length = 14
        self.policy.action_preset_required()
        self.assertEqual((system.second_step, system.lock_minutes, self.policy.password_length), ('required', 15, 14), 'pilihan yang lebih ketat tidak dilonggarkan')

    def test_stage_and_people_behind_the_numbers(self):
        self.assertEqual(self.policy.stage, 'off')
        self.policy.action_preset_remind()
        self.policy.invalidate_recordset()
        self.assertEqual(self.policy.stage, 'remind')
        people = self.env['res.users'].search(self.policy.action_open_unprotected()['domain'])
        self.assertIn(self.admin, people)
        self.assertNotIn(self.clerk, people)
        self.assertEqual(len(people), self.policy.unprotected_count)
        self.policy.action_preset_required()
        self.assertEqual(self.policy.stage, 'required')

    def test_plain_names_on_the_page(self):
        name = lambda xmlid: self.env.ref(xmlid).with_context(login_rule=1).display_name
        self.assertEqual((name('base.group_user'), name('base.group_system')), ('Semua karyawan', 'Semua yang bisa membuka Pengaturan'))
        self.assertNotEqual(self.env.ref('base.group_user').display_name, 'Semua karyawan', 'di layar lain namanya tetap')

    def test_default_admin_password_is_noticed(self):
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', 'admin')], limit=1)
        user.password = 'admin'
        self.policy.invalidate_recordset()
        self.assertTrue(self.policy.default_admin)
        user.password = SANDI
        self.policy.invalidate_recordset()
        self.assertFalse(self.policy.default_admin)

    def test_only_administrators(self):
        with self.assertRaises(AccessError):
            self.policy.with_user(self.clerk).read(['password_length'])
        self.policy.with_user(self.admin).password_length = 11
        self.assertEqual(self.policy.password_length, 11)

    def test_new_row_keeps_what_was_set_elsewhere(self):
        self.role.lock_timeout_inactivity = 20
        self.assertEqual(self.rule().lock_minutes, 20)
        rule = self.env['clickerp.login.rule'].create({'policy_id': self.policy.id, 'group_id': self.boss_role.id, 'second_step': 'required'})
        self.assertEqual((rule.second_step, self.boss_role.login_second_step), ('required', 'required'))
        self.assertIn('Kepala Uang Uji, Kode Masuk: Tidak diminta → Wajib', ' '.join(self.policy.message_ids.mapped('body')))

    def test_page_opens_whatever_was_set_elsewhere(self):
        everyone = self.env.ref('base.group_user')
        self.rule(everyone).unlink()
        everyone.write({'lock_timeout_inactivity': 1, 'lock_timeout': 90})
        self.env['clickerp.login.policy']._open()
        rule = self.rule(everyone)
        self.assertEqual((rule.lock_minutes, rule.logout_hours), (1, 2))
        rule.second_step = 'remind'   # yang tidak disentuh tidak menahan penyimpanan
        self.assertEqual((everyone.lock_timeout_inactivity, everyone.lock_timeout), (1, 90))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            rule.lock_minutes = 2

    def test_weak_accounts_are_not_listed_for_others(self):
        self.clerk.sudo().password_weak = True
        portal = new_test_user(self.env, 'portal.uji', groups='base.group_portal', password=SANDI)
        for user in (self.clerk, portal):
            for method in ('action_open_weak', 'action_open_unprotected', 'action_preset_remind', 'action_preset_required'):
                with self.assertRaises(AccessError, msg=method):
                    getattr(self.env['clickerp.login.policy'].with_user(user), method)()
                with self.assertRaises(AccessError, msg=method):
                    getattr(self.policy.with_user(user), method)()
            for field in ('login_need', 'login_protection', 'password_weak'):
                with self.assertRaises(AccessError, msg=field):
                    self.other.with_user(user).read([field])
        self.assertTrue(self.other.with_user(self.admin).read(['login_need', 'login_protection']))

    def test_reminder_never_loosens_a_requirement(self):
        system = self.rule(self.env.ref('base.group_system'))
        system.second_step = 'required'
        self.policy.action_preset_remind()
        self.assertEqual(system.second_step, 'required')

    def test_email_codes_need_a_shared_mail_server(self):
        self.assertFalse(self.policy.email_code)
        with self.assertRaises(UserError):
            self.policy.email_code = True
        personal = self.env['ir.mail_server'].create({'name': 'Pribadi', 'smtp_host': 'smtp.contoh.test', 'smtp_user': 'kasir@contoh.test', 'from_filter': 'kasir@contoh.test', 'owner_user_id': self.clerk.id})
        with self.assertRaises(UserError, msg='server email milik satu karyawan tidak dipakai untuk mengirim kode'):
            self.policy.email_code = True
        personal.active = False
        self.mail_server()
        self.assertTrue(self.policy.email_code)

    def test_untouched_values_do_not_block_saving(self):
        self.Param.set_int('base.login_cooldown_duration', 0)
        self.Param.set_int('auth_password_policy.minlength', 80)
        self.policy.invalidate_recordset()
        self.policy.session_days = 3
        self.policy.action_preset_remind()
        self.assertEqual(self.Param.get_int('auth_password_policy.minlength'), 80)

    def test_installing_keeps_rules_already_in_use(self):
        from odoo.addons.clickerp_login_security import _keep_current_rules, _remove_choices
        param = self.Param.search([('key', '=', 'auth_password_policy.minlength')])
        for value, age, left in ((12, 0, 12), (8, 400, 8), (8, 0, 0)):
            param.value = str(value)
            self.env.flush_all()
            self.env.cr.execute("UPDATE ir_config_parameter SET create_date = now() at time zone 'utc' - %s * interval '1 day' WHERE id = %s", (age, param.id))
            self.env.invalidate_all()
            _keep_current_rules(self.env)
            self.assertEqual(self.Param.get_int('auth_password_policy.minlength'), left)
        self.policy.password_mixed = True
        _remove_choices(self.env)
        self.assertFalse(self.Param.get_bool('clickerp_login.password_mixed'))

    def test_group_of_a_row_is_fixed(self):
        with self.assertRaises(UserError):
            self.rule().group_id = self.boss_role
