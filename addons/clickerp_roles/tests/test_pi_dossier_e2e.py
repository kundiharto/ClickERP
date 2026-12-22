"""E2E Dossier: produk → spesifikasi (Purchasing) → verifikasi (Teknis) → Product 360° per peran → revisi spesifikasi menandai penawaran terbuka."""
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiDossierEndToEnd(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

        def user(login, *groups):
            return cls.env['res.users'].create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.sales = user('pde_sales', 'clickerp_roles.role_sales')
        cls.supply = user('pde_supply', 'clickerp_roles.role_supply')
        cls.admin = user('pde_admin', 'clickerp_roles.role_admin')
        cls.tech = user('pde_tech', 'clickerp_pi_core.group_pi_technical')
        cls.partner = cls.env['res.partner'].create({'name': 'PT E2E Dossier Pelanggan'})

    def test_dossier_flow_and_360_per_role(self):
        gas = self.env.ref('clickerp_pi_dossier.categ_pilot_gas')
        product = self.env['product.template'].with_user(self.admin).create({
            'name': 'Detektor H2S E2E', 'categ_id': gas.id, 'type': 'consu', 'sale_ok': True, 'list_price': 5000.0, 'pi_brand': 'XQ', 'pi_model': 'H2S-9'})
        Spec = self.env['pi.product.spec']
        gas_type = Spec.with_user(self.supply).create({'product_tmpl_id': product.id, 'attribute_id': self.env.ref('clickerp_pi_dossier.attr_gas_type').id,
                                                        'value_text': 'H2S'})
        Spec.with_user(self.supply).create({'product_tmpl_id': product.id, 'attribute_id': self.env.ref('clickerp_pi_dossier.attr_gas_range').id,
                                            'value_min': 0, 'value_max': 100})
        self.assertEqual(self.env['pi.dossier.service'].compute(product)[product.id]['parts'][1]['earned'], 35, 'dua atribut inti kategori terisi')
        gas_type.with_user(self.tech).action_verify()
        self.assertTrue(gas_type.verified)

        # Sales: bisa membaca, tidak boleh menyunting spesifikasi, dan tidak menerima biaya di Product 360°
        with self.assertRaises(AccessError):
            gas_type.with_user(self.sales).write({'value_text': 'CO'})
        svc = self.env['pi.product.360']
        header = svc.with_user(self.sales).get_header(product.id)
        self.assertNotIn('sourcing', [t['id'] for t in header['tabs']])
        technical = svc.with_user(self.sales).get_tab(product.id, 'technical')['sections'][0]['rows']
        self.assertTrue(any('H2S' in str(row) for row in technical))
        with self.assertRaises(AccessError):
            svc.with_user(self.sales).get_tab(product.id, 'sourcing')
        # Purchasing melihat tab biaya
        self.assertIn('sourcing', [t['id'] for t in svc.with_user(self.supply).get_header(product.id)['tabs']])

        # Penawaran terbuka ditandai saat spesifikasi direvisi
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': 5000.0})]})
        revision = product.pi_spec_revision
        gas_type.with_user(self.supply).write({'value_text': 'H2S, CO'})
        self.assertEqual(product.pi_spec_revision, revision + 1)
        self.env['clickerp.domain.event']._cron_process()
        impact = self.env['pi.spec.impact'].with_user(self.sales).search([('res_model', '=', 'sale.order'), ('res_id', '=', order.id)])
        self.assertEqual(len(impact), 1)
        impact.action_done()
        self.assertEqual(impact.state, 'done')
