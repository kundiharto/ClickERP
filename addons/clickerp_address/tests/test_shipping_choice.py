from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_address')
class TestShippingChoice(TransactionCase):
    """Pelanggan dengan beberapa proyek: tujuannya terlihat dan bisa dipilih tanpa menyalakan pengaturan apa pun."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.ref('base.group_user')._remove_group(cls.env.ref('account.group_delivery_invoice_address'))
        cls.sales = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sales Alamat', 'login': 'sales_alamat', 'group_ids': [(6, 0, [cls.env.ref('sales_team.group_sale_salesman').id])]})
        P = cls.env['res.partner']
        cls.customer = P.create({'name': 'Kontraktor Uji', 'is_company': True, 'street': 'Jl. Pusat 1'})
        cls.site_a, cls.site_b = P.create([{'name': f'Proyek {n}', 'type': 'delivery', 'parent_id': cls.customer.id, 'street': f'Jl. Proyek {n}'}
                                           for n in ('A', 'B')])
        cls.buyer = P.create({'name': 'Bagian Pembelian', 'type': 'contact', 'parent_id': cls.customer.id})
        cls.single = P.create({'name': 'Pelanggan Satu Alamat', 'is_company': True, 'street': 'Jl. Satu'})
        P.create({'name': 'Gudang Satu', 'type': 'delivery', 'parent_id': cls.single.id, 'street': 'Jl. Gudang'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Alamat', 'type': 'consu', 'list_price': 1000})

    def _form(self, partner):
        form = Form(self.env['sale.order'].with_user(self.sales))
        form.partner_id = partner
        return form

    def test_two_sites_can_be_chosen_by_sales(self):
        form = self._form(self.customer)
        self.assertEqual((form.partner_shipping_id, form.shipping_choice_count, form.shipping_auto_picked), (self.site_a, 2, True))
        form.partner_shipping_id = self.site_b
        self.assertFalse(form.shipping_auto_picked)
        with form.order_line.new() as line:
            line.product_id = self.product
        order = form.save()
        order.sudo().action_confirm()
        self.assertEqual(order.sudo().picking_ids.partner_id, self.site_b)

    def test_contact_person_gets_the_same_choice(self):
        form = self._form(self.buyer)
        self.assertEqual((form.shipping_choice_count, form.shipping_auto_picked), (2, True))

    def test_site_picked_as_customer_is_already_a_choice(self):
        form = self._form(self.site_b)
        self.assertEqual(form.partner_shipping_id, self.site_b)
        self.assertFalse(form.shipping_auto_picked)

    def test_one_address_adds_nothing_to_the_form(self):
        form = self._form(self.single)
        self.assertEqual((form.shipping_choice_count, form.shipping_auto_picked), (1, False))
        with self.assertRaises(AssertionError):
            form.partner_shipping_id = self.single      # isiannya tidak tampil

    def test_archived_site_does_not_count(self):
        self.site_b.active = False
        form = self._form(self.customer)
        self.assertEqual((form.shipping_choice_count, form.shipping_auto_picked), (1, False))
