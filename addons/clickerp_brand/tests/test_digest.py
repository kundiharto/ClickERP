import re

from odoo.tests import TransactionCase, new_test_user, tagged

FOREIGN = re.compile(r'\bOdoo|odoo\.com|odoocdn|play\.google\.com|apple\.com')
CORE_NAME = 'Your Odoo Periodic Digest'


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestDigest(TransactionCase):
    """Email Ringkasan Berkala beridentitas ClickERP dan perusahaan, tanpa promosi aplikasi lain."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for lang in ('id_ID', 'en_US'):
            cls.env['res.lang']._activate_lang(lang)
        cls.digest = cls.env['digest.digest'].create({'name': 'Ringkasan Uji', 'kpi_res_users_connected': True, 'kpi_mail_message_total': True})
        cls.admin = new_test_user(cls.env, 'ringkasan_admin', groups='base.group_user,base.group_system', lang='id_ID')

    def send(self, lang='id_ID', tips_count=1):
        self.admin.lang = lang
        known = self.env['mail.mail'].search([])
        self.digest.with_context(lang=lang)._action_send_to_user(self.admin, tips_count=tips_count)
        return (self.env['mail.mail'].search([]) - known).body_html

    def test_email_has_no_foreign_brand(self):
        for lang in ('id_ID', 'en_US'):
            body = self.send(lang)
            self.assertIn('ClickERP', body)
            self.assertIn(self.env.company.name, body)
            self.assertIn('data-field="kpi_res_users_connected"', body, 'angkanya tetap tampil')
            self.assertFalse(FOREIGN.findall(body), lang)

    def test_button_colour(self):
        """Ungu bawaan perangkat lunak asal diganti; warna pilihan perusahaan tetap dipakai."""
        button = re.compile(r'\.td_button_connect \{\s*background-color: (#\w+)')
        for chosen, shown in (('#875A7B', '#6552c8'), ('#714B67', '#6552c8'), (False, '#6552c8'), ('#0a7d4f', '#0a7d4f')):
            self.env.company.email_secondary_color = chosen
            self.assertEqual(button.search(self.send())[1], shown)

    def test_built_in_tips_are_not_sent(self):
        """Tips bawaan memuat gambar dan nama perangkat lunak asal, sebagian tentang fitur yang tidak ada di ClickERP."""
        self.admin.group_ids += self.env['digest.tip'].search([]).group_id
        self.assertFalse(FOREIGN.findall(self.send(tips_count=1000)))

    def test_own_tip_is_sent(self):
        self.env['digest.tip'].create({'name': 'Tips sendiri', 'sequence': 0, 'tip_description': '<p>Catat kunjungan di <a href="/odoo/crm">CRM</a>.</p>'})
        self.assertIn('Catat kunjungan di', self.send())

    def test_default_name(self):
        default = self.env.ref('digest.digest_digest_default')
        default.with_context(lang='en_US').name = CORE_NAME
        default.with_context(lang='id_ID').name = 'ClickERP Digest Berkala Anda'
        self.env['digest.digest']._clickerp_default_name()
        self.assertEqual([default.with_context(lang=lang).name for lang in ('en_US', 'id_ID')], ['Periodic Summary', 'Ringkasan Berkala'])

    def test_renamed_digest_is_kept(self):
        default = self.env.ref('digest.digest_digest_default')
        default.with_context(lang='en_US').name = 'Angka Harian'
        default.with_context(lang='id_ID').name = 'Angka Harian Toko'
        self.env['digest.digest']._clickerp_default_name()
        self.assertEqual([default.with_context(lang=lang).name for lang in ('en_US', 'id_ID')], ['Angka Harian', 'Angka Harian Toko'])
