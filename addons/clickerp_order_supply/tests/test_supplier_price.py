import base64

from odoo.exceptions import AccessError
from odoo.tests import Form, tagged
from odoo.tools import BinaryBytes

from .common import SupplyCase

PIXEL = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplierPrice(SupplyCase):
    """Satu baris harga pemasok memuat dasar pembeliannya: ongkir, asal, garansi, dan buktinya."""

    def setUp(self):
        super().setUp()
        self.price = self.cable.seller_ids[:1]
        self.euro = self.env.ref('base.EUR')
        self.euro.active = True

    def test_validity_is_readable_at_a_glance(self):
        for start, end, state in ((False, False, 'open'), (1, 60, 'later'), (-5, 60, 'valid'), (-5, 10, 'soon'), (-60, -1, 'past'), (-60, 0, 'soon')):
            self.price.write({'date_start': start is not False and self.day(start), 'date_end': end is not False and self.day(end)})
            self.assertEqual(self.price.price_state, state, (start, end))

    def test_shipping_has_its_own_currency(self):
        self.price.currency_id = self.euro
        self.assertEqual(self.price.ship_currency_id, self.euro, 'mengikuti harganya selama ongkirnya belum diisi')
        self.price.write({'ship_cost': 50000, 'ship_currency_id': self.company.currency_id.id})
        self.price.currency_id = self.env.ref('base.USD')
        self.assertEqual(self.price.ship_currency_id, self.company.currency_id, 'ongkir rupiah tetap rupiah')

    def test_warranty_in_one_line(self):
        self.price.write({'service_period': 12, 'replace_period': 7, 'replace_unit': 'days'})
        self.assertEqual(self.price.warranty_label, 'servis 12 bulan, ganti 7 hari')
        self.price.write({'service_period': 0, 'replace_period': 0})
        self.assertFalse(self.price.warranty_label)

    def test_the_buyer_fills_everything_from_the_form(self):
        with Form(self.price.with_user(self.supply)) as form:
            form.ship_cost = 150
            form.ship_by_id = self.env['clickerp.expedition'].create({'name': 'Kurir Uji Pemasok'})
            form.service_period = 12
        self.price.with_user(self.supply).write({'origin_street': 'Jalan Uji 1', 'origin_country_id': self.env.ref('base.cn').id})
        self.price.with_user(self.supply).evidence_ids = [(0, 0, {'name': 'daftar.png', 'mimetype': 'image/png', 'file': BinaryBytes(PIXEL, 'daftar.png')})]
        self.assertEqual((self.price.ship_cost, self.price.ship_by_id.name, self.price.evidence_count), (150, 'Kurir Uji Pemasok', 1))

    def test_proof_shows_the_price_so_sales_cannot_open_it(self):
        self.price.evidence_ids = [(0, 0, {'name': 'daftar.png', 'mimetype': 'image/png', 'file': BinaryBytes(PIXEL, 'daftar.png')})]
        proof = self.price.evidence_ids
        mine = self.price.with_user(self.sales)
        self.assertEqual(mine.evidence_count, 1, 'adanya bukti boleh diketahui')
        for look in (lambda: mine.evidence_ids, lambda: mine.ship_cost, lambda: mine.buy_note, lambda: proof.with_user(self.sales).file,
                     lambda: self.env['ir.attachment'].sudo().search([('res_model', '=', proof._name), ('res_id', '=', proof.id), ('res_field', '=', 'file')]).with_user(self.sales).raw):
            with self.assertRaises(AccessError):
                look()

    def test_what_was_bought_before(self):
        order = self.buy({self.cable: 3})
        self.buy({self.cable: 9}, confirm=False)
        self.price.invalidate_recordset()
        self.assertEqual(self.price.with_user(self.supply).order_line_ids, order.order_line, 'hanya yang jadi dibeli')

    def test_quotation_brings_its_warranty_and_proof(self):
        quotation = self.env['pi.supplier.quotation'].create({'partner_id': self.vendor.id, 'valid_until_date': self.day(60), 'currency_id': self.company.currency_id.id,
                                                             'line_ids': [(0, 0, {'product_tmpl_id': self.cable.product_tmpl_id.id, 'unit_price': 21000, 'warranty_months': 24})]})
        self.env['ir.attachment'].create({'name': 'penawaran.pdf', 'res_model': quotation._name, 'res_id': quotation.id, 'raw': b'%PDF-1.4'})
        quotation.action_verify()
        price = quotation.line_ids.supplierinfo_id
        self.assertEqual((price.warranty_label, price.evidence_count, price.action_open_quotation()['res_id']), ('servis 24 bulan', 1, quotation.id))
        price.with_user(self.supply).ship_cost = 15000      # yang tidak ada di kutipannya tetap bisa dilengkapi

    def test_the_list_opens_the_details(self):
        view = self.env['product.supplierinfo'].with_user(self.supply).with_context(list_view_ref='purchase.product_supplierinfo_tree_view2').get_view(view_type='list')['arch']
        self.assertNotIn('editable', view)
        for name in ('ship_cost', 'price_state', 'evidence_count', 'warranty_label'):
            self.assertIn(f'name="{name}"', view)
