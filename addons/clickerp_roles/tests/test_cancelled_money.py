from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

ROLE = 'clickerp_roles.role_'


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCancelledMoney(TransactionCase):
    """Uang pesanan yang batal sampai ke Keuangan sebagai pekerjaan, dan hilang sendiri setelah selesai. Dijalankan dengan peran sungguhan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        make = lambda login, role: new_test_user(env, login, ROLE + role, email=f'{login}@example.com', tz='Asia/Jakarta')
        cls.sales, cls.finance, cls.store = make('cm_sales', 'sales'), make('cm_keuangan', 'accountant'), make('cm_gudang', 'warehouse')
        env['clickerp.sale.control'].search([]).unlink()
        cls.control = env['clickerp.sale.control'].create({'company_id': env.company.id, 'payment_term_id': env.ref('account.account_payment_term_30days').id})
        cls.partner = env['res.partner'].create({'name': 'Pelanggan Batal', 'user_id': cls.sales.id, 'email': 'batal@example.com'})
        cls.product = env['product.product'].create({'name': 'Alat Batal', 'type': 'consu', 'is_storable': True, 'list_price': 1000000, 'taxes_id': [(5, 0, 0)]})
        env['stock.quant']._update_available_quantity(cls.product, env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1).lot_stock_id, 5)
        cls.expedition = env['clickerp.expedition'].create({'name': 'Kirim Uji Peran'})

    def order(self):
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'expedition_id': self.expedition.id, 'order_line': [
            Command.create({'product_id': self.product.id, 'product_uom_qty': 1, 'price_unit': 1000000, 'tax_ids': [Command.clear()]})]})
        order.write({'prepayment_percent': 0.5})
        order.action_confirm()
        return order

    def paid(self, order):
        self.env['sale.advance.payment.inv'].with_context(active_model='sale.order', active_ids=order.ids, active_id=order.id).create(
            {'advance_payment_method': 'percentage', 'amount': 50}).create_invoices()
        invoice = order.invoice_ids
        invoice.with_user(self.finance).action_post()
        self.pay(invoice)
        return invoice

    def pay(self, move):
        context = move.with_user(self.finance).action_register_payment()['context']
        self.env['account.payment.register'].with_user(self.finance).with_context(**context).create({}).action_create_payments()

    def work(self, user):
        return [i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items'] if i.get('origin') == 'Uang pesanan batal']

    def test_from_cancel_to_money_back(self):
        order = self.order()
        self.paid(order)
        self.assertFalse(self.work(self.finance))
        action = order.with_user(self.sales).action_cancel_dp()
        wizard = self.env['clickerp.sale.cancel.dp'].with_user(self.sales).browse(action['res_id'])
        wizard.decision = 'refund'
        wizard.action_confirm()
        self.assertEqual([(i['model'], i['res_id']) for i in self.work(self.finance)], [('sale.order', order.id)])
        self.assertFalse(self.work(self.sales) + self.work(self.store))
        note = self.env['account.move'].with_user(self.finance).browse(order.with_user(self.finance).action_dp_credit_note()['res_id'])
        note.action_post()
        self.assertTrue(self.work(self.finance), 'uangnya belum kembali')
        self.pay(note)
        self.assertFalse(self.work(self.finance))

    def test_warehouse_reads_expedition_and_down_payment(self):
        self.control.dp_hold_delivery = True
        order = self.order()
        picking = order.picking_ids.with_user(self.store)
        self.assertEqual(picking.expedition_id.display_name, 'Kirim Uji Peran')
        self.assertTrue(picking.dp_note)
        picking.move_ids.quantity = 1
        with self.assertRaises(UserError):
            picking.button_validate()
        self.paid(order)
        picking.button_validate()
        picking.expedition_ref = 'RESI-1'
        self.assertEqual((picking.state, order.with_user(self.sales).expedition_ref), ('done', 'RESI-1'))
