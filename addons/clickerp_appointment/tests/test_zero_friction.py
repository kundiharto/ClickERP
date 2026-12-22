from datetime import datetime

from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appointment', 'zf1')
class TestBookingZeroFriction(TransactionCase):
    """Memilih kontak mengisi nama/email/telepon; jam selesai dari durasi jenis (ZF-027)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.type = cls.env['clickerp.appointment.type'].create({'name': 'Konsultasi ZF', 'duration': 1.5, 'tz': 'Asia/Jakarta', 'user_ids': [(6, 0, cls.env.user.ids)]})
        cls.partner = cls.env['res.partner'].create({'name': 'Bu Rina ZF', 'email': 'rina@example.com', 'phone': '0812000111'})

    def test_form_fills_from_contact_and_type(self):
        f = Form(self.env['clickerp.appointment.booking'])
        f.type_id = self.type
        f.partner_id = self.partner
        f.start = datetime(2035, 1, 1, 2, 0)
        self.assertEqual((f.name, f.email, f.phone), ('Bu Rina ZF', 'rina@example.com', '0812000111'))
        self.assertEqual(f.stop, datetime(2035, 1, 1, 3, 30))

    def test_typed_values_are_kept(self):
        f = Form(self.env['clickerp.appointment.booking'])
        f.type_id = self.type
        f.name = 'Pak Budi'
        f.partner_id = self.partner
        self.assertEqual(f.name, 'Pak Budi')
        f.start = datetime(2035, 1, 1, 2, 0)
        f.stop = datetime(2035, 1, 1, 5, 0)
        f.start = datetime(2035, 1, 2, 2, 0)
        self.assertEqual(f.stop, datetime(2035, 1, 2, 5, 0), 'lama janji yang diketik dipertahankan')

    def test_create_with_minimum_fields(self):
        b = self.env['clickerp.appointment.booking'].create({'type_id': self.type.id, 'partner_id': self.partner.id, 'start': datetime(2035, 1, 1, 2, 0)})
        self.assertEqual((b.name, b.email, b.stop), ('Bu Rina ZF', 'rina@example.com', datetime(2035, 1, 1, 3, 30)))
