from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase

SANDI = 'Gudang7-merpati-senja'


class LoginCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Param = cls.env['ir.config_parameter'].sudo()
        for key, value in (('auth_password_policy.minlength', 0), ('auth_totp.policy', False), ('clickerp_login.password_mixed', False),
                           ('clickerp_login.password_personal', False), ('clickerp_login.password_old', 'off'), ('clickerp_login.email_code', False)):
            {bool: cls.Param.set_bool, int: cls.Param.set_int, str: cls.Param.set_str}[type(value)](key, value)
        cls.env['ir.mail_server'].search([]).active = False
        cls.role = cls.env['res.groups'].create({'name': 'Peran Uang Uji', 'implied_ids': [(4, cls.env.ref('base.group_user').id)]})
        cls.boss_role = cls.env['res.groups'].create({'name': 'Kepala Uang Uji', 'implied_ids': [(4, cls.role.id)]})
        cls.clerk = new_test_user(cls.env, 'kasir.uji', groups='base.group_user', name='Rahmat Kasirwan', email='kasir@contoh.test', password=SANDI)
        cls.clerk.group_ids = [(4, cls.role.id)]
        cls.other = new_test_user(cls.env, 'umum.uji', groups='base.group_user', name='Orang Lain', email='umum@contoh.test', password=SANDI)
        cls.admin = new_test_user(cls.env, 'admin.uji', groups='base.group_system', name='Pengelola Uji', email='pengelola@contoh.test', password=SANDI)
        cls.policy = cls.env['clickerp.login.policy'].browse(cls.env['clickerp.login.policy']._open()['res_id'])

    def rule(self, group=None):
        group = group or self.role
        return self.policy.rule_ids.filtered(lambda r: r.group_id == group) or self.env['clickerp.login.rule'].create({'policy_id': self.policy.id, 'group_id': group.id})

    def mail_server(self):
        server = self.env['ir.mail_server'].create({'name': 'Uji', 'smtp_host': 'smtp.contoh.test'})
        self.policy.email_code = True
        return server
