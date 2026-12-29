from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, new_test_user


class ProtectionCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'tracking_disable': True, 'no_reset_password': True})
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        sales = 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager,clickerp_pi_core.group_pi_sales'
        cls.ani, cls.budi, cls.citra = [new_test_user(cls.env, f'lindung_{n.lower()}', sales, name=n, email=f'{n.lower()}@example.com') for n in ('Ani', 'Budi', 'Citra')]
        cls.maya, cls.doni = [new_test_user(cls.env, f'lindung_{n.lower()}', f'{sales},sales_team.group_sale_manager', name=n, email=f'{n.lower()}@example.com') for n in ('Maya', 'Doni')]
        cls.control = cls.env['clickerp.sale.control']._for(cls.company) or cls.env['clickerp.sale.control'].create({'company_id': cls.company.id})
        cls.control.write({'protect_mode': 'warn', 'payment_term_id': False, 'overdue_hold': False, 'credit_mode': 'off', 'owner_by_leader': False})
        cls.partner = cls.env['res.partner'].create({'name': 'PT Dilindungi Uji', 'is_company': True, 'email': 'dilindungi@example.com', 'user_id': cls.ani.id, 'customer_rank': 1})
        cls.product = cls.env['product.product'].create({'name': 'Alat Lindung', 'type': 'service', 'invoice_policy': 'order', 'list_price': 1000, 'taxes_id': [Command.clear()]})
        cls.Protection = cls.env['clickerp.customer.protection']

    def quote(self, user=None, partner=None, sent=True):
        user = user or self.ani
        order = self.env['sale.order'].with_user(user).create({'partner_id': (partner or self.partner).id, 'user_id': user.id, 'order_line': [Command.create({'product_id': self.product.id, 'product_uom_qty': 1})]})
        if sent:
            order.action_quotation_sent()
        return order

    def sent_on(self, order, days_ago):
        moment = fields.Datetime.now() - timedelta(days=days_ago)
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_quotation_version SET sent_at = %s WHERE order_id = %s', (moment, order.id))
        self.env.invalidate_all()
        self.Protection._sync(order.partner_id, self.company)

    def invoice(self, months_ago=0, partner=None, amount=1000):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': (partner or self.partner).id, 'invoice_date': self.today - relativedelta(months=months_ago), 'invoice_user_id': self.ani.id,
                                                'invoice_line_ids': [Command.create({'product_id': self.product.id, 'quantity': 1, 'price_unit': amount, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def live(self, partner=None):
        return self.Protection.search([('partner_id', '=', (partner or self.partner).id), ('active_now', '=', True)])
