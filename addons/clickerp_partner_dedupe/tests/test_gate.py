"""Gerbang anti-duplikat pada jalur cepat pembuatan kontak (ZF-001, ZF-002)."""
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'zf_gate')
class TestQuickPathGate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env.ref('base.user_admin')
        cls.env['ir.config_parameter'].sudo().search([('key', '=', 'clickerp_dedupe.override_mode')]).unlink()
        cls.P = cls.env['res.partner']
        cls.UP = cls.P.with_user(cls.user)
        cls.old = cls.P.create({'name': 'PT Gerbang Sentosa', 'is_company': True, 'email': 'halo@gerbangsentosa.co.id',
                                'phone': '0812-9999-0001'})

    def _count(self):
        return self.P.search_count([])

    def test_default_mode_asks_for_reason(self):
        self.assertEqual(self.env['partner.dedupe.service'].get_config()['mode'], 'require_reason')

    def test_quick_create_blocked_when_similar_company_exists(self):
        n = self._count()
        with self.assertRaises(ValidationError):
            self.UP.name_create('PT. Gerbang Sentosa')
        self.assertEqual(self._count(), n)

    def test_quick_create_blocked_on_same_email(self):
        with self.assertRaises(ValidationError):
            self.UP.name_create('Orang Lain <halo@gerbangsentosa.co.id>')

    def test_quick_create_blocked_on_same_person_name(self):
        self.P.create({'name': 'Budi Gerbang Santoso'})
        with self.assertRaises(ValidationError):
            self.UP.name_create('Budi Gerbang Santoso')

    def test_quick_create_allows_new_contact(self):
        pid, _name = self.UP.name_create('CV Anyar Mandiri Jaya')
        self.assertTrue(self.P.browse(pid).exists())

    def test_find_or_create_not_blocked(self):
        partner = self.UP.find_or_create('PT Gerbang Sentosa <baru@lain.example>')
        self.assertTrue(partner)

    def test_public_form_reuses_contact_on_same_email(self):
        self.assertEqual(self.P._clickerp_find_or_create('halo@gerbangsentosa.co.id', 'Siapa Saja'), self.old)

    def test_public_form_flags_same_phone_instead_of_linking(self):
        partner = self.P._clickerp_find_or_create('lain@example.com', 'Pengunjung Publik', phone='081299990001')
        self.assertNotEqual(partner, self.old)
        cand = self.env['partner.duplicate.candidate'].search(
            ['|', ('partner_a_id', '=', partner.id), ('partner_b_id', '=', partner.id)])
        self.assertEqual(cand.partner_a_id | cand.partner_b_id, partner | self.old)

    def test_lead_conversion_stops_on_same_phone_until_confirmed(self):
        lead = self.env['crm.lead'].with_user(self.user).create({'name': 'Peluang', 'contact_name': 'Kontak Baru Sekali', 'phone': '081299990001'})
        n = self._count()
        with self.assertRaises(ValidationError):
            lead._create_customer()
        self.assertEqual(self._count(), n)
        lead.dedupe_confirm_new = True
        self.assertTrue(lead._create_customer())

    def test_lead_contact_under_chosen_company_is_allowed(self):
        lead = self.env['crm.lead'].with_user(self.user).create({'name': 'Peluang 2', 'partner_id': self.old.id, 'contact_name': 'Staf Pembelian', 'phone': '081299990001'})
        self.assertTrue(lead._create_customer())

    def test_ai_action_create_goes_through_gate(self):
        if 'clickerp.ai.action' not in self.env:
            self.skipTest('clickerp_ai tidak terpasang')
        conv = self.env['clickerp.ai.conversation'].with_user(self.user).create({})
        action = self.env['clickerp.ai.action'].sudo().create({
            'conversation_id': conv.id, 'user_id': self.user.id, 'kind': 'create', 'model': 'res.partner',
            'values': {'name': 'PT Gerbang Sentosa', 'is_company': True}})
        n = self._count()
        action.with_user(self.user).action_approve()
        self.assertEqual(action.state, 'failed')
        self.assertEqual(self._count(), n)

    def test_agent_step_create_goes_through_gate(self):
        try:
            from odoo.addons.clickerp_ai_native.models.agent import execute_step
        except ImportError:
            self.skipTest('clickerp_ai_native tidak terpasang')
        if 'clickerp.agent.policy' not in self.env:
            self.skipTest('clickerp_ai_native tidak terpasang')
        with self.assertRaises(ValidationError):
            execute_step(self.env(user=self.user), {'kind': 'create', 'model': 'res.partner',
                                                    'values': {'name': 'PT Gerbang Sentosa', 'is_company': True}})

    # ------------------------------------------------- telepon/email yang sama
    def test_edit_contact_blocked_on_same_phone_until_reason(self):
        other = self.UP.create({'name': 'Rina Kencana'})
        with self.assertRaisesRegex(ValidationError, 'PT Gerbang Sentosa'):
            other.web_save({'phone': '+62 812 9999 0001'}, {})
        with self.assertRaisesRegex(ValidationError, 'PT Gerbang Sentosa'):
            other.web_save({'email': 'HALO@gerbangsentosa.co.id'}, {})
        with self.assertRaises(ValidationError):
            other.web_save_multi([{'phone': '081299990001'}], {})
        other.web_save({'phone': '+62 812 9999 0001', 'duplicate_override_reason': 'shared_office_phone'}, {})
        self.assertEqual(other.phone_e164, self.old.phone_e164)

    def test_edit_contact_not_blocked_when_harmless(self):
        """Nomor yang tidak diganti, nomor rekan satu perusahaan, dan mode peringatan tidak menghalangi."""
        twin = self.UP.create({'name': 'Kembaran Lama', 'phone': '081299990001'})
        twin.web_save({'phone': '0812 9999 0001', 'comment': 'hanya merapikan format'}, {})
        staff = self.UP.create({'name': 'Staf Gerbang', 'parent_id': self.old.id})
        staff.web_save({'phone': '081299990001'}, {})
        self.env['ir.config_parameter'].sudo().set_str('clickerp_dedupe.override_mode', 'warn')
        self.UP.create({'name': 'Mode Peringatan'}).web_save({'phone': '081299990001'}, {})

    def test_user_form_checks_phone(self):
        Users = self.env['res.users'].with_user(self.user).with_context(no_reset_password=True)
        with self.assertRaisesRegex(ValidationError, 'PT Gerbang Sentosa'):
            Users.web_save({'name': 'Akun Kembar', 'login': 'akun_kembar', 'phone': '081299990001'}, {})
        user = Users.browse(Users.web_save({'name': 'Akun Baru Uji', 'login': 'akun_baru_uji', 'phone': '081299990777'}, {})[0]['id'])
        with self.assertRaisesRegex(ValidationError, 'PT Gerbang Sentosa'):
            user.web_save({'phone': '081299990001'}, {})
        user.partner_id.duplicate_override_reason = 'shared_office_phone'
        user.web_save({'phone': '081299990001'}, {})
        self.assertEqual(user.partner_id.phone_e164, self.old.phone_e164)
