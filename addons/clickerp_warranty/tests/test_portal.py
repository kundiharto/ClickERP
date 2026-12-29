from odoo.exceptions import AccessError
from odoo.tests import HttpCase, new_test_user, tagged

from .common import WarrantyCommon

T = 'clickerp.helpdesk.ticket'


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestWarrantyPortal(WarrantyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.contact = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Budi Pemakai', 'parent_id': cls.customer.id, 'email': 'budi.pemakai@example.com'})
        cls.buyer = new_test_user(cls.env, 'pembeli_garansi', 'base.group_portal', partner_id=cls.contact.id, email='budi.pemakai@example.com')
        cls.team.write({'visibility': 'portal', 'use_website_form': True, 'sequence': -10})
        cls.policy.portal = True

    def open(self, url, **data):
        self.env.flush_all()
        self.authenticate('pembeli_garansi', 'pembeli_garansi')
        page = self.url_open(url, data={'csrf_token': self.csrf_token(), **data} if data else None)
        self.env.invalidate_all()
        return page

    def test_my_tools(self):
        self.card('KL-SAYA')
        self.card('KL-ORANG', partner=self.other)
        page = self.open('/my/units')
        self.assertEqual(page.status_code, 200)
        for text in ('KL-SAYA', 'Anemometer Garansi', 'sisa', 'Ajukan Keluhan', 'Dibeli'):
            self.assertIn(text, page.text)
        for secret in ('KL-ORANG', '5,000,000', '5.000.000'):
            self.assertNotIn(secret, page.text)
        self.assertNotIn('KL-SAYA', self.open('/my/units?q=tidakada').text)
        self.assertIn('/my/units', self.open('/my').text)

    def test_switched_off(self):
        """Bawaannya mati: tidak ada halaman, tidak ada keterangan garansi di tiket."""
        self.assertFalse(self.env['clickerp.warranty.policy'].new({}).portal)
        self.policy.portal = False
        self.card('KL-SAYA')
        ticket = self.ticket(serial='KL-SAYA', partner_id=self.contact.id)
        self.assertEqual(self.open('/my/units').status_code, 404)
        page = self.open('/my/tickets/%s' % ticket.id)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('Garansi', page.text.replace('Anemometer Garansi', ''))
        self.assertNotIn('Alat Saya', page.text)

    def test_complaint_carries_the_tool(self):
        unit, strange = self.card('KL-SAYA'), self.card('KL-ORANG', partner=self.other)
        self.assertIn('KL-SAYA', self.open(f'/my/units/{unit.id}/complaint').text)
        page = self.open(f'/my/units/{unit.id}/complaint/send', subject='Layar mati', description='Sejak kemarin')
        ticket = self.env[T].search([('name', '=', 'Layar mati')])
        self.assertEqual((ticket.partner_id, ticket.unit_id, ticket.serial, ticket.product_id, ticket.warranty_state), (self.contact, unit, 'KL-SAYA', self.device, 'valid'))
        self.assertIn('Masih berlaku sampai', page.text)
        self.open(f'/my/units/{unit.id}/complaint/send', subject='Layar mati', description='Diklik lagi')
        self.assertEqual(self.env[T].search_count([('name', '=', 'Layar mati')]), 1)
        self.assertEqual(self.open(f'/my/units/{strange.id}/complaint').status_code, 404)
        self.assertEqual(self.open(f'/my/units/{strange.id}/complaint/send', subject='x', description='y').status_code, 404)

    def test_tool_registered_by_hand(self):
        unit = self.Unit.create({'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'KL-LAMA-7', 'warranty_start': self.today, 'warranty_months': 6})
        self.open(f'/my/units/{unit.id}/complaint/send', subject='Alat lama', description='Mati')
        ticket = self.env[T].search([('name', '=', 'Alat lama')])
        self.assertEqual((ticket.unit_id, ticket.product_id, ticket.warranty_months, ticket.warranty_state), (unit, self.device, 6, 'valid'))

    def test_two_tools_two_tickets(self):
        loose = self.card(product=self.plain, qty=3)
        first = self.card('KL-SAYA')
        for unit in (first, loose):
            self.open(f'/my/units/{unit.id}/complaint/send', subject='Rusak', description='Tolong')
        tickets = self.env[T].search([('name', '=', 'Rusak'), ('partner_id', '=', self.contact.id)])
        self.assertEqual(tickets.unit_id, first | loose)

    def test_progress_without_the_inside_story(self):
        self.card('KL-SAYA')
        ticket = self.ticket(serial='KL-SAYA', partner_id=self.contact.id)
        ticket.message_post(body='Pelanggan ini cerewet', message_type='comment', subtype_xmlid='mail.mt_note')
        ticket.message_post(body='Kami terima keluhannya', message_type='comment', subtype_xmlid='mail.mt_comment')
        repair = self.ask_repair(ticket)
        page = self.open('/my/tickets/%s' % ticket.id).text
        self.assertIn('Permintaan perbaikan sudah kami terima, ditanggung garansi', page)
        self.assertIn('Kami terima keluhannya', page)
        self.assertNotIn('cerewet', page)
        self.refuse(ticket, note='Diduga dibanting')
        self.finish(repair)
        page = self.open('/my/tickets/%s' % ticket.id).text
        self.assertIn('Perbaikan selesai', page)
        self.assertIn('Keputusannya disampaikan oleh tim kami', page)
        for secret in ('Segel rusak', 'dibanting', 'Ditolak', repair.name):
            self.assertNotIn(secret, page)

    def test_someone_elses_serial_tells_nothing(self):
        self.card('KL-ORANG', partner=self.other)
        self.authenticate(None, None)
        self.assertIn('name="serial"', self.url_open(f'/helpdesk/{self.team.id}').text)
        answers = []
        for number, serial in enumerate(('KL-ORANG', 'TIDAK-ADA')):
            self.env.flush_all()
            page = self.url_open(f'/helpdesk/{self.team.id}/submit', data={'csrf_token': self.csrf_token(), 'customer_name': 'Budi', 'email': 'budi.pemakai@example.com', 'subject': f'Coba {number}', 'description': 'x', 'serial': serial})
            self.env.invalidate_all()
            ticket = self.env[T].search([('name', '=', f'Coba {number}')])
            self.assertEqual((ticket.serial, ticket.partner_id), (serial, self.contact))
            same = dict(same={'serial': 'NOMOR-LAIN'}, team=ticket.team_id, partner=self.contact, email=ticket.partner_email, subject=ticket.name, description='x')
            self.assertNotEqual(self.env[T]._clickerp_public_ticket(**same), ticket, 'alat lain, tiket lain')
            shown = self.open('/my/tickets/%s' % ticket.id).text
            self.assertIn('Sedang kami periksa', shown)
            answers.append([text.replace(ticket.code, 'X').replace(f'Coba {number}', 'X').replace(serial, 'X').replace(f'/tickets/{ticket.id}', 'X').split('csrf_token')[0] for text in (page.text, shown)])
            for name in ('serial_owner', 'asset_warning', 'product_id', 'warranty_note', 'order_name', 'history_note', 'unit_id', 'claim_result', 'return_steps', 'repair_summary'):
                if name in ticket._fields:
                    with self.assertRaises(AccessError, msg=name):
                        ticket.with_user(self.buyer).read([name])
            self.authenticate(None, None)
        self.assertEqual(answers[0], answers[1])
        self.assertIn('Lembah Sagu', self.env[T].search([('name', '=', 'Coba 0'), ('serial', '=', 'KL-ORANG')]).with_user(self.agent).asset_warning, 'agennya tetap diingatkan')

    def test_calibration_schedule(self):
        unit = self.card('KL-SAYA')
        self.assertNotIn('Kalibrasi berikutnya', self.open('/my/units').text)
        unit.own_months = 3
        self.assertIn('Sudah waktunya sejak', self.open('/my/units').text)
        unit.own_months = 24
        page = self.open('/my/units').text
        self.assertIn('Kalibrasi berikutnya', page)
        self.assertNotIn('Sudah waktunya', page)

    def test_public_form_without_a_serial(self):
        self.authenticate(None, None)
        self.env.flush_all()
        self.url_open(f'/helpdesk/{self.team.id}/submit', data={'csrf_token': self.csrf_token(), 'customer_name': 'Tamu', 'email': 'tamu.garansi@example.com', 'subject': 'Tanpa nomor', 'description': 'x', 'serial': ' '})
        self.env.invalidate_all()
        self.assertFalse(self.env[T].search([('name', '=', 'Tanpa nomor')]).serial)
