import re

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import config

from odoo.addons.clickerp_guide.navigation import guide_error

from .res_groups import STEPS

PROTECTIONS = [('app', 'Kata sandi dan aplikasi'), ('email', 'Kata sandi dan kode email'), ('setup', 'Diminta menyiapkan saat masuk'), ('password', 'Kata sandi saja')]


class ResUsers(models.Model):
    _inherit = 'res.users'

    password_weak = fields.Boolean('Kata Sandi Lemah', readonly=True, copy=False, groups='base.group_system',
                                   help='Belum memenuhi aturan kata sandi. Diperiksa saat orangnya masuk; kata sandinya sendiri tidak disimpan.')
    login_need = fields.Selection(STEPS, 'Kode Masuk', compute='_compute_login_protection', groups='base.group_system')
    login_protection = fields.Selection(PROTECTIONS, 'Cara Masuk', compute='_compute_login_protection', groups='base.group_system')

    @api.depends('group_ids', 'totp_secret', 'email')
    def _compute_login_protection(self):
        for user in self:
            user.login_need = user._login_need()
            if user.sudo().totp_enabled:
                user.login_protection = 'app'
            elif user._mfa_type():
                user.login_protection = 'email'
            else:
                user.login_protection = 'setup' if user.login_need == 'required' else 'password'

    # ------------------------------------------------------------------ kode masuk
    def _login_need(self):
        self.ensure_one()
        # sudo: ditanyakan sebelum ada pengguna yang masuk, jadi belum ada hak yang bisa dipakai untuk membaca kelompoknya.
        return self.env['res.groups'].browse(self.sudo()._get_group_ids())._login_second_step()

    def _login_email_ready(self):
        """Kode lewat email hanya diandalkan bila benar-benar bisa dikirim; bila tidak, orangnya terkunci di luar."""
        self.ensure_one()
        return bool(self.sudo().email) and self.env['ir.config_parameter'].sudo().get_bool('clickerp_login.email_code') and self._login_mail_server()

    @api.model
    def _login_mail_server(self):
        """Server email milik satu karyawan tidak dihitung: aplikasi tidak memakainya untuk mengirim kode ke orang lain."""
        Server = self.env['ir.mail_server'].sudo()
        return bool(Server.search_count(Server._find_mail_server_allowed_domain(), limit=1)) or config.get('smtp_server') not in (None, False, '', 'localhost', '127.0.0.1')

    def _mfa_type(self):
        kind = super()._mfa_type()
        if kind is None and self._login_need() == 'required' and self._login_email_ready():
            return 'totp_mail'
        return kind

    def write(self, vals):
        if 'email' in vals and not vals['email'] and self.env.user in self and self.env.user._mfa_type() == 'totp_mail':
            raise UserError(self.env._('Kode masuk Anda dikirim ke email ini, jadi alamatnya tidak bisa dikosongkan. Ganti dengan alamat lain, atau siapkan aplikasi autentikator dulu.'))
        return super().write(vals)

    def _rpc_api_keys_only(self):
        return super()._rpc_api_keys_only() or self._login_need() == 'required'

    def _login_check_disable(self):
        if self.env.user in self and self.env.user._login_need() == 'required':
            raise guide_error(self.env, self.env._('Peran Anda wajib memakai kode masuk, jadi tidak bisa dimatikan sendiri. Bila ponselnya hilang atau diganti, kode masuknya dimatikan administrator dari data pengguna Anda.'),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'))

    def action_totp_disable(self):
        self._login_check_disable()
        return super().action_totp_disable()   # kata sandinya ditanyakan lagi di sini
    setattr(action_totp_disable, '__has_check_identity', True)   # syarat jendela konfirmasi kata sandi bawaan

    # ------------------------------------------------------------------ kata sandi
    def _login_password_problem(self, password):
        """Alasan kata sandi ditolak, atau False. Panjangnya diperiksa modul bawaan."""
        self.ensure_one()
        Param = self.env['ir.config_parameter'].sudo()
        if Param.get_bool('clickerp_login.password_mixed') and not (re.search(r'[^\W\d_]', password) and re.search(r'\d', password)):
            return self.env._('Kata sandi harus berisi huruf dan angka.')
        if Param.get_bool('clickerp_login.password_personal'):
            user = self.sudo()
            login, typed = (user.login or '').casefold(), password.casefold()
            words = [w for w in [login, *re.split(r'[\W_]+', f'{user.name or ""} {login.split("@")[0]}'.casefold())] if len(w) > 3]
            if typed == login or any(word in typed for word in words):
                return self.env._('Kata sandi tidak boleh memuat nama atau login Anda.')
        return False

    def _set_password(self):
        for user in self:
            if user.password and (problem := user._login_password_problem(user.password)):
                raise UserError(problem)
        super()._set_password()
        self.sudo().filtered('password_weak').password_weak = False

    def authenticate(self, credential, user_agent_env):
        auth_info = super().authenticate(credential, user_agent_env)
        if auth_info.get('auth_method') == 'password' and credential.get('password'):
            user = self.env(user=auth_info['uid']).user
            shortest = self.env['ir.config_parameter'].sudo().get_int('auth_password_policy.minlength')
            weak = len(credential['password']) < shortest or bool(user._login_password_problem(credential['password']))
            if user.sudo().password_weak != weak:
                user.sudo().password_weak = weak
        return auth_info

    # ------------------------------------------------------------------ yang perlu disiapkan pengguna
    def _login_setup(self):
        """Yang masih harus disiapkan orang ini, dibaca layar sesudah masuk. False bila tidak ada."""
        self.ensure_one()
        if not self._is_internal():
            return False
        need, me = self._login_need(), self.sudo()
        code = need if need != 'off' and not me.totp_enabled and not (need == 'required' and self._mfa_type()) else False
        old = me.password_weak and self.env['ir.config_parameter'].sudo().get_str('clickerp_login.password_old')
        old = old if old in ('remind', 'required') else False
        return {'code': code, 'password': old} if code or old else False

    @api.model
    def login_setup_state(self):
        return self.env.user._login_setup()
