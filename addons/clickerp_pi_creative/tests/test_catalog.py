from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestCatalog(CreativeCommon):

    def make_catalog(self, products, **vals):
        return self.env['pi.catalog'].with_user(self.designer).create({'title': 'Katalog Uji', 'kind': 'catalog', 'product_ids': [(6, 0, products.ids)], **vals})

    def approved_catalog_file(self, products):
        asset = self.make_asset(products, name='Katalog.pdf')
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        return asset

    def test_priceless_catalog_excludes_blocked_and_unapproved_products(self):
        good, blocked = self.make_product('Produk Baik'), self.make_product('Produk Blokir')
        blocked.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'Recall'})
        candidate = self.candidate()
        catalog = self.make_catalog(good | blocked | candidate)
        catalog.with_user(self.designer).action_compile()
        self.assertEqual(catalog.state, 'compiled')
        self.assertEqual(catalog.included_count, 1)
        self.assertEqual(catalog.excluded_count, 2)
        self.assertIn('2 produk dikecualikan', catalog.excluded_summary)
        reasons = {l.product_tmpl_id.id: l.exclusion_reason for l in catalog.line_ids if not l.included}
        self.assertIn('Recall', reasons[blocked.id])
        self.assertIn('Belum disetujui', reasons[candidate.id])
        self.assertFalse(catalog.valid_until, 'tanpa harga tidak ada tanggal berlaku')

    def test_priced_catalog_embeds_versions_and_takes_the_minimum_validity(self):
        a, b, no_offer = self.make_product('Dengan Harga A'), self.make_product('Dengan Harga B'), self.make_product('Tanpa Harga')
        va = self.priced(a, days=60)
        vb = self.priced(b, days=30)
        catalog = self.make_catalog(a | b | no_offer, with_prices=True)
        catalog.with_user(self.designer).action_compile()
        self.assertEqual(catalog.line_ids.filtered('included').offer_version_id, va | vb)
        self.assertEqual(catalog.excluded_count, 1)
        until_b = vb.validity_ids.filtered(lambda v: v.kind == 'selling_price' and v.is_current).valid_until
        self.assertEqual(catalog.valid_until, until_b, 'tanggal berlaku katalog = masa berlaku terkecil')
        self.assertTrue(catalog.valid_until_label)

    def test_release_requires_manager_and_approved_file(self):
        product = self.make_product()
        catalog = self.make_catalog(product)
        catalog.with_user(self.designer).action_compile()
        with self.assertRaises(AccessError):
            catalog.with_user(self.designer).action_release()
        with self.assertRaises(UserError):
            catalog.with_user(self.manager).action_release()           # belum ada berkas
        catalog.with_user(self.designer).write({'asset_id': self.make_asset(product).id})
        with self.assertRaises(UserError):
            catalog.with_user(self.manager).action_release()           # berkas belum disetujui
        catalog.with_user(self.designer).write({'asset_id': self.approved_catalog_file(product).id})
        catalog.with_user(self.manager).action_release()
        self.assertEqual(catalog.state, 'released')
        with self.assertRaises(UserError):
            catalog.with_user(self.designer).write({'product_ids': [(5, 0, 0)]})

    def test_priced_catalog_is_retired_when_embedded_version_is_superseded(self):
        product = self.make_product()
        self.priced(product)
        catalog = self.make_catalog(product, with_prices=True)
        catalog.with_user(self.designer).action_compile()
        catalog.with_user(self.designer).write({'asset_id': self.approved_catalog_file(product).id})
        catalog.with_user(self.manager).action_release()
        self.priced(product, price=2000.0)
        self.process_events()
        self.assertEqual(catalog.state, 'retired')
        self.assertIn('digantikan', catalog.retired_reason)
        catalog.with_user(self.designer).action_reopen()
        catalog.with_user(self.designer).action_compile()
        self.assertEqual(catalog.line_ids.offer_version_id.selling_price, 2000.0)

    def test_release_rechecks_versions_at_release_time(self):
        product = self.make_product()
        v1 = self.priced(product)
        catalog = self.make_catalog(product, with_prices=True)
        catalog.with_user(self.designer).action_compile()
        catalog.with_user(self.designer).write({'asset_id': self.approved_catalog_file(product).id})
        internal(v1.sudo()).write({'state': 'withdrawn'})       # versi hilang sebelum event diproses
        with self.assertRaises(UserError) as ctx:
            catalog.with_user(self.manager).action_release()
        self.assertIn('tidak aktif', str(ctx.exception))

    def test_spec_change_marks_catalog_and_blocks_release_until_recompiled(self):
        product = self.make_air_product()
        catalog = self.make_catalog(product)
        catalog.with_user(self.designer).action_compile()
        catalog.with_user(self.designer).write({'asset_id': self.approved_catalog_file(product).id})
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        self.assertTrue(catalog.spec_stale)
        with self.assertRaises(UserError):
            catalog.with_user(self.manager).action_release()
        catalog.with_user(self.designer).action_compile()
        self.assertFalse(catalog.spec_stale)
        catalog.with_user(self.manager).action_release()
        self.assertEqual(catalog.state, 'released')

    def test_all_excluded_is_an_error_and_lines_cannot_be_forged(self):
        candidate = self.candidate('Kandidat Saja')
        catalog = self.make_catalog(candidate)
        with self.assertRaises(UserError):
            catalog.with_user(self.designer).action_compile()
        with self.assertRaises(AccessError):
            self.env['pi.catalog.line'].with_user(self.designer).create({'catalog_id': catalog.id, 'product_tmpl_id': candidate.id})
        with self.assertRaises(AccessError):
            catalog.with_user(self.designer).write({'state': 'released'})
