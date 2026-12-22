from odoo.tests import tagged

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class Test360(CreativeCommon):

    def flat(self, sections):
        return ' | '.join(str(s) for s in sections)

    def test_marketing_tab_lists_assets_requests_and_catalogs(self):
        product = self.make_product()
        request = self.make_request(product)
        approved = self.approve_request_flow(request)
        draft = self.make_asset(product, name='Draf Saja.pdf')
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Katalog 360', 'kind': 'catalog', 'product_ids': [(6, 0, product.ids)]})
        catalog.with_user(self.designer).action_compile()
        sections = self.env['pi.product.360'].with_user(self.designer).get_tab(product.id, 'marketing')['sections']
        text = self.flat(sections)
        self.assertIn(approved.name, text)
        self.assertIn(draft.name, text)
        self.assertIn('Katalog 360', text)
        self.assertIn(request.title, text)
        self.assertNotIn('Fase 5–6', text, 'catatan "belum tersedia" digantikan')

    def test_sales_only_sees_approved_assets_and_no_cost(self):
        product = self.make_product()
        approved = self.approve_request_flow(self.make_request(product))
        draft = self.make_asset(product, name='Rahasia Draf.pdf')
        text = self.flat(self.env['pi.product.360'].with_user(self.sales).get_tab(product.id, 'marketing')['sections'])
        self.assertIn(approved.name, text)
        self.assertNotIn(draft.name, text)

    def test_stale_and_priced_badges_show_up(self):
        product = self.make_air_product()
        self.make_version(product, approve=True)
        asset = self.make_asset(product)
        asset.with_user(self.designer).action_pi_embed_active_versions()
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        text = self.flat(self.env['pi.product.360'].with_user(self.designer).get_tab(product.id, 'marketing')['sections'])
        self.assertIn('Spesifikasi berubah', text)
        self.assertIn('Ber-harga', text)
        impact_tab = self.flat(self.env['pi.product.360'].with_user(self.designer).get_tab(product.id, 'commercial')['sections'])
        self.assertIn(asset.name, impact_tab, 'dampak pada aset tampil di tab Komersial')

    def test_360_does_not_write(self):
        product = self.make_product()
        self.make_asset(product)
        before = self.env['pi.creative.request'].search_count([])
        self.env['pi.product.360'].with_user(self.designer).get_tab(product.id, 'marketing')
        self.assertEqual(self.env['pi.creative.request'].search_count([]), before)
