import json
from unittest.mock import patch

from lxml import html

from odoo.tests import HttpCase, tagged
from odoo.tools import config

from odoo.addons.clickerp_website_crm import uninstall_hook


@tagged('post_install', '-at_install')
class TestContactForm(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env.ref('base.default_website')
        cls.website.write({'crm_default_team_id': False, 'crm_default_user_id': False})
        cls.env['crm.team'].search([]).action_archive()
        cls.env.ref('sales_team.group_sale_manager').user_ids = [(5,)]
        cls.head, cls.rep, cls.manager = (cls._user(n, g) for n, g in (
            ('ketua.situs', 'sales_team.group_sale_salesman'), ('sales.situs', 'sales_team.group_sale_salesman'), ('manajer.situs', 'sales_team.group_sale_manager')))
        cls.page = cls.env.ref('website.contactus')

    @classmethod
    def _user(cls, login, group):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'email': f'{login}@contoh.test', 'group_ids': [(6, 0, [cls.env.ref(group).id])]})

    def _team(self, user=None):
        return self.env['crm.team'].create({'name': 'Tim Uji', 'user_id': user.id if user else False, 'use_opportunities': True, 'company_id': False})

    def _form(self):
        return html.fromstring(self.url_open('/contactus').text).get_element_by_id('contactus_form')

    def _send(self, **extra):
        """Mengirim formulir seperti peramban: nama isian dan tujuannya diambil dari halamannya."""
        form = self._form()
        text = {'contact1': 'Budi Contoh', 'contact2': '021 555 0101', 'contact3': 'budi@contoh.test', 'contact4': 'PT Contoh', 'contact5': 'Alat uji tekan', 'contact6': 'Butuh dua unit'}
        data = {form.get_element_by_id(key).get('name'): value for key, value in text.items()}
        res = self.url_open(f"/website/form/{form.get('data-model_name')}", data={**data, **extra})
        return self.env['crm.lead'].browse(json.loads(res.text)['id'])

    def test_request_becomes_an_opportunity(self):
        self.assertEqual(self._form().get('data-model_name'), 'crm.lead')
        self._team(self.head)
        lead = self._send()
        self.assertEqual((lead.name, lead.contact_name, lead.partner_name, lead.email_from), ('Alat uji tekan', 'Budi Contoh', 'PT Contoh', 'budi@contoh.test'))
        self.assertIn('0101', lead.phone)
        self.assertIn('Butuh dua unit', lead.description)
        self.assertNotIn('Other Information', lead.description, 'semua isian masuk ke kolomnya sendiri')

    def test_no_company_address_in_the_page(self):
        self.assertFalse(self._form().xpath(".//input[@name='email_to']"))

    def test_leader_gets_it_when_nobody_is_set(self):
        self._team()
        team = self._team(self.head)
        lead = self._send()
        self.assertEqual((lead.team_id, lead.user_id), (team, self.head))

    def test_manager_gets_it_when_no_team_has_a_leader(self):
        self._team()
        user = self._send().user_id
        self.assertTrue(user.has_group('sales_team.group_sale_manager'))
        self.assertFalse(user.has_group('base.group_system'), 'bukan akun Administrator selama ada Manajer Penjualan')

    def test_settings_win(self):
        self._team(self.head)
        self.website.write({'crm_default_team_id': self._team().id, 'crm_default_user_id': self.rep.id})
        lead = self._send()
        self.assertEqual((lead.team_id, lead.user_id), (self.website.crm_default_team_id, self.rep))

    def test_settings_are_on_the_website_screen(self):
        self.env['res.config.settings'].create({'website_id': self.website.id, 'website_contact_user_id': self.rep.id}).execute()
        self.assertEqual(self.website.crm_default_user_id, self.rep)

    def test_subject_from_a_link_is_kept(self):
        values = html.fromstring(self.url_open('/contactus?subject=Jangka+sorong').text).xpath("//span[@data-for='contactus_form']")[0].get('data-values')
        self.assertIn("'name': 'Jangka sorong'", values)

    def test_a_page_edited_in_the_website_editor_is_left_alone(self):
        """Editor situs menyimpan salinan halamannya sendiri. Bila di sana formulirnya sengaja mengirim email, pilihan itu tetap."""
        mail = self.page.arch_db.replace('data-model_name="crm.lead"', 'data-model_name="mail.mail"')
        self.page.with_context(website_id=self.website.id).write({'arch': mail})
        own = self.env['ir.ui.view'].search([('key', '=', 'website.contactus'), ('website_id', '=', self.website.id)])
        self.assertTrue(own)
        self.env['website']._contact_form_to_crm()
        self.assertIn('data-model_name="mail.mail"', own.arch_db)

    def test_a_form_with_other_fields_is_left_alone(self):
        mail = self.page.arch_db.replace('data-model_name="crm.lead"', 'data-model_name="mail.mail"').replace('id="contact4"', 'id="npwp"')
        self.page.arch_db = mail
        self.env['website']._contact_form_to_crm()
        self.assertIn('data-model_name="mail.mail"', self.page.arch_db)

    def test_uninstall_puts_the_email_form_back(self):
        """Tanpa modul ini CRM bisa ikut dilepas, dan formulir yang menuju CRM akan ditolak."""
        uninstall_hook(self.env)
        self.assertIn('data-model_name="mail.mail"', self.page.arch_db)
        self.assertIn('contact7', self.page.arch_db)

    def test_server_that_reads_pages_from_files(self):
        """Server dengan --dev=xml menampilkan berkas aslinya, kecuali halamannya ditandai sudah diubah."""
        with patch.dict(config.options, {'dev_mode': ['xml']}):
            self.page.invalidate_recordset(['arch'])
            self.assertIn('data-model_name="crm.lead"', self.page.arch)

    def test_page_converted_before_it_was_marked(self):
        self.page.arch_updated = False
        self.env['website']._contact_form_to_crm()
        self.assertTrue(self.page.arch_updated)
