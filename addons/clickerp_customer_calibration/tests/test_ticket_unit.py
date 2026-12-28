from datetime import date

from odoo.tests import tagged

from .common import UnitCommon


@tagged('post_install', '-at_install', 'clickerp_customer_calibration')
class TestTicketUnit(UnitCommon):
    """Nomor seri di tiket juga dicari di Alat Pelanggan, bukan hanya di pengiriman bernomor."""

    def test_serial_typed_on_an_old_delivery(self):
        unit = self.sold(self.bulk, qty=1)
        unit.with_user(self.sales).serial = 'LAMA-1'
        ticket = self.ticket(serial=' lama-1 ')
        self.assertEqual((ticket.partner_id, ticket.product_id, ticket.delivery_name), (self.customer, self.bulk, unit.picking_name))
        self.assertEqual(ticket.warranty_state, 'valid' if ticket.warranty_end >= date.today() else 'expired')
        self.assertFalse(ticket.asset_warning)

    def test_unit_registered_by_hand(self):
        self.Unit.create({'partner_id': self.customer.id, 'product_id': self.bulk.id, 'serial': 'TANGAN-1', 'delivered_on': date(2025, 3, 1)})
        ticket = self.ticket(serial='TANGAN-1')
        self.assertEqual((ticket.partner_id, ticket.product_id, ticket.delivered_on), (self.customer, self.bulk, date(2025, 3, 1)))
        self.assertFalse(ticket.asset_warning)

    def test_unit_of_someone_else_warns(self):
        self.Unit.create({'partner_id': self.other.id, 'product_id': self.bulk.id, 'serial': 'TANGAN-2'})
        ticket = self.ticket(partner_id=self.customer.id, serial='TANGAN-2')
        self.assertEqual(ticket.partner_id, self.customer)
        self.assertIn(self.other.name, ticket.asset_warning)

    def test_same_number_twice_is_not_guessed(self):
        self.Unit.create([{'partner_id': self.customer.id, 'product_id': p.id, 'serial': 'KEMBAR'} for p in self.bulk | self.device])
        ticket = self.ticket(serial='KEMBAR')
        self.assertFalse(ticket.product_id)
        self.assertIn('tidak ditemukan', ticket.asset_warning)

    def test_correcting_the_number_replaces_the_unit(self):
        self.device.product_tmpl_id.quote_warranty_months = 24
        self.Unit.create([{'partner_id': self.customer.id, 'product_id': self.bulk.id, 'serial': 'SALAH-1', 'delivered_on': date(2025, 3, 1)},
                          {'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'BENAR-1', 'delivered_on': date(2026, 2, 1)}])
        ticket = self.ticket(serial='SALAH-1')
        ticket.serial = 'BENAR-1'
        self.assertEqual((ticket.product_id, ticket.delivered_on, ticket.warranty_months), (self.device, date(2026, 2, 1), 24))
        ticket.write({'serial': 'SALAH-1', 'delivered_on': date(2025, 4, 1)})
        self.assertEqual((ticket.product_id, ticket.delivered_on), (self.bulk, date(2025, 4, 1)), 'koreksi tangan pada simpanan yang sama tetap menang')
