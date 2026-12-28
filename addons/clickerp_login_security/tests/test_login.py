from unittest.mock import patch

from odoo.api import Environment
from odoo.exceptions import AccessDenied, UserError
from odoo.tests import HttpCase, tagged

from .common import SANDI, LoginCommon


@tagged('post_install', '-at_install', 'clickerp_login_security')
class TestLogin(LoginCommon):

    def _login(self, user, password=SANDI):
        return self.env['res.users'].authenticate({'type': 'password', 'login': user.login, 'password': password}, {'interactive': True})

    # ------------------------------------------------------------------ kode masuk
    def test_required_without_email_asks_to_prepare_instead_of_locking_out(self):
        self.rule().second_step = 'required'
        self.assertIsNone(self.clerk._mfa_type(), 'tidak ada server email, jadi kodenya tidak akan sampai')
        self.assertEqual(self.clerk._login_setup(), {'code': 'required', 'password': False})
        self.assertEqual(self.clerk.login_protection, 'setup')
        self.assertTrue(self.clerk._rpc_api_keys_only(), 'program lain harus memakai kunci API')
        self.assertFalse(self.other._login_setup())

    def test_required_with_email_sends_a_code(self):
        self.mail_server()
        self.rule().second_step = 'required'
        self.assertEqual(self.clerk._mfa_type(), 'totp_mail')
        self.assertEqual(self.clerk._mfa_url(), '/web/login/totp')
        self.assertFalse(self.clerk._login_setup())
        self.clerk.email = False
        self.assertIsNone(self.clerk._mfa_type(), 'tanpa alamat email')
        self.clerk.email = 'kasir@contoh.test'
        self.policy.email_code = False
        self.assertIsNone(self.clerk._mfa_type())
        self.assertEqual(self.clerk._login_setup()['code'], 'required')

    def test_fresh_server_checks_before_anyone_is_logged_in(self):
        """Pemeriksaannya berjalan sebelum ada pengguna yang masuk. Pada server yang baru menyala, hak akunnya belum tersimpan di mana pun."""
        self.mail_server()
        self.rule().second_step = 'required'
        nobody = Environment(self.env.cr, None, {})['res.users']         # env(user=None) berarti pengguna yang sama, bukan tanpa pengguna
        for user, url in ((self.clerk, '/web/login/totp'), (self.admin, None), (self.other, None)):
            self.env.flush_all()
            self.env.invalidate_all()
            self.env.transaction.invalidate_ormcache()
            self.assertEqual(nobody.browse(user.id)._mfa_url(), url, user.login)

    def test_visitor_check_does_not_empty_the_rights(self):
        """Halaman masuk berjalan sebagai pengunjung umum, yang tidak boleh membaca kelompok. Jawaban kosongnya tidak boleh tersimpan sebagai hak akun itu."""
        rights = set(self.admin.all_group_ids.ids)
        self.env.flush_all()
        self.env.invalidate_all()
        self.env.transaction.invalidate_ormcache()
        self.env(user=self.env.ref('base.public_user'), su=False)['res.users'].browse(self.admin.id)._mfa_url()
        self.assertEqual(set(self.admin._get_group_ids()), rights)

    def test_app_is_always_preferred(self):
        self.mail_server()
        self.rule().second_step = 'required'
        self.clerk.totp_secret = 'JBSWY3DPEHPK3PXP'
        self.assertEqual((self.clerk._mfa_type(), self.clerk.login_protection), ('totp', 'app'))
        self.assertFalse(self.clerk._login_setup())

    def test_strictest_role_wins(self):
        self.clerk.group_ids = [(4, self.boss_role.id)]
        self.rule(self.boss_role).second_step = 'remind'
        self.assertEqual(self.clerk._login_setup()['code'], 'remind')
        self.rule().second_step = 'required'
        self.assertEqual(self.clerk._login_need(), 'required')
        self.rule().second_step = 'off'
        self.assertEqual(self.clerk._login_need(), 'remind')

    def test_required_code_cannot_be_switched_off_by_its_owner(self):
        self.rule().second_step = 'required'
        self.clerk.totp_secret = 'JBSWY3DPEHPK3PXP'
        with self.assertRaises(UserError):
            self.clerk.with_user(self.clerk).action_totp_disable()
        self.clerk.with_user(self.admin)._login_check_disable()   # administrator bisa menolong yang kehilangan ponsel
        self.rule().second_step = 'remind'
        self.clerk.with_user(self.clerk)._login_check_disable()

    def test_email_used_for_codes_cannot_be_cleared_by_its_owner(self):
        self.mail_server()
        self.rule().second_step = 'required'
        mine = self.clerk.with_user(self.clerk)
        with self.assertRaises(UserError), self.cr.savepoint():
            mine.write({'email': False})
        mine.write({'email': 'baru@contoh.test'})
        self.clerk.with_user(self.admin).write({'email': False})
        self.clerk.write({'email': 'kasir@contoh.test', 'totp_secret': 'JBSWY3DPEHPK3PXP'})
        mine.write({'email': False})

    # ------------------------------------------------------------------ kata sandi
    def test_password_rules(self):
        self.policy.write({'password_length': 10, 'password_mixed': True, 'password_personal': True})
        for wrong in ('Pendek7', 'hanyahurufsaja', '12345678901', 'kasirwan-2026-x', 'xx-Rahmat-2026', 'kasir.uji-2026'):
            with self.assertRaises(UserError, msg=wrong), self.cr.savepoint():
                self.clerk.password = wrong
        self.clerk.password = 'Senja-merpati-88'
        self.clerk.write({'login': 'hr', 'name': 'HR'})
        self.clerk.password = 'Tahrir-senja-88'   # memuat huruf hr, tetapi bukan loginnya
        self.policy.password_length = 0
        self.policy.password_mixed = False
        with self.assertRaises(UserError):
            self.clerk.password = 'HR'

    def test_old_weak_password_is_noticed_at_login(self):
        self._login(self.clerk)
        self.assertFalse(self.clerk.password_weak)
        self.policy.write({'password_length': 40, 'password_old': 'remind'})
        self._login(self.clerk)
        self.assertTrue(self.clerk.password_weak)
        self.assertEqual(self.clerk._login_setup(), {'code': False, 'password': 'remind'})
        self.assertEqual(self.policy.weak_count, 1)
        self.clerk.password = 'x' * 40
        self.assertFalse(self.clerk.password_weak)
        self.assertFalse(self.clerk._login_setup())

    def test_wrong_password_marks_nothing(self):
        self.policy.password_length = 40
        with self.assertRaises(AccessDenied):
            self._login(self.clerk, 'salah')
        self.assertFalse(self.clerk.password_weak)


@tagged('post_install', '-at_install', 'clickerp_login_security')
class TestScreen(LoginCommon, HttpCase):

    def test_browser_is_told_what_to_prepare(self):
        self.rule().second_step = 'required'
        self.authenticate(self.clerk.login, SANDI)
        self.assertEqual(self.make_jsonrpc_request('/web/session/get_session_info', {})['login_setup'], {'code': 'required', 'password': False})
        self.assertEqual(self.make_jsonrpc_request('/web/dataset/call_kw', {'model': 'res.users', 'method': 'login_setup_state', 'args': [], 'kwargs': {}}),
                         {'code': 'required', 'password': False})

    def test_login_page_asks_for_the_code(self):
        self.rule().second_step = 'required'
        self.clerk.totp_secret = 'JBSWY3DPEHPK3PXP'
        self.env.flush_all()
        page = self.url_open('/web/login')
        token = page.text.split('name="csrf_token" value="')[1].split('"')[0]
        res = self.url_open('/web/login', data={'login': self.clerk.login, 'password': SANDI, 'csrf_token': token})
        self.assertIn('/web/login/totp', res.url)

    def _submit(self, user):
        """Kirim formulir masuk yang sebenarnya, dari alamat yang berbeda dengan yang tersimpan."""
        self.Param.set_str('web.base.url', 'http://alamat-lama.test')
        self.env.flush_all()
        self.env.transaction.invalidate_ormcache()
        token = self.url_open('/web/login').text.split('name="csrf_token" value="')[1].split('"')[0]
        return self.url_open('/web/login', data={'login': user.login, 'password': SANDI, 'csrf_token': token})

    def test_administrator_from_another_address(self):
        """Inti menyimpan alamat baru saat administrator masuk, dan itu mengosongkan cache hak tepat sebelum kode masuk diperiksa.
        Yang punya email tidak terkena, karena haknya dibaca sekali lagi sebagai dirinya sendiri."""
        self.admin.email = False
        res = self._submit(self.admin)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.url.endswith('/odoo'), res.url)
        self.assertNotEqual(self.Param.get_str('web.base.url'), 'http://alamat-lama.test', 'pemicunya memang terjadi')

    def test_administrator_from_another_address_with_email_code(self):
        self.mail_server()
        self.rule(self.env.ref('base.group_system')).second_step = 'required'
        with patch.object(type(self.env['res.users']), '_send_totp_mail_code', autospec=True):
            res = self._submit(self.admin)
        self.assertEqual(res.status_code, 200)
        self.assertIn('/web/login/totp', res.url)
