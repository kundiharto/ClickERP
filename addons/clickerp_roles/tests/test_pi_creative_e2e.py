"""E2E Studio Kreatif: peran paket (Penjualan & Pemasaran meminta dan mengerjakan, Administrator menyetujui), materi ber-harga, penandaan aset."""
import base64

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiCreativeEndToEnd(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

        def user(login, *groups):
            return cls.env['res.users'].create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.sales = user('pce_sales', 'clickerp_roles.role_sales')
        cls.admin = user('pce_admin', 'clickerp_roles.role_admin')
        cls.admin2 = user('pce_admin2', 'clickerp_roles.role_admin')
        cls.supply = user('pce_supply', 'clickerp_roles.role_supply')
        cls.outsider = user('pce_outsider', 'clickerp_roles.role_hr')

    def test_roles_carry_the_right_creative_groups(self):
        self.assertTrue(self.sales.has_group('clickerp_pi_core.group_pi_creative'))
        self.assertFalse(self.sales.has_group('clickerp_pi_creative.group_pi_creative_manager'))
        self.assertTrue(self.admin.has_group('clickerp_pi_creative.group_pi_creative_manager'))
        self.assertFalse(self.supply.has_group('clickerp_pi_creative.group_pi_creative_manager'))

    def test_creative_flow_by_role_and_stale_flag(self):
        categ = self.env.ref('clickerp_pi_dossier.categ_pilot_airflow')
        product = self.env['product.template'].with_user(self.admin).create({
            'name': 'Anemometer Kreatif E2E', 'categ_id': categ.id, 'type': 'consu', 'sale_ok': True, 'list_price': 3000.0, 'pi_brand': 'XQ', 'pi_model': 'AN-1'})
        request = self.env['pi.creative.request'].with_user(self.sales).create({
            'title': 'Brosur Anemometer', 'type': 'brochure_catalog', 'product_ids': [(6, 0, product.ids)], 'assignee_id': self.sales.id})
        brief = request.brief_id
        brief.with_user(self.sales).write({'audience': 'Teknisi HVAC', 'key_message': 'Ukur aliran udara dengan cepat'})
        brief.with_user(self.sales).action_mark_ready()
        request.with_user(self.sales).action_start()
        asset = self.env['clickerp.documents.document'].with_user(self.sales).create({
            'name': 'Brosur Anemometer.pdf', 'folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id,
            'datas': base64.b64encode(b'%PDF-e2e').decode(), 'pi_asset_type_id': self.env.ref('clickerp_pi_creative.asset_type_brochure').id,
            'pi_product_ids': [(6, 0, product.ids)], 'pi_request_id': request.id})
        request.with_user(self.sales).action_submit_review()
        with self.assertRaises((UserError, AccessError)):
            request.approval_request_id.with_user(self.sales).action_approve()      # pelaksana tidak boleh menyetujui hasilnya sendiri
        request.approval_request_id.with_user(self.admin).action_approve()
        self.assertEqual(asset.pi_creative_state, 'approved')
        request.with_user(self.sales).action_deliver()
        self.assertEqual(request.state, 'delivered')

        # spesifikasi direvisi → aset ditandai; Product 360° memperlihatkan
        attr = self.env.ref('clickerp_pi_dossier.attr_air_speed')
        self.env['pi.product.spec'].with_user(self.supply).create({'product_tmpl_id': product.id, 'attribute_id': attr.id, 'value_min': 0.4, 'value_max': 30})
        self.env['clickerp.domain.event']._cron_process()
        self.assertTrue(asset.pi_spec_stale)
        tab = self.env['pi.product.360'].with_user(self.sales).get_tab(product.id, 'marketing')['sections']
        self.assertIn('Spesifikasi berubah', str(tab))
        asset.with_user(self.sales).action_pi_spec_reviewed()
        self.assertFalse(asset.pi_spec_stale)

    def test_outsider_without_pi_sees_no_request_of_others(self):
        """Semua karyawan boleh meminta layanan, jadi permintaan terbaca, tetapi hanya miliknya sendiri."""
        self.env['pi.creative.request'].with_user(self.sales).create({'title': 'Milik sales'})
        self.assertFalse(self.env['pi.creative.request'].with_user(self.outsider).search([]))
        for model in ('pi.creative.brief', 'pi.catalog'):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.outsider).search([])
