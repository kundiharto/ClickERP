"""Kontak dokumennya masuk ke peran yang memang untuknya, bukan ke peran yang kebetulan paling atas."""
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

from .test_sign import make_pdf

WIZARD = 'clickerp.sign.send.wizard'


@tagged('post_install', '-at_install', 'clickerp_sign')
class TestSubjectRole(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        if not hasattr(type(Partner), '_clickerp_sign_partner'):
            cls.skipTest(cls, 'Belum ada data yang bisa dimintakan tanda tangan')
        cls.user = new_test_user(cls.env, 'sign_sdm_uji', groups='base.group_user,clickerp_sign.group_sign_user,base.group_partner_manager')
        cls.employee_role = cls.env.ref('clickerp_sign.role_employee')
        cls.company_role = cls.env.ref('clickerp_sign.role_company')
        cls.company_role.sequence = 1       # perusahaan ditaruh paling atas; dulu kontak karyawannya masuk ke sini
        cls.budi, cls.sari, cls.boss = Partner.create([{'name': n, 'email': f'{n.lower()}@example.com'} for n in ('Budi', 'Sari', 'Direktur')])
        cls.template = cls._template('Kontrak Uji', cls.company_role | cls.employee_role)

    @classmethod
    def _template(cls, name, roles):
        return cls.env['clickerp.sign.template'].create({'name': name, 'datas': make_pdf(1), 'item_ids': [
            (0, 0, {'name': role.name, 'type': 'signature', 'role_id': role.id, 'page': 1, 'pos_x': 10, 'pos_y': 10 + 20 * i, 'width': 30, 'height': 10}) for i, role in enumerate(roles)]})

    def wizard(self, records, **vals):
        """Seperti tombol Minta Tanda Tangan: satu data atau banyak sekaligus."""
        Wizard = self.env[WIZARD].with_user(self.user).with_context(default_res_model='res.partner', default_res_id=records.id if len(records) == 1 else False)
        return Wizard.create({**({'res_ids': records.ids} if len(records) > 1 else {}), **vals})

    def people(self, lines):
        return {line.role_id: line.partner_id for line in lines}

    def test_standard_role_is_marked(self):
        self.assertTrue(self.employee_role.is_subject)
        self.assertFalse((self.company_role | self.env.ref('clickerp_sign.role_party1')).filtered('is_subject'))

    def test_template_known_from_the_start(self):
        wizard = self.wizard(self.budi, template_id=self.template.id)
        self.assertEqual(self.people(wizard.line_ids), {self.company_role: self.env['res.partner'], self.employee_role: self.budi})

    def test_template_chosen_in_the_window(self):
        form = Form(self.wizard(self.budi))
        form.template_id = self.template
        self.assertEqual({line['role_id']: line['partner_id'] for line in form.line_ids._records}, {self.company_role.id: False, self.employee_role.id: self.budi.id})

    def test_without_a_mark_the_first_role_is_used(self):
        self.employee_role.is_subject = False
        wizard = self.wizard(self.budi, template_id=self.template.id)
        self.assertEqual(self.people(wizard.line_ids), {self.company_role: self.budi, self.employee_role: self.env['res.partner']})

    def test_changing_the_template_keeps_everyone_in_their_role(self):
        form = Form(self.wizard(self.budi, template_id=self.template.id))
        with form.line_ids.edit(0) as line:
            line.partner_id = self.boss
        other = self._template('Kontrak Lain Uji', self.employee_role | self.company_role)
        form.template_id = other
        self.assertEqual({line['role_id']: line['partner_id'] for line in form.line_ids._records}, {self.company_role.id: self.boss.id, self.employee_role.id: self.budi.id})

    def test_many_documents_at_once(self):
        """Yang dikosongkan ialah peran Karyawan; wakil perusahaannya tetap satu orang untuk semua."""
        wizard = self.wizard(self.budi | self.sari, template_id=self.template.id)
        self.assertEqual(wizard.subject_role_name, 'Karyawan')
        with self.assertRaisesRegex(UserError, 'Karyawan'):
            wizard.action_save_draft()
        wizard.line_ids.filtered(lambda l: l.role_id == self.company_role).partner_id = self.boss
        requests = self.env['clickerp.sign.request'].search(wizard.action_save_draft()['domain'])
        self.assertEqual({r.res_id: self.people(r.signer_ids) for r in requests}, {
            p.id: {self.company_role: self.boss, self.employee_role: p} for p in self.budi | self.sari})
