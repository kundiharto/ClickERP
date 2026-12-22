"""Formulir Kontak harus dapat dibuka dan disimpan oleh setiap peran, termasuk untuk orang pribadi yang hanya punya NIK."""
from lxml import etree

from odoo.tests import Form, TransactionCase, new_test_user, tagged

NIK = '3171234567890009'
ROLES = ['role_sales', 'role_supply', 'role_accountant', 'role_production', 'role_production_manager', 'role_hr', 'role_hr_manager',
         'role_service', 'role_service_manager', 'role_admin']


@tagged('post_install', '-at_install')
class TestContactForm(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {}
        for role in ROLES:
            if cls.env.ref(f'clickerp_roles.{role}', raise_if_not_found=False):
                cls.users[role] = new_test_user(cls.env, f'kontak_{role}', groups=f'clickerp_roles.{role}')
        cls.users['staf'] = new_test_user(cls.env, 'kontak_staf', groups='base.group_user')
        cls.person = cls.env['res.partner'].create({'name': 'Orang Tanpa NPWP', 'clickerp_nik': NIK})
        cls.company = cls.env['res.partner'].create({'name': 'PT Tanpa NPWP Uji', 'is_company': True})

    def test_01_every_role_opens_the_form(self):
        self.assertGreater(len(self.users), 6)
        for role, user in self.users.items():
            for partner in self.person | self.company:
                self.env.invalidate_all()
                with self.subTest(role=role, partner=partner.name):
                    self.assertEqual(Form(partner.with_user(user)).name, partner.name)

    def test_02_roles_that_may_edit_can_save(self):
        saved = []
        for role, user in self.users.items():
            if not (self.person.with_user(user).has_access('write') and self.env['res.partner'].with_user(user).has_access('create')):
                continue
            saved.append(role)
            with self.subTest(role=role):
                with Form(self.person.with_user(user)) as form:
                    form.comment = f'Catatan {role}'
                new = Form(self.env['res.partner'].with_user(user))
                new.name = f'Kontak baru {role}'
                self.assertTrue(new.save())
        self.assertLessEqual({'role_sales', 'role_supply', 'role_accountant', 'role_admin'}, set(saved))
        self.assertEqual(self.person.clickerp_nik, NIK, 'menyimpan tanpa hak melihat NIK tidak boleh menghapusnya')

    def test_03_nik_never_reaches_roles_without_the_right(self):
        for role in ('role_sales', 'staf'):
            Partner = self.env['res.partner'].with_user(self.users[role])
            shown = etree.fromstring(Partner.get_views([(False, 'form')])['views']['form']['arch']).xpath('//field/@name')
            readable = [f for f in set(shown) if f in Partner._fields and Partner._fields[f].type in ('char', 'text', 'html')]
            self.env.invalidate_all()
            self.assertNotIn(NIK, str(self.person.with_user(self.users[role]).read(readable)), role)
