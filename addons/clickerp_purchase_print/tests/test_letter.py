from datetime import datetime

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_purchase_print')
class TestPurchaseLetter(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('id_ID')
        cls.buyer = new_test_user(cls.env, 'cetak_pembeli', 'base.group_user,purchase.group_purchase_user', name='Pembeli Cetak', email='cetak_pembeli@example.com')
        cls.chief = new_test_user(cls.env, 'cetak_manajer', 'base.group_user,purchase.group_purchase_manager', name='Manajer Cetak')
        cls.vendor = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'PT Pemasok Cetak', 'is_company': True, 'lang': 'id_ID', 'street': 'Jl. Uji 1', 'city': 'Tegal'})
        cls.product = cls.env['product.product'].create({'name': 'Sensor Cetak', 'type': 'consu', 'supplier_taxes_id': [Command.clear()], 'seller_ids': [
            Command.create({'partner_id': cls.vendor.id, 'price': 1250000, 'product_code': 'VND-77'})]})
        Layout = cls.env['clickerp.purchase.layout']
        Layout.search([('company_id', '=', cls.env.company.id)]).unlink()
        cls.layout = Layout.create({'company_id': cls.env.company.id, 'conditions': 'Barang harus baru.\nBergaransi resmi.', 'conditions_en': 'Goods must be new.'})

    def order(self, **vals):
        order = self.env['purchase.order'].with_user(self.buyer).with_context(skip_duplicate_check=True).create({
            'partner_id': self.vendor.id, 'user_id': self.buyer.id, 'currency_id': self.env.ref('base.IDR').id, 'order_line': [
                Command.create({'product_id': self.product.id, 'product_qty': 2, 'price_unit': 1250000, 'date_planned': datetime(2027, 1, 20, 5), 'tax_ids': [Command.clear()]})], **vals})
        return order.sudo()

    def html(self, order, report='purchase.report_purchaseorder'):
        self.env.ref('base.IDR').active = True
        self.env.company.display_invoice_amount_total_words = True
        return self.env['ir.actions.report']._render_qweb_html(report, order.ids)[0].decode()

    def test_01_order(self):
        order = self.order()
        order.write({'state': 'purchase', 'date_approve': datetime(2026, 12, 29, 3)})
        html = self.html(order)
        for text in ('Order Pembelian', 'PT Pemasok Cetak', 'Jl. Uji 1', 'Sensor Cetak', '1,250,000.00', '2,500,000.00', 'VND-77', 'Barang harus baru.', 'Bergaransi resmi.', 'Pembeli Cetak',
                     'Disetujui oleh', 'Dikonfirmasi pemasok', 'Terbilang', 'dua juta lima ratus ribu rupiah', order.name):
            self.assertIn(text, html)

    def test_02_quotation_request_has_no_prices(self):
        html = self.html(self.order(), 'purchase.report_purchasequotation')
        self.assertIn('Permintaan Penawaran', html)
        for text in ('1,250,000', '2,500,000', 'Barang harus baru.', 'Disetujui oleh'):
            self.assertNotIn(text, html)

    def test_03_draft_is_marked(self):
        self.assertIn('Rancangan', self.html(self.order()))

    def test_04_language(self):
        order = self.order()
        order.state = 'purchase'
        self.vendor.lang = 'en_US'
        html = self.html(order)
        self.assertIn('Goods must be new.', html)
        self.assertIn('Unit Price', html)
        self.assertNotIn('Terbilang', html)
        self.layout.language = 'id'
        self.assertIn('Harga Satuan', self.html(order))

    def test_05_approver_name(self):
        order = self.order()
        order.state = 'purchase'
        self.assertEqual(order._letter_data()['signs'][1][1], '')
        self.layout.approver_name = 'Direktur Cetak'
        self.assertEqual(order._letter_data()['signs'][1][1], 'Direktur Cetak')
        self.layout.write({'sign_buyer': False, 'sign_approver': False, 'sign_vendor': False})
        self.assertNotIn('Disetujui oleh', self.html(order))

    def test_06_works_without_any_setting(self):
        self.layout.unlink()
        self.assertIn('Sensor Cetak', self.html(self.order()))

    def test_08_name_stays_when_the_product_has_a_purchase_text(self):
        self.product.description_purchase = 'Kalibrasi pabrik'
        order = self.order()
        order.state = 'purchase'
        self.assertEqual(order.order_line.name, 'Kalibrasi pabrik')
        html = self.html(order)
        self.assertIn('Sensor Cetak', html)
        self.assertIn('Kalibrasi pabrik', html)

    def test_09_small_unit_prices_are_not_cut(self):
        order = self.order(currency_id=self.env.ref('base.USD').id)
        order.order_line.write({'product_qty': 10000, 'price_unit': 0.0125})
        order.state = 'purchase'
        html = self.html(order)
        self.assertIn('0.0125', html)
        self.assertIn('125.00', html)

    def test_10_vendor_code_of_the_right_variant(self):
        size = self.env['product.attribute'].create({'name': 'Arus Cetak', 'value_ids': [Command.create({'name': '5A'}), Command.create({'name': '10A'})]})
        template = self.env['product.template'].create({'name': 'MCB Cetak', 'type': 'consu', 'attribute_line_ids': [Command.create({'attribute_id': size.id, 'value_ids': [Command.set(size.value_ids.ids)]})]})
        first, second = template.product_variant_ids
        template.seller_ids = [Command.create({'partner_id': self.vendor.id, 'product_id': p.id, 'product_code': code, 'price': 1}) for p, code in ((first, 'V-5'), (second, 'V-10'))]
        order = self.order()
        order.order_line.product_id = second
        row = order._letter_data()['lines'][0]
        self.assertIn('V-10', row['code'] + row['text'])
        self.assertNotIn('V-5', row['code'] + row['text'])

    def test_07_only_the_manager_changes_it(self):
        with self.assertRaises(AccessError):
            self.env['clickerp.purchase.layout'].with_user(self.buyer).action_open_current()
        with self.assertRaises(AccessError):
            self.layout.with_user(self.buyer).write({'conditions': 'x'})
        action = self.env['clickerp.purchase.layout'].with_user(self.chief).action_open_current()
        with Form(self.layout.with_user(self.chief)) as form:
            form.conditions = 'Syarat baru.'
        self.assertEqual((action['res_id'], self.layout.conditions), (self.layout.id, 'Syarat baru.'))
