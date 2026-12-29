from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_demo_loan')
class TestDemoLoan(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.today = cls.company._clickerp_local_day()
        groups = 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager'
        cls.sales, cls.mate = [new_test_user(cls.env, f'demo_{n}', groups, name=n.title()) for n in ('ani', 'budi')]
        cls.chief = new_test_user(cls.env, 'demo_maya', f'{groups},sales_team.group_sale_manager', name='Maya')
        cls.keeper = new_test_user(cls.env, 'demo_gudang', 'stock.group_stock_user', name='Gudang')
        cls.stock = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1).lot_stock_id
        cls.tool = cls.env['product.product'].create({'name': 'Alat Demo', 'type': 'consu', 'is_storable': True, 'tracking': 'serial', 'list_price': 1000})
        cls.lots = cls.env['stock.lot'].create([{'name': f'DM-{n}', 'product_id': cls.tool.id} for n in (1, 2)])
        for lot in cls.lots:
            cls.env['stock.quant']._update_available_quantity(cls.tool, cls.stock, 1, lot_id=lot)
        cls.customer = cls.env['res.partner'].create({'name': 'PT Peminjam', 'user_id': cls.sales.id})
        cls.rule = cls.env['clickerp.demo.rule']._for(cls.company)

    def loan(self, lots=None, user=None, **vals):
        return self.env['clickerp.demo.loan'].with_user(user or self.sales).create({'partner_id': self.customer.id, 'line_ids': [Command.create({'product_id': self.tool.id, 'lot_id': lot.id}) for lot in lots or self.lots[0]], **vals})

    def validate(self, picking):
        picking = picking.with_user(self.keeper).sudo(False)
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')

    def lent(self, **vals):
        loan = self.loan(**vals)
        loan.action_prepare()
        self.validate(loan.sudo().picking_ids)
        return loan

    def free(self):
        return self.tool.with_context(warehouse_id=self.stock.warehouse_id.id).free_qty

    def test_out_and_back(self):
        loan = self.loan()
        self.assertEqual(loan.date_back, self.today + timedelta(days=self.rule.days))
        loan.action_prepare()
        self.assertEqual((loan.state, loan.sudo().picking_ids.move_line_ids.lot_id), ('ready', self.lots[0]))
        self.validate(loan.sudo().picking_ids)
        self.env.invalidate_all()
        self.assertEqual((loan.state, self.free()), ('out', 1), 'unit yang dipinjam tidak bisa dijanjikan')
        self.assertEqual(self.lots[0].with_context(location=self.rule.location_id.id).product_qty, 1, 'tetap milik perusahaan')
        loan.action_return()
        self.assertTrue(loan.returning)
        with self.assertRaises(UserError):
            loan.action_return()
        self.validate(loan.sudo().picking_ids.filtered(lambda p: p.state != 'done'))
        self.env.invalidate_all()
        self.assertEqual((loan.state, self.free()), ('done', 2))

    def test_the_same_unit_cannot_be_lent_twice(self):
        self.loan().action_prepare()
        with self.assertRaises(UserError):
            self.loan(user=self.mate).action_prepare()

    def test_customer_buys_the_unit(self):
        loan = self.lent()
        order = self.env['sale.order'].browse(loan.action_quote()['res_id'])
        self.assertEqual((order.partner_id, order.order_line.product_id, order.order_line.quote_stock_status), (self.customer, self.tool, 'Ready'))
        self.assertEqual(loan.action_quote()['res_id'], order.id)
        order.sudo().with_context(skip_duplicate_check=True).action_confirm()
        delivery = order.sudo().picking_ids.filtered(lambda p: p.state != 'cancel')
        self.assertEqual((delivery.move_ids.location_id, delivery.move_line_ids.lot_id), (self.rule.location_id, self.lots[0]))
        self.validate(delivery)
        self.env.invalidate_all()
        self.assertEqual((loan.state, order.order_line.qty_delivered, self.free()), ('done', 1, 1))

    def test_each_loan_returns_its_own_unit(self):
        first, second = self.lent(), self.lent(lots=self.lots[1])
        second.action_return()
        self.assertEqual(second.sudo().picking_ids.filtered(lambda p: p.state != 'done').move_line_ids.lot_id, self.lots[1])
        order = self.env['sale.order'].browse(first.action_quote()['res_id'])
        self.assertEqual(order.order_line.quote_stock_status, 'Ready', 'rak kosong pun tetap siap')

    def test_buying_more_than_was_borrowed(self):
        loan = self.lent()
        order = self.env['sale.order'].browse(loan.action_quote()['res_id'])
        order.order_line.product_uom_qty = 2
        order.sudo().with_context(skip_duplicate_check=True).action_confirm()
        moves = order.sudo().picking_ids.move_ids.filtered(lambda m: m.state != 'cancel')
        self.assertEqual({(m.location_id, m.product_uom_qty, m.move_line_ids.lot_id) for m in moves}, {(self.rule.location_id, 1, self.lots[0]), (self.stock, 1, self.lots[1])})
        with self.assertRaises(UserError):
            loan.action_return()

    def test_warehouse_in_several_steps(self):
        self.stock.warehouse_id.delivery_steps = 'pick_ship'
        loan = self.lent()
        order = self.env['sale.order'].browse(loan.action_quote()['res_id'])
        order.sudo().with_context(skip_duplicate_check=True).action_confirm()
        live = order.sudo().picking_ids.filtered(lambda p: p.state != 'cancel')
        self.assertEqual((live.location_id, live.move_line_ids.lot_id), (self.rule.location_id, self.lots[0]))
        self.validate(live)
        self.env.invalidate_all()
        self.assertEqual((loan.state, order.order_line.qty_delivered), ('done', 1))

    def test_partial_return_stays_with_the_loan(self):
        loan = self.lent(lots=self.lots)
        loan.action_return()
        back = loan.sudo().picking_ids.filtered(lambda p: p.state != 'done')
        back.move_ids[0].picked = True
        back.with_user(self.keeper).sudo(False).with_context(skip_backorder=True).button_validate()
        self.env.invalidate_all()
        self.assertTrue(loan.returning, 'sisanya masih ditunggu')
        self.assertEqual(loan.state, 'out')

    def test_length_needs_a_manager(self):
        with self.assertRaises(ValidationError):
            self.loan(date_back=self.today + timedelta(days=60))
        loan = self.lent()
        with self.assertRaises(ValidationError):
            loan.date_back = self.today + timedelta(days=60)
        loan.with_user(self.chief).date_back = self.today + timedelta(days=60)

    def test_reminder_is_replaced_not_stacked(self):
        loan = self.lent()
        loan.sudo().write({'date_out': self.today - timedelta(days=10), 'date_back': self.today - timedelta(days=1)})
        Loan = self.env['clickerp.demo.loan']
        Loan._cron_remind()
        Loan._cron_remind()
        activity = loan.sudo().activity_ids
        self.assertEqual((len(activity), activity.user_id), (1, self.sales))
        self.assertIn('lewat 1 hari', activity.summary)
        loan.date_back = self.today + timedelta(days=9)
        self.assertFalse(loan.sudo().activity_ids)

    def test_cancelled_transfer_reopens_the_loan(self):
        loan = self.loan()
        loan.action_prepare()
        loan.sudo().picking_ids.action_cancel()
        self.assertEqual(loan.state, 'draft')
        loan.action_prepare()
        loan.action_cancel()
        self.assertEqual((loan.state, set(loan.sudo().picking_ids.mapped('state'))), ('cancel', {'cancel'}))
        self.env.invalidate_all()
        self.assertEqual(self.free(), 2)

    def test_rights(self):
        loan = self.lent()
        with self.assertRaises(AccessError):
            loan.with_user(self.mate).action_return()
        with self.assertRaises(AccessError):
            loan.with_user(self.sales).write({'state': 'done'})
        with self.assertRaises(UserError):
            loan.line_ids = [Command.clear()]
        self.assertIn(loan, self.env['clickerp.demo.loan'].with_user(self.keeper).search([]))

    def test_screens_and_print(self):
        loan = self.lent()
        Form(loan)
        Form(self.rule.with_user(self.chief))
        html = str(self.env['ir.actions.report']._render_qweb_html('clickerp_demo_loan.report_receipt', loan.ids)[0], 'utf-8')
        self.assertIn('DM-1', html)
        self.assertIn('PT Peminjam', html)
