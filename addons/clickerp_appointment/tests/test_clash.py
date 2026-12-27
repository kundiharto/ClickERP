from datetime import timedelta

from odoo import fields
from odoo.tests import Form, tagged

from .test_appointment import BOOK, Common


@tagged('post_install', '-at_install', 'clickerp_appointment')
class TestManualClash(Common):
    """Janji yang dibuat staf diperiksa seperti halaman tamu, tetapi tetap boleh dilanjutkan."""

    def _manual(self, hour, host=None, **vals):
        start = fields.Datetime.to_datetime(self._utc(self.monday, hour))
        return self.env[BOOK].create({'type_id': self.type.id, 'name': 'Tamu Manual', 'email': 'manual@example.com', 'start': start,
                                      'stop': start + timedelta(hours=1), 'user_id': (host or self.h1).id, **vals})

    def test_clash_names_the_appointment_and_free_times(self):
        self._manual(10, name='Bu Sinta')
        with Form(self.env[BOOK].with_user(self.h1)) as form:
            form.type_id, form.name, form.email, form.user_id = self.type, 'Pak Rudi', 'rudi@example.com', self.h1
            form.start = fields.Datetime.to_datetime(self._utc(self.monday, 10))
            self.assertIn('Bu Sinta', form.clash_text)
            free = form.free_text.splitlines()
            self.assertEqual(len(free), 3)
            self.assertTrue(any('09.00' in line for line in free) and any('11.00' in line for line in free))
            self.assertFalse(any('10.00–11.00' in line and self._day() in line for line in free))
        self.assertEqual(form.record.state, 'pending', 'tetap boleh disimpan')

    def _day(self):
        return f'{self.monday.day} '

    def test_free_time_and_cancelled_booking_do_not_warn(self):
        taken = self._manual(10)
        self.assertFalse(taken.clash_text, 'pemesanan tidak bentrok dengan dirinya sendiri')
        self.assertFalse(self._manual(11).clash_text)
        self.assertFalse(self._manual(10, host=self.h2).clash_text, 'tuan rumah lain')
        taken.state = 'cancelled'
        self.assertFalse(self._manual(10).clash_text)

    def test_confirmed_booking_ignores_its_own_event(self):
        booking = self._manual(9, partner_id=self.env['res.partner'].create({'name': 'Tamu', 'email': 'tamu@example.com'}).id)
        booking.action_confirm()
        self.assertTrue(booking.event_id)
        booking.invalidate_recordset(['clash_text'])
        self.assertFalse(booking.clash_text)

    def test_private_event_title_is_not_shown(self):
        start = fields.Datetime.to_datetime(self._utc(self.monday, 9))
        self.env['calendar.event'].create({'name': 'Periksa ke dokter', 'start': start, 'stop': start + timedelta(hours=1), 'user_id': self.h1.id,
                                           'partner_ids': [(6, 0, self.h1.partner_id.ids)], 'privacy': 'private', 'show_as': 'busy'})
        text = self._manual(9).with_user(self.h2).clash_text
        self.assertIn('acara pribadi', text)
        self.assertNotIn('dokter', text)

    def test_resource_capacity(self):
        room = self.env['clickerp.appointment.resource'].create({'name': 'Ruang Uji', 'capacity': 4})
        self.type.write({'book_on': 'resource', 'resource_ids': [(6, 0, room.ids)]})
        self._manual(9, name='Rombongan', user_id=False, resource_id=room.id, guests=3)
        self.assertFalse(self._manual(9, user_id=False, resource_id=room.id, guests=1).clash_text)
        full = self._manual(9, user_id=False, resource_id=room.id, guests=2)
        self.assertIn('Rombongan (3)', full.clash_text)
