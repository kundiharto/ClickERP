"""Kanal Inquiry dari Lead dikenali lewat kode, bukan nama yang bisa diubah atau diterjemahkan."""
from odoo.tests import tagged

from .test_inquiry import InquiryCommon


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestChannel(InquiryCommon):

    def lead(self, medium=None, **vals):
        return self.env['crm.lead'].create({'name': 'Dari situs', 'partner_id': self.partner.id, 'user_id': self.sales.id,
                                            'medium_id': self.env['utm.mixin']._utm_ref(medium).id if medium else False, **vals})

    def code(self, lead):
        return self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'lead_id': lead.id}).channel_id.code

    def test_website_form_becomes_web_form(self):
        self.assertEqual(self.code(self.lead('utm.utm_medium_website')), 'web_form')

    def test_names_do_not_matter(self):
        self.env.ref('clickerp_pi_inquiry.channel_web').name = 'Permintaan Situs'
        self.env['utm.mixin']._utm_ref('utm.utm_medium_website').name = 'Situs Kami'
        self.assertEqual(self.code(self.lead('utm.utm_medium_website')), 'web_form')

    def test_translated_names_do_not_matter(self):
        self.env['res.lang']._activate_lang('fr_FR')
        self.env.ref('clickerp_pi_inquiry.channel_web').with_context(lang='fr_FR').name = 'Formulaire'
        self.sales.lang = 'fr_FR'
        self.assertEqual(self.code(self.lead('utm.utm_medium_website')), 'web_form')

    def test_form_with_campaign_medium(self):
        if 'web_form_path' not in self.env['crm.lead']._fields:
            self.skipTest('butuh formulir situs')
        medium = self.env['utm.medium'].create({'name': 'cpc uji'})
        lead = self.lead(medium_id=medium.id)
        self.assertFalse(self.code(lead))
        lead.sudo().write({'web_form_path': '/contactus'})
        self.assertEqual(self.code(lead), 'web_form')

    def test_live_chat_is_not_a_form(self):
        source = self.env['utm.mixin']._utm_ref('utm.utm_source_livechat')
        self.assertFalse(self.code(self.lead('utm.utm_medium_website', source_id=source.id)))

    def test_other_media(self):
        self.assertEqual(self.code(self.lead('utm.utm_medium_email')), 'email')
        self.assertEqual(self.code(self.lead('utm.utm_medium_phone')), 'phone')
        self.assertFalse(self.code(self.lead('utm.utm_medium_direct')), 'yang tidak jelas tidak ditebak')
        own = self.env['pi.inquiry.channel'].create({'name': 'Pameran Uji', 'code': 'pameran_uji'})
        medium = self.env['utm.medium'].create({'name': 'Pameran Uji'})
        self.assertEqual(self.code(self.lead(medium_id=medium.id)), own.code)
