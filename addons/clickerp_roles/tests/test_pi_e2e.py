"""E2E Product Intelligence memakai paket peran: lead → inquiry → versi penawaran → persetujuan → penawaran → pesanan."""
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiEndToEnd(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

        def user(login, *groups):
            return cls.env['res.users'].create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.sales = user('pie_sales', 'clickerp_roles.role_sales')
        cls.supply = user('pie_supply', 'clickerp_roles.role_supply')
        cls.admin = user('pie_admin', 'clickerp_roles.role_admin')
        cls.pricer = user('pie_pricer', 'clickerp_pi_core.group_pi_pricing_approver')
        cls.tech = user('pie_tech', 'clickerp_pi_core.group_pi_technical')
        cls.partner = cls.env['res.partner'].create({'name': 'PT E2E Pelanggan'})

    def test_role_packages(self):
        self.assertTrue(self.sales.has_group('clickerp_pi_core.group_pi_sales'))
        self.assertFalse(self.sales.has_group('clickerp_pi_core.group_pi_cost'))
        self.assertTrue(self.supply.has_group('clickerp_pi_core.group_pi_purchasing'))
        self.assertTrue(self.admin.has_group('clickerp_pi_core.group_pi_product_admin'))
        self.assertTrue(self.admin.has_group('clickerp_pi_core.group_pi_pricing_approver'))
        self.assertFalse(self.admin.has_group('clickerp_pi_core.group_pi_override_approver'), 'Penyetuju Pengecualian tidak otomatis untuk admin (DK-06)')

    def test_lead_to_order(self):
        # Harga contoh kecil: jangan ikut pembulatan dan aturan harga yang diatur pengguna di database ini.
        self.env['pi.pricing.rule'].search([]).active = False
        self.env.ref('clickerp_pi_pricing.profile_global').rounding_step = 1
        today = self.env.cr.now().date()
        product = self.env['product.template'].with_user(self.admin).create({
            'name': 'Sensor E2E', 'type': 'consu', 'list_price': 500, 'pi_brand': 'Uji', 'pi_part_number': 'SE-100'})
        lead = self.env['crm.lead'].with_user(self.sales).create({'name': 'Butuh sensor', 'partner_id': self.partner.id})
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'lead_id': lead.id, 'line_ids': [(0, 0, {'name': 'sensor SE-100', 'qty': 4})]})
        inquiry.action_analyze()
        line = inquiry.line_ids
        line.match_ids.filtered(lambda m: m.product_tmpl_id == product).action_choose()
        self.assertEqual(line.match_status, 'incomplete')

        offer = self.env['pi.offer'].with_user(self.supply).create({'product_tmpl_id': product.id})
        version = self.env['pi.offer.version'].with_user(self.supply).create({
            'offer_id': offer.id, 'selling_price': 500, 'purchase_cost': 300, 'warranty_months': 12,
            'valid_until_date': today + timedelta(days=45)})
        version.action_submit()
        with self.assertRaises(AccessError):
            version.with_user(self.sales).read(['purchase_cost'])
        version.approval_request_id.with_user(self.pricer).action_approve()
        verification = self.env['pi.verification'].with_user(self.tech).create({'product_tmpl_id': product.id})
        verification.action_pass()
        line.with_user(self.sales).action_refresh()
        self.assertEqual(line.match_status, 'ready')

        order = self.env['sale.order'].with_user(self.sales).browse(inquiry.action_quick_quote()['res_id'])
        self.assertEqual(order.order_line.price_unit, 500)
        order.action_quotation_sent()
        self.assertEqual(inquiry.state, 'quoted')
        # Konfirmasi dijalankan sistem: clickerp_quality belum memberi peran penjualan hak baca titik mutu (cacat lama, di luar PI).
        order.sudo().action_confirm()
        self.assertEqual(inquiry.state, 'won')
