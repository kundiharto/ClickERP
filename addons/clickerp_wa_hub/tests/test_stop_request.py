"""Permintaan berhenti yang didengar sales dicatat dari kontaknya. Mencabutnya tetap hak pengelola WhatsApp."""
from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestStopRequest(WaCase):

    def setUp(self):
        super().setUp()
        self.Preference = self.env['clickerp.wa.contact.preference']
        self.contact = self.env['res.partner'].create({'name': 'Toko Minta Berhenti', 'phone': '0813-1111-2222'})

    def preference(self):
        return self.Preference.search([('phone_e164', '=', '+6281311112222')])

    def test_sales_records_it_from_the_contact(self):
        contact = self.contact.with_user(self.sales_a)
        self.assertEqual((contact.wa_stop_state, contact.wa_stop_note), ('open', False))
        contact.action_wa_stop()
        rec = self.preference()
        self.assertEqual((rec.marketing_opt_out, rec.transactional_opt_out, rec.opt_out_source, rec.opt_out_user_id), (True, False, 'staff', self.sales_a))
        self.assertTrue(rec.opt_out_at)
        self.assertEqual(rec._blocks('marketing'), 'marketing_opt_out')
        self.assertFalse(rec._blocks('transactional'), 'faktur dan pesan pesanan tetap boleh')
        self.assertEqual(contact.wa_stop_state, 'marketing')
        self.assertIn('oleh Rina Sales', contact.wa_stop_note)
        note = self.contact.message_ids[0]
        self.assertEqual(note.author_id, self.sales_a.partner_id)
        self.assertIn('berhenti', note.body.lower())
        self.assertIn(self.sales_a.partner_id, rec.message_ids.author_id)

    def test_sales_cannot_take_it_back(self):
        self.contact.with_user(self.sales_a).action_wa_stop()
        rec = self.preference()
        for act in (lambda: rec.with_user(self.sales_a).write({'marketing_opt_out': False}), lambda: rec.with_user(self.sales_a).unlink(),
                    lambda: self.Preference.with_user(self.sales_a).create({'phone_e164': '081399998888'})):
            with self.assertRaises(AccessError):
                act()
        rec.with_user(self.wa_admin).marketing_opt_out = False
        self.assertEqual((rec.opt_out_user_id, self.contact.wa_stop_state), (self.wa_admin, 'open'), 'pencabutnya juga tercatat')

    def test_second_click_changes_nothing(self):
        self.contact.with_user(self.sales_a).action_wa_stop()
        first, count = self.preference().opt_out_at, len(self.contact.message_ids)
        self.contact.with_user(self.sales_b).action_wa_stop()
        self.assertEqual((self.preference().opt_out_at, self.preference().opt_out_user_id, len(self.contact.message_ids)), (first, self.sales_a, count))

    def test_a_stronger_ban_is_kept(self):
        self.Preference._get('+6281311112222', create=True).transactional_opt_out = True
        contact = self.contact.with_user(self.sales_a)
        self.assertEqual(contact.wa_stop_state, 'all')
        contact.action_wa_stop()
        self.assertEqual((self.preference().transactional_opt_out, contact.wa_stop_state), (True, 'all'))

    def test_note_tells_where_it_came_from(self):
        with self.later(hours=1) as moment:
            self.Preference._get('+6281311112222', create=True)._apply_opt_out({'marketing_opt_out': True}, moment)
        self.assertIn('lewat OmniCRM', self.contact.wa_stop_note)
        self.assertFalse(self.preference().opt_out_user_id)

    def test_only_people_who_may_read_the_contact(self):
        portal = new_test_user(self.env, 'wa_portal', 'base.group_portal')
        with self.assertRaises(AccessError):
            portal.partner_id.sudo().phone = '081355556666'
            portal.partner_id.with_user(portal).action_wa_stop()
        hidden = self.env['res.partner'].create({'name': 'Kontak Perusahaan Lain', 'phone': '081377778888', 'company_id': self.env['res.company'].create({'name': 'Cabang Uji'}).id})
        with self.assertRaises(AccessError):
            hidden.with_user(self.sales_a).action_wa_stop()
        self.assertFalse(self.Preference.search([('phone_e164', 'in', ('+6281377778888', '+6281355556666'))]))

    def test_contact_without_a_usable_number(self):
        self.contact.phone = False
        self.assertFalse(self.contact.wa_stop_state)
        with self.assertRaisesRegex(UserError, 'nomor'):
            self.contact.with_user(self.sales_a).action_wa_stop()

    def test_shared_number_and_omnicrm(self):
        """Larangan melekat pada nomornya, jadi kontak lain bernomor sama ikut tertanda. Kabar dari OmniCRM tidak mencabutnya."""
        twin = self.env['res.partner'].create({'name': 'Pemilik Toko', 'phone': '+62 813 1111 2222'})
        self.contact.with_user(self.sales_a).action_wa_stop()
        self.assertEqual(twin.wa_stop_state, 'marketing')
        with self.later(hours=1) as moment:
            self.preference()._apply_opt_out({'marketing_opt_out': False}, moment)
        self.assertTrue(self.preference().marketing_opt_out)

    def test_button_on_the_contact_form(self):
        arch = etree.fromstring(self.env['res.partner'].with_user(self.sales_a).get_view(self.env.ref('base.view_partner_form').id, 'form')['arch'])
        [button] = arch.xpath("//button[@name='action_wa_stop']")
        self.assertEqual(button.get('string'), 'Catat Permintaan Berhenti')
        self.assertTrue(button.get('confirm'))
        self.assertIn("wa_stop_state != 'open'", button.getparent().get('invisible'))
        self.assertFalse(button.xpath("ancestor::div[@name='button_box']"), 'di deretan atas, kalimatnya menimpa penomoran halaman')
