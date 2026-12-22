"""ZF-014: data yang sudah ada di Lead/Inquiry tidak diketik ulang di Inquiry, penawaran, dan Discovery."""
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from . import test_inquiry


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestCarryOver(test_inquiry.PiCommon):


    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')

    customer_inquiry = test_inquiry.TestInquiry.customer_inquiry
    ready_product = test_inquiry.TestInquiry.ready_product

    def _attach(self, record, name='permintaan.txt'):
        return self.env['ir.attachment'].create({'name': name, 'raw': b'isi permintaan', 'res_model': record._name, 'res_id': record.id})

    def _attachments(self, record):
        return self.env['ir.attachment'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)])

    def _lead(self):
        medium = self.env['utm.medium'].create({'name': 'Pameran Uji'})
        self.env['pi.inquiry.channel'].create({'name': 'Pameran Uji', 'code': 'pameran_uji'})
        return self.env['crm.lead'].create({
            'name': 'Butuh alat ukur', 'partner_id': self.partner.id, 'email_from': 'beli@uji.co.id', 'phone': '+628111222333',
            'date_deadline': fields.Date.today() + timedelta(days=14), 'priority': '2', 'user_id': self.sales.id,
            'description': '<p>Perlu anemometer untuk proyek pelabuhan.</p>', 'medium_id': medium.id})

    def test_inquiry_from_lead_carries_header_and_attachments(self):
        lead = self._lead()
        self._attach(lead)
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'lead_id': lead.id})
        self.assertEqual(inquiry.partner_id, self.partner)
        self.assertEqual(inquiry.email_from, 'beli@uji.co.id')
        self.assertEqual(inquiry.phone, '+628111222333')
        self.assertEqual(inquiry.deadline, lead.date_deadline)
        self.assertEqual(inquiry.priority, '2')
        self.assertEqual(inquiry.owner_id, self.sales)
        self.assertIn('proyek pelabuhan', inquiry.note)
        self.assertEqual(inquiry.channel_id.code, 'pameran_uji')
        self.assertEqual(self._attachments(inquiry).mapped('name'), ['permintaan.txt'])

    def test_values_typed_by_user_are_not_overwritten(self):
        lead = self._lead()
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'lead_id': lead.id, 'note': 'catatan saya', 'priority': '0', 'email_from': 'lain@uji.co.id'})
        self.assertEqual((inquiry.note, inquiry.priority, inquiry.email_from), ('catatan saya', '0', 'lain@uji.co.id'))

    def test_new_inquiry_button_prefills_same_values(self):
        lead = self._lead()
        context = lead.with_user(self.sales).action_pi_new_inquiry()['context']
        self.assertIn('proyek pelabuhan', context['default_note'])
        self.assertEqual(context['default_deadline'], lead.date_deadline)
        self.assertEqual(context['default_owner_id'], self.sales.id)

    def _quoted_inquiry(self, product, **line_vals):
        inquiry = self.customer_inquiry(
            [{'name': 'Anemometer', 'qty': 2.0, 'product_tmpl_id': product.id, **line_vals}],
            budget=5000000.0, note='Kirim ke Surabaya', channel_ref='WA 0811')
        self._attach(inquiry, 'spek.pdf')
        inquiry.with_user(self.sales).action_quick_quote()
        return inquiry, inquiry.sale_order_ids

    def test_quotation_keeps_uom_and_carries_internal_info(self):
        product = self.ready_product()
        dozen = self.env.ref('uom.product_uom_dozen')
        inquiry, order = self._quoted_inquiry(product, uom_id=dozen.id, target_price=900.0, budget=2000.0, notes='Warna hitam')
        line = order.order_line
        unit_price = self.env['pi.commercial.service'].get_offer_version(product).sudo().selling_price
        self.assertEqual(line.product_uom_id, dozen)
        self.assertEqual(line.product_uom_qty, 2.0)
        self.assertAlmostEqual(line.price_unit, unit_price * 12, places=2)
        self.assertEqual(order.origin, inquiry.name)
        bodies = ' '.join(order.message_ids.mapped('body'))
        for expected in ('Kirim ke Surabaya', 'WA 0811', 'Warna hitam', 'Target harga', 'Anggaran'):
            self.assertIn(expected, bodies)
        # catatan internal tidak boleh tercetak di dokumen pelanggan
        self.assertNotIn('Surabaya', str(order.note or ''))
        self.assertEqual(self._attachments(order).mapped('name'), ['spek.pdf'])

    def test_incompatible_uom_is_reported_not_converted(self):
        product = self.ready_product()
        _inquiry, order = self._quoted_inquiry(product, uom_id=self.env.ref('uom.product_uom_kgm').id)
        self.assertEqual(order.order_line.product_uom_id, product.uom_id)
        self.assertIn('Satuan', ' '.join(order.message_ids.mapped('body')))

    def test_discovery_task_carries_uom_target_budget_notes_channel(self):
        inquiry = self.customer_inquiry([{
            'name': 'Alat langka', 'qty': 3.0, 'uom_id': self.env.ref('uom.product_uom_unit').id, 'target_price': 750.0,
            'budget': 3000.0, 'notes': 'Harus bersertifikat'}], channel_ref='Email: tender 12')
        line = inquiry.line_ids
        line.with_user(self.sales).action_request_discovery()
        text = str(line.discovery_task_id.description)
        for expected in (self.env.ref('uom.product_uom_unit').name, 'Target harga', 'Anggaran', 'Harus bersertifikat', 'Email: tender 12'):
            self.assertIn(expected, text)
