from datetime import timedelta

from odoo import fields
from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.tests import tagged

from .test_insights_operation import OperationCase

CODE = 'quote_cost_raised'


@tagged('post_install', '-at_install', 'clickerp_roles', 'quote_cost_alert')
class TestQuoteCostAlert(OperationCase):
    """Sales pemilik penawaran diberi tahu sekali per kenaikan harga beli."""

    def offer(self, **vals):
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [
            (0, 0, {'product_id': self.goods.id, 'product_uom_qty': 1, 'price_unit': 100000})], **vals})
        order.sudo().action_quotation_sent()
        return order

    def raised(self, order, days=0):
        order.order_line.sudo()._pi_mark_cost_raised(fields.Datetime.now() - timedelta(days=days))

    def test_owner_gets_one_card_per_change(self):
        order = self.offer()
        self.assertFalse(self.evaluate(CODE, order))
        self.raised(order, days=3)
        self.assertEqual(self.who(CODE, order), self.sales)
        row = self.mine(CODE, order, self.sales)
        self.assertIn('Barang Insight', f'{row.title} {row.body}')
        for hidden in ('60000', '60.000', 'PT Pemasok Insight'):
            self.assertNotIn(hidden, f'{row.title} {row.body} {row.impact} {row.evidence}')
        row.with_user(self.sales).ignore('Marginnya masih cukup')
        self.assertFalse(self.evaluate(CODE, order))
        self.raised(order)
        self.assertEqual(len(self.evaluate(CODE, order)), 1)

    def test_keep_price_from_the_card(self):
        order = self.offer()
        self.raised(order)
        row = self.mine(CODE, order, self.sales)
        self.assertEqual(row.action_id.code, 'open')
        self.press(row, 'workflow')
        self.assertFalse(order.order_line.pi_cost_raised_at)
        self.assertFalse(self.evaluate(CODE, order))

    def test_expired_quote_is_left_to_its_own_card(self):
        order = self.offer()
        order.sudo().validity_date = self.env.company._clickerp_local_day() - timedelta(days=1)
        self.raised(order)
        self.assertFalse(self.evaluate(CODE, order))

    def test_the_change_queues_the_check(self):
        order = self.offer()
        self.raised(order)
        event = self.Event.search([('code', '=', 'sale.cost.raised'), ('res_id', '=', order.id)])
        self.assertEqual(len(event), 1)
        event._process()
        self.assertTrue(self.queue(order))
