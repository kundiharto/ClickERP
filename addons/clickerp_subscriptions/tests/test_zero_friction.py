from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_subscriptions', 'zf1')
class TestPlanZeroFriction(TransactionCase):
    """Harga plan terisi dari produk dan ikut saat plan digandakan; upsell membawa data langganan (ZF-039)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.saas = cls.env['product.product'].create({'name': 'SaaS ZF', 'type': 'service', 'list_price': 100000, 'clickerp_recurring': True, 'invoice_policy': 'order'})

    def test_price_prefilled_and_copied(self):
        f = Form(self.env['clickerp.subscription.plan'])
        f.name = 'Plan ZF'
        with f.price_ids.new() as line:
            line.product_id = self.saas
            self.assertEqual(line.price, 100000)
            line.price = 90000
        plan = f.save()
        self.assertEqual(plan.copy().price_ids.mapped('price'), [90000])

    def test_upsell_carries_header(self):
        parent = self.env['res.partner'].create({'name': 'Induk ZF'})
        ship = self.env['res.partner'].create({'name': 'Gudang ZF', 'parent_id': parent.id, 'type': 'delivery'})
        bill = self.env['res.partner'].create({'name': 'Tagihan ZF', 'parent_id': parent.id, 'type': 'invoice'})
        fp = self.env['account.fiscal.position'].create({'name': 'FP ZF'})
        order = self.env['sale.order'].create({
            'partner_id': parent.id, 'plan_id': self.env.ref('clickerp_subscriptions.plan_monthly').id,
            'order_line': [(0, 0, {'product_id': self.saas.id, 'tax_ids': [(5,)]})]})
        order.write({'partner_shipping_id': ship.id, 'partner_invoice_id': bill.id, 'fiscal_position_id': fp.id})
        order.action_confirm()
        order._sub_create_invoice()
        up = self.env['sale.order'].browse(order.action_sub_upsell()['res_id'])
        self.assertEqual((up.partner_shipping_id, up.partner_invoice_id, up.fiscal_position_id), (ship, bill, fp))
