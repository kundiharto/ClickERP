import base64
import io

from PIL import Image

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

from ..lib.terbilang import terbilang


def png(color):
    out = io.BytesIO()
    Image.new('RGB', (400, 80), color).save(out, 'PNG')
    return base64.b64encode(out.getvalue()).decode()


class QuotationCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.env['res.lang']._activate_lang('id_ID')
        cls.company = cls.env.company
        Layout = cls.env['clickerp.quotation.layout']
        Layout.search([]).unlink()
        cls.layout = Layout.create({
            'company_id': cls.company.id, 'logo': png('red'), 'footer_logo': png('blue'), 'tagline': 'Slogan Uji Coba',
            'footer_name': 'PT Kaki Uji', 'footer_address': 'Jl. Contoh 1\nKota Contoh', 'default_note': '<p>Belum termasuk ongkos kirim</p>',
            'bank_heading': 'PT Kaki Uji:', 'bank_lines': 'Bank Contoh 000-111\n\nBank Uji 222-333', 'general_conditions': 'Ketentuan satu\nKetentuan dua',
            'remark_ids': [(0, 0, {'name': 'Payment Term', 'text': '50% di muka'})]})
        cls.sales = new_test_user(cls.env, 'quo_sales', groups='base.group_user,sales_team.group_sale_salesman_all_leads', name='Sales Uji')
        cls.other = new_test_user(cls.env, 'quo_other', groups='base.group_user,sales_team.group_sale_salesman', name='Sales Lain')
        cls.picker = new_test_user(cls.env, 'quo_picker', name='Admin Sales',
                                   groups='base.group_user,sales_team.group_sale_salesman_all_leads,clickerp_quotation.group_pick_salesperson')
        cls.manager = new_test_user(cls.env, 'quo_manager', groups='base.group_user,sales_team.group_sale_manager', name='Manajer Uji')
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Uji', 'is_company': True, 'street': 'Jl. Uji 2', 'user_id': cls.other.id, 'lang': 'id_ID'})
        cls.product = cls.env['product.product'].create({
            'name': 'Alat Ukur Uji', 'default_code': 'AUU-1', 'type': 'consu', 'is_storable': True, 'list_price': 1000000, 'taxes_id': [(5,)],
            'sale_delay': 60, 'quote_warranty_months': 12})

    def _order(self, user=None, **vals):
        env = self.env(user=user) if user else self.env
        return env['sale.order'].create({'partner_id': self.partner.id, 'company_id': self.company.id,
                                         'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 2})], **vals})

    def _html(self, order, report='sale.report_saleorder'):
        return self.env['ir.actions.report']._render_qweb_html(report, order.ids)[0].decode()


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestQuotation(QuotationCase):

    # ------------------------------------------------------------------ terbilang
    def test_01_terbilang(self):
        cases = {0: 'nol', 11: 'sebelas', 17: 'tujuh belas', 21: 'dua puluh satu', 100: 'seratus', 111: 'seratus sebelas', 1000: 'seribu',
                 1100: 'seribu seratus', 2012: 'dua ribu dua belas', 11000: 'sebelas ribu', 100000: 'seratus ribu', 1000000: 'satu juta',
                 1001000: 'satu juta seribu', 3000000000: 'tiga miliar'}
        for value, words in cases.items():
            self.assertEqual(terbilang(value), f'{words} rupiah')
        self.assertEqual(terbilang(12.5), 'dua belas rupiah lima puluh sen')
        self.assertEqual(terbilang(-5), 'minus lima rupiah')

    def test_02_terbilang_matches_library(self):
        try:
            from num2words import num2words
        except ImportError:
            self.skipTest('num2words tidak terpasang')
        for value in [*range(1, 2100), *range(9990, 1000000, 7919), 12345678, 987654321, 1000000001, 45600789012]:
            self.assertEqual(terbilang(value), f"{num2words(value, lang='id')} rupiah", value)

    # ------------------------------------------------------------------ hak memilih salesperson
    def test_10_ordinary_user_is_always_the_salesperson(self):
        self.assertEqual(self._order(self.sales).user_id, self.sales, 'sales pelanggan tidak boleh mengalahkan pembuatnya')
        self.assertEqual(self._order(self.sales, user_id=self.other.id).user_id, self.sales)
        ctx = self.env(user=self.sales, context={**self.env.context, 'default_user_id': self.other.id})
        self.assertEqual(ctx['sale.order'].create({'partner_id': self.partner.id}).user_id, self.sales)
        self.assertEqual(ctx['sale.order'].default_get(['user_id']).get('user_id'), self.sales.id)

    def test_11_ordinary_user_cannot_change_it(self):
        order = self._order(self.sales)
        with self.assertRaises(AccessError):
            order.write({'user_id': self.other.id})
        with self.assertRaises(AccessError):
            order.write({'user_id': False})
        order.write({'user_id': self.sales.id, 'client_order_ref': 'PO-1'})
        foreign = self._order(self.picker, user_id=self.other.id).with_user(self.sales)
        with self.assertRaises(AccessError):
            foreign.write({'user_id': self.sales.id})
        foreign.write({'client_order_ref': 'PO-2'})
        self.assertEqual(foreign.user_id, self.other)

    def test_the_person_is_named_even_at_another_address(self):
        """Orang yang alamatnya berbeda dari perusahaannya berjenis “alamat lain”, tetapi tetap orang yang dituju."""
        people = self.env['res.partner'].create([{'name': 'Bapak Tono Uji', 'parent_id': self.partner.id, 'street': 'Jl. Rumah 7'}, {'name': 'Gudang Kirim', 'parent_id': self.partner.id, 'type': 'delivery', 'street': 'Jl. Gudang 1'}])
        self.assertEqual(people[0].type, 'other')
        orders = self.env['sale.order'].create([{'partner_id': person.id} for person in people])
        self.assertEqual([order._quotation_data()['contact_name'] for order in orders], ['Bapak Tono Uji', ''])

    def test_12_changing_customer_keeps_salesperson(self):
        order = self._order(self.sales)
        order.partner_id = self.env['res.partner'].create({'name': 'Pelanggan Kedua', 'user_id': self.other.id})
        self.assertEqual(order.user_id, self.sales)

    def test_13_authorised_user_may_choose(self):
        order = self._order(self.picker, user_id=self.other.id)
        self.assertEqual((order.user_id, order.create_uid), (self.other, self.picker), 'pembuat asli tetap tercatat')
        order.write({'user_id': self.sales.id})
        self.assertEqual(order.user_id, self.sales)
        self.assertTrue(self.manager.has_group('clickerp_quotation.group_pick_salesperson'))
        self.assertFalse(self.sales.has_group('clickerp_quotation.group_pick_salesperson'))

    def test_14_form_locks_the_field(self):
        with Form(self.env['sale.order'].with_user(self.sales)) as form:
            form.partner_id = self.partner
            self.assertEqual(form.user_id, self.sales)
            with self.assertRaises(AssertionError):
                form.user_id = self.other
        with Form(self.env['sale.order'].with_user(self.picker)) as form:
            form.partner_id = self.partner
            form.user_id = self.other
        self.assertEqual(form.record.user_id, self.other)

    def test_15_system_process_is_not_limited(self):
        order = self.env['sale.order'].with_user(self.sales).sudo().create({'partner_id': self.partner.id, 'user_id': self.other.id})
        self.assertEqual(order.user_id, self.other)

    # ------------------------------------------------------------------ profil
    def test_20_identity_follows_salesperson(self):
        self.env['clickerp.sales.profile'].create({'user_id': self.other.id, 'display_as': 'Nama Cetak', 'email': 'lain@example.com',
                                                   'phone': '0800-111', 'website': 'https://lain.example.com'})
        order = self._order(self.picker, user_id=self.other.id)
        html = self._html(order)
        for text in ('Nama Cetak', 'lain@example.com', '0800-111', 'https://lain.example.com', 'Slogan Uji Coba'):
            self.assertIn(text, html)
        order.user_id = self.sales
        html = self._html(order)
        self.assertIn('Sales Uji', html)
        self.assertNotIn('Nama Cetak', html)
        self.assertIn('Slogan Uji Coba', html, 'kepala surat sama untuk semua orang')

    def test_21_profile_access(self):
        Profile = self.env['clickerp.sales.profile']
        theirs = Profile.create({'user_id': self.other.id})
        mine = Profile.with_user(self.sales)
        self.assertEqual(mine.browse(mine.action_open_mine()['res_id']).user_id, self.sales)
        self.assertEqual(mine.action_open_mine()['res_id'], mine.action_open_mine()['res_id'])
        self.assertEqual(mine.search([]).user_id, self.sales)
        with self.assertRaises(AccessError):
            theirs.with_user(self.sales).write({'phone': '1'})
        with self.assertRaises(AccessError):
            mine.create({'user_id': self.picker.id})
        with self.assertRaises(AccessError):
            mine.search([]).write({'user_id': self.picker.id})
        theirs.with_user(self.manager).write({'phone': '2'})

    # ------------------------------------------------------------------ pengaturan dan nomor
    def test_30_layout_only_for_manager(self):
        with self.assertRaises(AccessError):
            self.layout.with_user(self.sales).write({'tagline': 'x'})
        with self.assertRaises(AccessError):
            self.env['clickerp.quotation.layout'].with_user(self.sales).action_open_current()
        action = self.env['clickerp.quotation.layout'].with_user(self.manager).action_open_current()
        self.assertEqual(action['res_id'], self.layout.id)
        self.layout.with_user(self.manager).write({'number_format': 'A.{nomor}', 'next_number': 3, 'tagline': 'Baru'})

    def test_31_number_format(self):
        self.assertFalse(self._order(self.sales).name.startswith('Q.'))
        self.layout.write({'number_format': 'Q.{nomor}/UJI/{bulan}/{tahun}', 'next_number': 5664})
        self.assertEqual(self.layout.number_preview, f'Q.5664/UJI/{fields.Date.context_today(self.layout):%m/%Y}')
        expected = self.layout.number_preview
        self.assertEqual(self._order(self.sales).name, expected)
        self.assertEqual(self._order(self.sales).name, expected.replace('5664', '5665'))
        self.env.invalidate_all()
        self.assertEqual(self.layout.next_number, 5666)
        names = self.env['sale.order'].with_user(self.sales).create([{'partner_id': self.partner.id}, {'partner_id': self.partner.id}]).mapped('name')
        self.assertEqual(len(set(names)), 2)
        self.assertEqual(self._order(self.sales, name='MANUAL-1').name, 'MANUAL-1')
        self.layout.number_format = False
        self.assertFalse(self._order(self.sales).name.startswith('Q.'))

    def test_32_bad_formats_are_refused(self):
        for bad in ('QUO/{bulan}', '{nomor}{nomor}', '{nomor}/%(x)s', '{nomor}/{hari}'):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.layout.number_format = bad

    def test_33_one_layout_per_company(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception), self.cr.savepoint():
            self.env['clickerp.quotation.layout'].create({'company_id': self.company.id})

    def test_34_default_note(self):
        order = self._order(self.sales)
        self.assertIn('Belum termasuk ongkos kirim', order.note)
        order.note = '<p>Khusus pelanggan ini</p>'
        order.partner_id = self.env['res.partner'].create({'name': 'Pelanggan Ketiga'})
        self.assertIn('Khusus pelanggan ini', order.note)

    # ------------------------------------------------------------------ baris
    def test_40_stock_and_warranty(self):
        order = self._order(self.sales)
        line = order.order_line
        self.assertEqual((line.quote_stock_status, line.quote_warranty), ('Indent 60 hari', '12 bln'))
        self.env['stock.quant']._update_available_quantity(self.product, order.warehouse_id.lot_stock_id, 5)
        self.env.invalidate_all()
        line.product_uom_qty = 3
        self.assertEqual(line.quote_stock_status, 'Ready')
        line.product_uom_qty = 9
        self.assertEqual(line.quote_stock_status, 'Ready 5, sisanya Indent 60 hari')
        line.quote_stock_status = 'Ready 2 unit, sisanya indent'
        line.product_uom_qty = 10
        self.assertEqual(line.quote_stock_status, 'Ready 2 unit, sisanya indent', 'isian manual tidak ditimpa')

    # ------------------------------------------------------------------ surat
    def test_50_document_content(self):
        order = self._order(self.sales, date_order='2026-12-23 03:00:00')
        html = self._html(order)
        for text in ('Penawaran Harga', '23 Des 2026', 'AUU-1', 'Alat Ukur Uji', '1,000,000.00', '2,000,000.00', 'Payment Term', '50% di muka',
                     'Bank Contoh 000-111', 'Ketentuan dua', 'PT Kaki Uji', 'Kota Contoh', 'PT Pelanggan Uji', 'Indent 60 hari', '12 bln', 'Belum termasuk'):
            self.assertIn(text, html)
        self.assertNotIn('[AUU-1]', html)
        self.assertNotIn('Diskon %', html)
        if order.currency_id.name == 'IDR':
            self.assertIn('dua juta rupiah', html)
        order.order_line.discount = 10
        self.assertIn('Diskon %', self._html(order))

    def test_51_other_titles_and_empty_layout(self):
        order = self._order(self.sales)
        self.assertIn('Faktur Proforma', self._html(order, 'sale.report_saleorder_pro_forma'))
        self.assertIn('Penawaran Harga', self._html(order, 'sale.report_saleorder_raw'))
        order.sudo().action_confirm()
        self.assertIn('Pesanan Penjualan', self._html(order))
        self.layout.unlink()
        html = self._html(order)
        self.assertIn(self.company.name, html)
        for text in ('Informasi Rekening', 'Syarat dan Ketentuan'):
            self.assertNotIn(text, html)

    def test_52_sections_notes_and_service(self):
        service = self.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'list_price': 500, 'taxes_id': [(5,)]})
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [
            (0, 0, {'display_type': 'line_section', 'name': 'Bagian Satu', 'sequence': 1}),
            (0, 0, {'product_id': service.id, 'sequence': 2}),
            (0, 0, {'display_type': 'line_note', 'name': 'Catatan baris', 'sequence': 3})]})
        html = self._html(order)
        for text in ('Bagian Satu', 'Jasa Uji', 'Catatan baris'):
            self.assertIn(text, html)
        self.assertNotIn('Status Stok', html, 'kolom disembunyikan bila tidak ada isinya')
        self.assertFalse(order.order_line.filtered('product_id').quote_stock_status)

    def test_53_customer_text_is_escaped(self):
        self.partner.name = '<script>alert(1)</script>'
        self.product.name = '<b>tebal</b>'
        html = self._html(self._order(self.sales))
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertNotIn('<b>tebal</b>', html)

    def test_54_file_name_is_safe(self):
        report = self.env.ref('sale.action_report_saleorder')
        self.assertIn("replace('/', '_')", report.print_report_name)
