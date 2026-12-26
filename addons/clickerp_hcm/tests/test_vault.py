import base64

from markupsafe import Markup

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from ..lib import vault as V
from .common import KEY_1, KEY_2, NIK, HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestVault(HcmCase):

    def on(self, *keys):
        self.keys(*(keys or (KEY_1,)))
        self.env['hcm.vault']._activate()

    # ------------------------------------------------------------------ pustaka
    def test_library_roundtrip_and_tamper(self):
        keys = V.parse_keys(KEY_1)
        token = V.encrypt('rahasia', 'identification_id', keys)
        self.assertEqual(V.decrypt(token, 'identification_id', keys), 'rahasia')
        self.assertNotEqual(token, V.encrypt('rahasia', 'identification_id', keys), 'sandi yang sama tidak boleh berulang')
        for purpose, value in (('private_phone', token), ('identification_id', token[:-6] + 'AAAAA=')):
            with self.assertRaises(V.VaultError):
                V.decrypt(value, purpose, keys)

    def test_bad_keys_are_refused(self):
        for text, code in ((None, 'missing'), ('', 'missing'), ('v1:bukan base64', 'malformed'), ('v1:' + base64.b64encode(b'pendek').decode(), 'malformed'),
                           (f'{KEY_1},{KEY_1}', 'malformed')):
            with self.assertRaises(V.VaultError) as caught:
                V.parse_keys(text)
            self.assertEqual(caught.exception.code, code, text)

    # ------------------------------------------------------------------ samaran
    def test_masked_by_default_for_every_user(self):
        for user in (self.hr_user, self.hr_manager):
            staff = self.staff.with_user(user)
            self.assertEqual(staff.identification_id, '••••0001')
            self.assertEqual(staff.version_id.identification_id, '••••0001')
            self.assertEqual(staff.read(['identification_id', 'private_email'])[0]['private_email'], '••••@contoh.test')
            self.assertEqual(staff.private_phone_formatted, '••••1234')
            self.assertFalse(staff.private_phone_sanitized)
        self.assertEqual(self.staff.identification_id, NIK, 'kode server tetap mendapat isinya')

    def test_inherited_fields_keep_their_mask(self):
        for name in ('private_street', 'private_street2', 'identification_id', 'l10n_id_npwp', 'passport_id'):
            self.assertEqual(self.env['hr.employee']._fields[name].mask, self.env['hr.version']._fields[name].mask, name)
        self.staff.private_street = 'Jl. Contoh Panjang 12'
        self.assertEqual(self.staff.with_user(self.hr_user).private_street, '••••')

    def test_no_leak_through_shared_cache(self):
        """Membaca sebagai sudo lebih dulu tidak boleh membuat pengguna ikut melihat isinya."""
        staff = self.staff.with_user(self.hr_user)
        self.assertEqual(staff.sudo().identification_id, NIK)
        self.assertEqual(staff.identification_id, '••••0001')
        self.assertEqual(staff.sudo().private_phone, '081200001234')
        self.assertEqual(staff.private_phone, '••••1234')
        self.hr_user.group_ids += self.env.ref('base.group_allow_export')
        self.assertNotIn(NIK, str(staff.export_data(['identification_id'])))
        self.assertEqual(self.env['hcm.audit.log'].search([], limit=1).action, 'export_hr')

    def test_plain_user_cannot_read_at_all(self):
        with self.assertRaises(AccessError):
            self.staff.with_user(self.other_user).identification_id  # noqa: B018

    # ------------------------------------------------------------------ membuka
    def test_reveal_is_checked_and_logged(self):
        Log = self.env['hcm.audit.log']
        before = Log.search_count([])
        self.assertEqual(self.staff.with_user(self.hr_user).hcm_reveal('identification_id')['value'], NIK)
        log = Log.search([], limit=1)
        self.assertEqual((Log.search_count([]) - before, log.action, log.user_id, log.employee_id), (1, 'view_pii', self.hr_user, self.staff))
        self.assertNotIn(NIK, str(log.read()))
        self.policy.pii_group_ids = self.env.ref('hr.group_hr_manager')
        with self.assertRaises(AccessError):
            self.staff.with_user(self.hr_user).hcm_reveal('identification_id')
        self.policy.pii_user_ids = self.hr_user
        self.assertEqual(self.staff.with_user(self.hr_user).hcm_reveal('identification_id')['value'], NIK)
        with self.assertRaises(AccessError):
            self.staff.with_user(self.other_user).hcm_reveal('identification_id')
        with self.assertRaises(UserError):
            self.staff.with_user(self.hr_user).hcm_reveal('name')

    def test_reason_when_policy_asks(self):
        self.policy.reveal_reason = True
        staff = self.staff.with_user(self.hr_user)
        self.assertEqual(staff.hcm_reveal('identification_id'), {'need_reason': True})
        self.assertEqual(staff.hcm_reveal('identification_id', '   '), {'need_reason': True})
        self.assertEqual(staff.hcm_reveal('identification_id', 'Pendaftaran BPJS')['value'], NIK)
        self.assertEqual(self.env['hcm.audit.log'].search([], limit=1).note, 'Pendaftaran BPJS')

    def test_audit_log_is_append_only(self):
        self.staff.with_user(self.hr_user).hcm_reveal('identification_id')
        log = self.env['hcm.audit.log'].search([], limit=1)
        with self.assertRaises(UserError):
            log.write({'note': 'x'})
        with self.assertRaises(UserError):
            log.unlink()
        with self.assertRaises(AccessError):
            log.with_user(self.hr_manager).create({'action': 'view_pii', 'user_id': self.other_user.id, 'company_id': self.company.id})
        with self.assertRaises(AccessError):
            log.with_user(self.hr_user).read(['note'])

    # ------------------------------------------------------------------ mengubah
    def test_write_masked_value_is_ignored_and_partial_refused(self):
        staff = self.staff.with_user(self.hr_user)
        staff.write({'identification_id': '••••0001', 'name': 'Nama Baru'})
        self.assertEqual((self.staff.identification_id, self.staff.name), (NIK, 'Nama Baru'))
        with self.assertRaises(UserError):
            staff.write({'identification_id': '••••0002'})
        with self.assertRaises(UserError):
            self.env['hr.employee'].with_user(self.hr_user).create({'name': 'Salah Tempel', 'identification_id': '••••0002'}).flush_recordset()

    def test_change_is_logged_without_content(self):
        staff = self.staff.with_user(self.hr_user)
        count = self.env['hcm.audit.log'].search_count([('action', '=', 'update_pii')])
        staff.write({'identification_id': '3170000101900009', 'private_phone': '081200001234'})
        logs = self.env['hcm.audit.log'].search([('action', '=', 'update_pii')])
        self.assertEqual(len(logs) - count, 1, 'nilai yang sama bukan perubahan')
        self.assertNotIn('3170000101900009', str(logs[0].read()))
        self.assertEqual(staff.identification_id, '••••0009')
        staff.identification_id = False
        self.assertFalse(self.staff.identification_id)

    def test_form_edits_other_fields_without_touching_secrets(self):
        with Form(self.staff.with_user(self.hr_manager), 'hr.view_employee_form') as form:
            form.mobile_phone = '021500100'
        self.assertEqual(self.staff.identification_id, NIK)
        arch = self.env['hr.employee'].with_user(self.hr_manager).get_view(self.env.ref('hr.view_employee_form').id, 'form')['arch']
        self.assertIn('widget="hcm_secret"', arch)

    # ------------------------------------------------------------------ sandi
    def test_nothing_is_encrypted_before_activation(self):
        self.keys(KEY_1)
        self.assertEqual(self.env['hcm.vault']._state(), 'ready')
        self.assertEqual(self.column(self.staff.version_id, 'identification_id'), NIK)

    def test_activation_encrypts_existing_rows_and_new_writes(self):
        self.on()
        raw = self.column(self.staff.version_id, 'identification_id')
        self.assertTrue(V.is_token(raw))
        self.assertTrue(V.is_token(self.column(self.staff, 'private_phone')))
        self.env.invalidate_all()
        self.assertEqual(self.staff.identification_id, NIK)
        self.assertEqual(self.staff.with_user(self.hr_user).identification_id, '••••0001')
        self.staff.with_user(self.hr_user).identification_id = '3170000101900077'
        self.assertTrue(V.is_token(self.column(self.staff.version_id, 'identification_id')))
        self.env.invalidate_all()
        self.assertEqual(self.staff.identification_id, '3170000101900077')
        fresh = self.env['hr.employee'].create({'name': 'Karyawan Baru', 'identification_id': '3170000101900088', 'private_street': 'Jl. Contoh 1'})
        self.assertTrue(V.is_token(self.column(fresh.version_id, 'identification_id')))
        self.assertTrue(V.is_token(self.column(fresh.version_id, 'private_street')))
        self.assertEqual(fresh.with_user(self.hr_user).private_street, '••••')

    def test_new_version_keeps_the_secret(self):
        self.on()
        version = self.staff.with_user(self.hr_manager).create_version({'date_version': '2025-01-01', 'job_title': 'Teknisi Senior'})
        self.assertEqual(version.sudo().identification_id, NIK)
        self.assertTrue(V.is_token(self.column(version.sudo(), 'identification_id')))

    def test_same_value_does_not_make_a_new_token(self):
        self.on()
        before = self.column(self.staff.version_id, 'identification_id')
        self.staff.with_user(self.hr_user).write({'identification_id': NIK})
        self.assertEqual(self.column(self.staff.version_id, 'identification_id'), before)

    def test_rotation(self):
        self.on(KEY_1)
        self.keys(KEY_2, KEY_1)
        self.env.invalidate_all()
        self.assertEqual(self.staff.identification_id, NIK, 'kunci lama tetap membaca')
        self.assertGreater(self.env['hcm.vault']._count()['old'], 0)
        self.assertGreater(self.env['hcm.vault']._activate(), 0)
        self.assertEqual(self.env['hcm.vault']._count()['old'], 0)
        self.assertEqual(self.env['hcm.vault']._activate(), 0, 'pengulangan tidak mengubah apa pun')
        self.keys(KEY_2)
        self.env.invalidate_all()
        self.assertEqual(self.staff.identification_id, NIK, 'kunci lama boleh dilepas sesudah rotasi')

    def test_fails_closed_without_key(self):
        self.on()
        self.keys('')
        self.env.invalidate_all()
        self.assertEqual(self.env['hcm.vault']._state(), 'locked')
        with self.assertRaises(UserError):
            self.staff.identification_id  # noqa: B018
        self.assertEqual(self.staff.with_user(self.hr_user).identification_id, '••••', 'layar tetap terbuka')
        with self.assertRaises(UserError):
            self.staff.with_user(self.hr_user).identification_id = '3170000101900055'
        self.staff.with_user(self.hr_user).mobile_phone = '021500200'
        self.staff.flush_recordset()
        with mute_logger('odoo.addons.clickerp_hcm.models.vault'), self.assertRaises(RuntimeError):
            import os  # noqa: PLC0415
            from unittest.mock import patch  # noqa: PLC0415
            with patch.dict(os.environ, {'HCM_ENCRYPTION_STRICT': '1'}):
                self.env['hcm.vault']._register_hook()

    def test_activation_refused_without_key_or_admin(self):
        self.keys('')
        with self.assertRaises(UserError):
            self.env['hcm.vault']._activate()
        self.assertEqual(self.column(self.staff.version_id, 'identification_id'), NIK)
        self.keys(KEY_1)
        with self.assertRaises(UserError):
            self.policy.with_user(self.hr_manager).action_activate_vault()

    def test_uninstall_refused_while_encrypted(self):
        self.on()
        with self.assertRaises(UserError):
            self.env['hcm.vault']._check_can_uninstall()

    def test_old_history_is_scrubbed(self):
        body = Markup('<div>3170000101900044 → <b>%s</b> <i>(%s)</i><br>Lama → <b>Baru</b> <i>(Judul Lain)</i></div>') % (NIK, self.env['hr.version']._fields['identification_id']._description_string(self.env))
        message = self.staff._message_log(body=body, message_type='tracking')
        self.on()
        self.assertNotIn(NIK, message.body)
        self.assertNotIn('3170000101900044', message.body)
        self.assertIn('Lama → <b>Baru</b>', message.body)

    def test_payroll_checks_still_see_the_real_number(self):
        self.on()
        self.staff.with_user(self.hr_manager).l10n_id_npwp = '3170000101900001'
        self.assertEqual(self.staff.l10n_id_npwp, '3170000101900001')
        from odoo.exceptions import ValidationError  # noqa: PLC0415
        with self.assertRaises(ValidationError):
            self.staff.with_user(self.hr_manager).l10n_id_npwp = '123'

    def test_own_preferences_show_own_data(self):
        self.on()
        self.assertEqual(self.staff_user.with_user(self.staff_user).private_phone, '081200001234')
        self.staff_user.with_user(self.staff_user).write({'private_phone': '081299990000'})
        self.assertEqual(self.staff.private_phone, '081299990000')
