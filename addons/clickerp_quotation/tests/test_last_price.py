from odoo import Command
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestLastPrice(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'tracking_disable': True})
        cls.seller = new_test_user(cls.env, 'riwayat_sales', 'base.group_user,sales_team.group_sale_salesman_all_leads,clickerp_pi_core.group_pi_sales')
        cls.company_partner = cls.env['res.partner'].create({'name': 'PT Riwayat Harga', 'is_company': True})
        cls.branch = cls.env['res.partner'].create({'name': 'Budi Riwayat', 'parent_id': cls.company_partner.id})
        cls.stranger = cls.env['res.partner'].create({'name': 'PT Orang Lain', 'is_company': True})
        cls.product, cls.second = cls.env['product.product'].create([{'name': f'Alat Riwayat {i}', 'type': 'consu', 'list_price': 1000, 'taxes_id': [Command.clear()]} for i in (1, 2)])

    def sold(self, partner, price, qty=1, discount=0, confirm=True, product=None):
        order = self.env['sale.order'].create({'partner_id': partner.id, 'user_id': self.seller.id, 'order_line': [
            Command.create({'product_id': (product or self.product).id, 'product_uom_qty': qty, 'price_unit': price, 'discount': discount})]})
        if confirm:
            order.write({'state': 'sale'})
        return order

    def note(self, partner, product=None):
        order = self.sold(partner, 5000, confirm=False, product=product).with_user(self.seller)
        order.invalidate_recordset()
        return order.order_line.last_price_note

    def test_01_latest_price_of_the_same_customer(self):
        self.sold(self.company_partner, 2000)
        self.sold(self.branch, 4000, qty=3, discount=25)
        self.sold(self.stranger, 9000)
        self.sold(self.company_partner, 7000, confirm=False)
        note = self.note(self.company_partner)
        self.assertIn('3,000', note.replace('.', ',').replace('3,000,00', '3,000'), 'harga bersih, dari cabangnya')
        self.assertNotIn('Unit', note, 'satuannya sama, jadi tidak disebut')
        self.assertEqual(note, self.note(self.branch))

    def test_02_nothing_to_show(self):
        self.sold(self.stranger, 9000)
        self.assertFalse(self.note(self.company_partner))
        self.assertFalse(self.note(self.company_partner, self.second))

    def test_05_newest_by_date_and_never_a_free_line(self):
        late = self.sold(self.company_partner, 9000)
        early = self.sold(self.company_partner, 8000)
        late.date_order, early.date_order = '2026-06-01 03:00:00', '2026-03-01 03:00:00'
        self.assertIn('9', self.note(self.company_partner).split('·')[0])
        free = self.sold(self.company_partner, 0)
        free.date_order = '2026-07-01 03:00:00'
        self.assertIn('9', self.note(self.company_partner).split('·')[0])

    def test_03_list_of_earlier_sales(self):
        old = self.sold(self.company_partner, 2000) | self.sold(self.branch, 3000)
        self.sold(self.stranger, 9000)
        line = self.sold(self.company_partner, 5000, confirm=False).order_line.with_user(self.seller)
        action = line.action_last_prices()
        self.assertEqual(self.env['sale.order.line'].with_user(self.seller).search(action['domain']).order_id, old)

    def test_04_shown_while_typing(self):
        self.sold(self.company_partner, 2000)
        with Form(self.env['sale.order'].with_user(self.seller)) as form:
            form.partner_id = self.company_partner
            with form.order_line.new() as row:
                row.product_id = self.product
                self.assertTrue(row.last_price_note)
