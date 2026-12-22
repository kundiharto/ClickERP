import base64

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative_inquiry')
class TestBridge(PiCommon):

    def make_inquiry(self, products, **vals):
        lines = [(0, 0, {'name': 'Butuh %s' % p.name, 'product_tmpl_id': p.id, 'qty': 3,
                         'requirement_ids': [(0, 0, {'name': 'Rentang', 'operator': '>=', 'value': '60', 'unit': 'm/s'})]}) for p in products]
        return self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'partner_id': self.partner.id, 'priority': '2', 'deadline': '2027-02-01',
            'purpose_text': 'Dipakai untuk pameran K3', 'line_ids': lines, **vals})

    def test_request_carries_products_customer_needs_deadline(self):
        a, b = self.make_product('Seri A Jembatan'), self.make_product('Seri B Jembatan')
        inquiry = self.make_inquiry(a | b, note='Mohon dibuatkan brosur')
        action = inquiry.with_user(self.sales).action_new_creative_request()
        request = self.env['pi.creative.request'].browse(action['res_id'])
        self.assertEqual(request.product_ids, a | b)
        self.assertEqual(request.inquiry_ids, inquiry)
        self.assertEqual(request.priority, '2')
        self.assertEqual(str(request.due_date), '2027-02-01')
        self.assertEqual(request.type, 'brochure_catalog')
        self.assertIn(self.partner.name, request.customer_names)
        brief = request.brief_id
        self.assertIn(self.partner.name, brief.audience)
        self.assertEqual(brief.key_message, 'Dipakai untuk pameran K3')
        self.assertIn('Rentang', brief.references)
        labels = {x.field_label: x for x in brief.autofill_ids}
        self.assertEqual(labels['Audiens'].source, 'lookup')
        self.assertEqual(inquiry.creative_request_count, 1)

    def test_attachments_come_along_without_reupload_or_duplicates(self):
        product = self.make_product('Produk Lampiran')
        inquiry = self.make_inquiry(product)
        self.env['ir.attachment'].create({'name': 'spek-pelanggan.pdf', 'res_model': 'pi.inquiry', 'res_id': inquiry.id,
                                          'raw': b'%PDF-1', 'mimetype': 'application/pdf'})
        first = inquiry.with_user(self.sales).action_new_creative_request()
        brief = self.env['pi.creative.request'].browse(first['res_id']).brief_id
        self.assertEqual(brief.source_asset_ids.mapped('name'), ['spek-pelanggan.pdf'])
        second = inquiry.with_user(self.sales).action_new_creative_request()
        brief2 = self.env['pi.creative.request'].browse(second['res_id']).brief_id
        self.assertEqual(brief2.source_asset_ids, brief.source_asset_ids, 'dokumen yang sama dipakai ulang, tidak digandakan')
        self.assertEqual(self.env['clickerp.documents.document'].search_count([('name', '=', 'spek-pelanggan.pdf')]), 1)

    def test_many_to_many_inquiries_and_requests(self):
        product = self.make_product('Produk Banyak')
        one, two = self.make_inquiry(product), self.make_inquiry(product)
        inquiry_ids = (one | two).ids
        request = self.env['pi.creative.request'].with_user(self.sales).create({
            'title': 'Gabungan', 'product_ids': [(6, 0, product.ids)], 'inquiry_ids': [(6, 0, inquiry_ids)]})
        self.env.invalidate_all()
        self.assertEqual(one.creative_request_ids, request)
        self.assertEqual(two.creative_request_ids, request)
        one.with_user(self.sales).action_new_creative_request()
        self.assertEqual(one.creative_request_count, 2)

    def test_needs_selected_product(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'Belum dicocokkan', 'qty': 1})]})
        with self.assertRaises(UserError):
            inquiry.with_user(self.sales).action_new_creative_request()
