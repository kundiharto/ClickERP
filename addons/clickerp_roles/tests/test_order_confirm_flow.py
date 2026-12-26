"""Konfirmasi Order dari sales sampai faktur, dengan peran yang sebenarnya: Staf Penjualan dan Akuntan."""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestOrderConfirmFlow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = lambda login, role: new_test_user(cls.env, login, group_ids=cls.env.ref(f'clickerp_roles.{role}').ids, email=f'{login}@contoh.test')
        cls.sales, cls.accountant, cls.director = user('alur_sales', 'role_sales'), user('alur_akuntan', 'role_accountant'), user('alur_direktur', 'role_director')
        cls.env['clickerp.sale.control'].search([('company_id', '=', cls.env.company.id)]).unlink()
        cls.control = cls.env['clickerp.sale.control'].create({'company_id': cls.env.company.id, 'confirm_mode': 'all', 'confirm_handler_ids': [Command.set(cls.accountant.ids)]})
        cls.partner = cls.env['res.partner'].create({'name': 'Toko Alur Uji', 'email': 'toko@contoh.test', 'phone': '081200000001', 'street': 'Jl. Uji 1', 'city': 'Kota Contoh'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Alur Uji', 'type': 'service', 'invoice_policy': 'order', 'list_price': 1000000, 'taxes_id': [(5, 0, 0)]})

    def _order(self, **vals):
        return self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'order_line': [
            Command.create({'product_id': self.product.id, 'product_uom_qty': 1, 'price_unit': 1000000})], **vals})

    def _send(self, order):
        action = order.with_user(self.accountant).action_order_confirm_send()
        wizard = self.env['clickerp.order.confirm.send'].with_user(self.accountant).browse(action['res_id'])
        wizard.channel = 'email'
        wizard.action_send()

    def test_from_sales_to_invoice(self):
        order = self._order()
        order.action_order_confirm_request()
        with self.assertRaises(UserError):
            order.action_confirm()
        self._send(order)
        mine = order.with_user(self.accountant)
        mine.action_order_confirm_yes()
        mine.action_confirm()
        self.assertEqual(order.state, 'sale')
        invoice = mine._create_invoices()
        self.assertEqual(invoice.amount_total, order.amount_total)
        self.assertEqual(order.user_id, self.sales)
        self.assertTrue(order.order_confirm_id.with_user(self.director).has_access('read'))

    def test_duplicate_order_is_still_held_for_finance(self):
        first = self._order(client_order_ref='PO-ALUR-1')
        first.sudo().action_confirm()
        second = self._order(client_order_ref='PO-ALUR-1')
        second.action_order_confirm_request()
        self._send(second)
        mine = second.with_user(self.accountant)
        mine.action_order_confirm_yes()
        with self.assertRaisesRegex(UserError, 'pesanan yang sudah ada'):
            mine.action_confirm()
