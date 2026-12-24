"""E2E Mesin Harga dengan paket peran: biaya → harga otomatis → di bawah batas → persetujuan → penawaran."""
import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiPricingEndToEnd(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

        def user(login, *groups):
            return cls.env['res.users'].create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.sales = user('ppe_sales', 'clickerp_roles.role_sales')
        cls.supply = user('ppe_supply', 'clickerp_roles.role_supply')
        cls.accountant = user('ppe_accountant', 'clickerp_roles.role_accountant')
        cls.approver = user('ppe_approver', 'clickerp_pi_pricing.group_discount_approver')
        cls.env['pi.pricing.rule'].search([]).active = False
        cls.env.ref('clickerp_pi_pricing.profile_global').write({'rounding_step': 1000, 'floor_margin_pct': 15, 'target_margin_pct': 25})
        cls.partner = cls.env['res.partner'].create({'name': 'PT E2E Harga'})
        cls.product = cls.env['product.template'].create({'name': 'Anemometer E2E Harga', 'type': 'consu', 'pi_brand': 'XQ', 'pi_model': 'H-1',
                                                          'description_sale': 'Alat ukur'})

    def test_roles_from_cost_to_approval(self):
        with self.assertRaises(AccessError):
            self.env['pi.landed.cost.sheet'].with_user(self.supply).create({'product_tmpl_id': self.product.id, 'fob_unit': 8_123_456})
        self.env['pi.landed.cost.sheet'].with_user(self.accountant).create({'product_tmpl_id': self.product.id, 'fob_unit': 8_123_456})
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'Anemometer', 'product_tmpl_id': self.product.id})]})
        line = inquiry.line_ids
        self.assertEqual((line.price_source, line.pricing_status), ('recommended', 'ready'))
        text = json.dumps(line.pricing_panel(), ensure_ascii=False)
        for secret in ('8123456', '8,123,456', '8.123.456', 'margin', 'net_profit'):
            self.assertNotIn(secret, text)
        floor = line.latest_recommendation_id.floor_price
        line.selected_unit_price = floor - 50_000
        self.assertEqual(line.pricing_status, 'below_floor_pending_approval')
        line.request_price_override({'reason_code': 'strategic'})
        override = line.price_override_id
        for user in (self.sales, self.supply, self.accountant):
            with self.assertRaises(UserError):
                override.with_user(user).decide('approve')
        guide = self.env['clickerp.guide.service'].with_user(self.approver).for_record('pi.price.override', override.id)
        self.assertIn('Putuskan harga ini', [g['title'] for g in guide])
        override.with_user(self.approver).decide('approve')
        self.assertEqual(line.pricing_status, 'approved_override')
