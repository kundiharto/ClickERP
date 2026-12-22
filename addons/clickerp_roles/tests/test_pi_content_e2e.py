"""Ujung ke ujung Fase 6: aset kreatif disetujui → konten ber-harga → terbit → harga berganti → diperbarui → terbit ulang."""
from odoo.tests import tagged

from odoo.addons.clickerp_pi_content.tests.common import ContentCommon


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiContentE2E(ContentCommon):

    def test_priced_content_lifecycle_across_modules(self):
        product = self.make_product('Anemometer E2E')
        offer = self.priced(product)
        asset = self.make_asset(product)
        asset.with_user(self.designer).action_pi_embed_active_versions()
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()

        content = self.content(product, title='Penawaran anemometer', asset_ids=[(6, 0, asset.ids)])
        _version, publication = self.publish(content, body='<p>Harga Rp 1.000</p>', offers=offer)
        self.assertEqual(publication.state, 'published')

        newer = self.priced(product, price=1500.0)
        self.process_events()          # aset dipensiunkan oleh Studio Kreatif, konten ditandai oleh modul Konten
        self.process_events()
        self.assertEqual(asset.pi_creative_state, 'retired')
        self.assertEqual((content.state, publication.state), ('update_needed', 'stale'))

        content.with_user(self.writer).action_new_version()
        content.with_user(self.writer).asset_ids = [(5, 0, 0)]
        self.approve(content, body='<p>Harga Rp 1.500</p>', offers=newer)
        publication.with_user(self.writer).action_publish_latest()
        replacement = content.publication_ids.filtered(lambda p: p.state == 'scheduled')
        replacement.with_user(self.writer).action_publish()
        self.assertEqual((replacement.state, content.state), ('published', 'published'))
        self.assertIn(replacement.url, str(self.env['pi.product.360'].with_user(self.sales).get_tab(product.id, 'digital')))
