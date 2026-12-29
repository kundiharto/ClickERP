from datetime import date, datetime
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import Form, tagged

from ..models.warranty import warranty_months
from .common import AssetCommon


@tagged('post_install', '-at_install')
class TestTicketAsset(AssetCommon):

    def test_period_text(self):
        for text, months in (('12 bln', 12), ('1 tahun', 12), ('2 thn servis', 24), ('18 bulan', 18), ('24 months', 24), ('Lifetime', 0), ('', 0), (None, 0)):
            self.assertEqual(warranty_months(text), months, text)

    def test_serial_fills_everything_without_prices(self):
        order, picking = self.deliver(self.customer, self.device, 'SN-7001', date=datetime(2026, 3, 9, 18, 30))   # 10 Maret WIB
        ticket = self.ticket(serial=' sn-7001 ')
        self.assertEqual((ticket.partner_id, ticket.product_id, ticket.order_name, ticket.delivery_name),
                         (self.customer, self.device, order.name, picking.name))
        self.assertEqual((ticket.delivered_on, ticket.warranty_months, ticket.warranty_end), (date(2026, 3, 10), 12, date(2027, 3, 10)))
        self.assertIn(order.name, ticket.warranty_note)
        self.assertFalse(ticket.asset_warning)
        with self.assertRaises(AccessError):   # agen tetap tidak bisa membuka pesanannya
            order.with_user(self.agent).check_access('read')
        shown = ' '.join(str(v) for v in ticket.read()[0].values())
        self.assertNotIn('5000000', shown)

    def test_warranty_boundary(self):
        self.deliver(self.customer, self.device, 'SN-7002', date=datetime(2025, 5, 20, 3))
        for created, state in ((datetime(2026, 5, 20, 16, 59), 'valid'), (datetime(2026, 5, 20, 17, 1), 'expired')):   # 23.59 dan 00.01 WIB
            with patch.object(self.env.cr, 'now', lambda now=created: now):
                ticket = self.ticket(serial='SN-7002')
            self.env.cr.execute('UPDATE clickerp_helpdesk_ticket SET create_date=%s WHERE id=%s', (created, ticket.id))
            ticket.invalidate_recordset(['create_date'])
            ticket.with_context(tz='Asia/Jakarta')._compute_warranty()
            self.assertEqual(ticket.warranty_state, state, created)

    # ------------------------------------------------------------------ tanggal mulai garansi
    def back_and_forth(self, picking, sent_again):
        """Alat kembali untuk diservis, lalu dikirim lagi lewat retur atas returnya."""
        back = picking._create_return()
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        back.move_ids.picked = True
        back.button_validate()
        back.move_ids.move_line_ids.date = datetime(2026, 8, 1, 3)
        again = back._create_return()
        again.move_ids.product_uom_qty = 1
        again.action_confirm()
        again.action_assign()
        again.move_ids.picked = True
        again.button_validate()
        again.move_ids.move_line_ids.date = sent_again
        self.assertEqual((back.state, again.state), ('done', 'done'))
        return again

    def test_service_does_not_renew_the_warranty(self):
        order, picking = self.deliver(self.customer, self.device, 'SN-7010', date=datetime(2026, 1, 10, 3))
        again = self.back_and_forth(picking, datetime(2026, 9, 1, 3))
        ticket = self.ticket(serial='SN-7010')
        self.assertEqual((ticket.delivered_on, ticket.delivery_name), (date(2026, 9, 1), again.name), 'kiriman terakhirnya tetap terbaca')
        self.assertEqual((ticket.warranty_start, ticket.warranty_end, ticket.order_name), (date(2026, 1, 10), date(2027, 1, 10), order.name))
        self.assertIn(picking.name, ticket.warranty_note)

    def test_goods_without_a_serial_number_keep_their_start_too(self):
        _order, picking = self.deliver(self.customer, self.plain, date=datetime(2026, 1, 10, 3))
        again = self.back_and_forth(picking, datetime(2026, 9, 1, 3))
        self.assertEqual(again.move_ids.move_line_ids._warranty_start()[0], date(2026, 1, 10))

    def test_sold_to_someone_else_starts_again(self):
        _order, picking = self.deliver(self.customer, self.device, 'SN-7011', date=datetime(2026, 1, 10, 3))
        lot = picking.move_ids.move_line_ids.lot_id
        back = picking._create_return()
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        back.move_ids.picked = True
        back.button_validate()
        order = self.env['sale.order'].create({'partner_id': self.other.id, 'order_line': [(0, 0, {'product_id': self.device.id, 'product_uom_qty': 1, 'price_unit': 1, 'quote_warranty': '6 bln'})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.move_line_ids.lot_id = lot
        order.picking_ids.move_ids.picked = True
        order.picking_ids.button_validate()
        order.picking_ids.move_ids.move_line_ids.date = datetime(2026, 11, 5, 3)
        ticket = self.ticket(serial='SN-7011')
        self.assertEqual((ticket.partner_id, ticket.warranty_start, ticket.warranty_months), (self.other, date(2026, 11, 5), 6))

    def test_corrected_date_becomes_the_start(self):
        self.deliver(self.customer, self.device, 'SN-7012', date=datetime(2026, 1, 10, 3))
        ticket = self.ticket(serial='SN-7012')
        ticket.delivered_on = date(2026, 2, 1)
        self.assertEqual((ticket.warranty_start, ticket.warranty_end), (date(2026, 2, 1), date(2027, 2, 1)))
        ticket.warranty_start = date(2026, 3, 1)
        self.assertEqual(ticket.warranty_end, date(2027, 3, 1))
        self.assertIn('isian manual', ticket.warranty_note)

    def test_starts_at_the_handover_when_chosen(self):
        if 'install_project_id' not in self.env['sale.order']._fields:
            self.skipTest('modul proyek instalasi tidak terpasang')
        order, _picking = self.deliver(self.customer, self.device, 'SN-7013', date=datetime(2026, 1, 10, 3))
        project = self.env['project.project'].create({'name': 'Instalasi Garansi', 'install_handover_date': datetime(2026, 2, 20, 3)})
        order.sudo().install_project_id = project
        self.assertEqual(self.ticket(serial='SN-7013').warranty_start, date(2026, 1, 10), 'bawaannya tanggal kirim')
        self.env.company.clickerp_warranty_from = 'handover'
        self.assertEqual(self.ticket(serial='SN-7013').warranty_start, date(2026, 2, 20))

    def test_other_customers_serial_warns(self):
        self.deliver(self.other, self.device, 'SN-7003')
        ticket = self.ticket(partner_id=self.customer.id, serial='SN-7003')
        self.assertEqual(ticket.partner_id, self.customer, 'pelanggan pilihan agen tidak ditimpa')
        self.assertIn('CV Lembah Sagu', ticket.asset_warning)
        self.assertIn('tidak ditemukan', self.ticket(partner_id=self.customer.id, serial='SN-9999').asset_warning)

    def test_returned_serial_warns(self):
        _order, picking = self.deliver(self.customer, self.device, 'SN-7004')
        back = picking._create_return()
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        back.move_ids.picked = True
        back.button_validate()
        self.assertEqual(back.state, 'done')
        self.assertIn('diretur', self.ticket(serial='SN-7004').asset_warning)

    def test_pick_from_deliveries(self):
        self.deliver(self.customer, self.plain, warranty='6 bln', qty=3)
        self.deliver(self.customer, self.device, 'SN-7005')
        self.deliver(self.other, self.plain)
        ticket = self.ticket(partner_id=self.customer.id)
        self.assertFalse(ticket.product_id)
        wizard = self.env['clickerp.helpdesk.delivered'].with_user(self.agent).browse(ticket.action_pick_delivered()['res_id'])
        self.assertEqual(wizard.line_ids.product_id, self.plain | self.device)
        self.assertEqual(len(wizard.line_ids), 2, 'barang pelanggan lain tidak ikut')
        wizard.keyword = 'baterai'
        wizard.action_search()
        wizard.line_ids.action_choose()
        self.assertEqual((ticket.product_id, ticket.warranty_months, ticket.serial), (self.plain, 6, False))

    def test_manual_correction_is_kept_and_logged(self):
        self.deliver(self.customer, self.device, 'SN-7006', warranty='')
        ticket = self.ticket(serial='SN-7006')
        self.assertEqual(ticket.warranty_state, 'unknown')
        self.assertIn('tidak tercatat', ticket.warranty_note)
        self.device.product_tmpl_id.quote_warranty_months = 0
        self.env.cr.flush()
        ticket.warranty_months = 24
        self.assertEqual(ticket.warranty_state, 'valid')
        self.assertIn('diisi manual', ticket.warranty_note)
        self.env.cr.flush()
        self.assertTrue(ticket.sudo().message_ids.filtered(lambda m: m.message_type == 'tracking'))
        ticket.name = 'Judul baru'
        self.assertEqual(ticket.warranty_months, 24)

    def test_changing_product_drops_the_serial(self):
        self.deliver(self.customer, self.device, 'SN-7007')
        ticket = self.ticket(serial='SN-7007')
        ticket.product_id = self.plain
        self.assertEqual((ticket.product_id, ticket.serial, ticket.order_name, ticket.delivered_on), (self.plain, False, False, False))

    def test_serial_in_the_text(self):
        self.deliver(self.customer, self.device, 'SN-7008')
        self.deliver(self.other, self.device, 'SN-7009')
        self.assertEqual(self.ticket(partner_id=self.customer.id, description='<p>Unit SN-7008, mati total.</p>').serial, 'SN-7008')
        self.assertFalse(self.ticket(partner_id=self.customer.id, description='<p>Unit SN-7009 mati.</p>').serial, 'milik pelanggan lain')

    def test_form_as_agent(self):
        self.deliver(self.customer, self.device, 'SN-7010')
        with Form(self.env['clickerp.helpdesk.ticket'].with_user(self.agent)) as form:
            form.name = 'Layar mati'
            form.team_id = self.team
            form.serial = 'SN-7010'
            self.assertEqual(form.partner_id, self.customer)
            self.assertEqual(form.product_id, self.device)
        self.assertEqual(form.record.warranty_state, 'valid')
        with Form(self.env['clickerp.helpdesk.ticket'].with_user(self.agent)) as form:   # tetap boleh dibuat tanpa barang
            form.name = 'Pertanyaan umum'
            form.team_id = self.team
        self.assertFalse(form.record.product_id)
