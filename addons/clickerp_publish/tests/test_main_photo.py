import base64

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_creative.tests.common import picture

from .common import PublishCommon


@tagged('post_install', '-at_install', 'clickerp_publish')
class TestMainPhotoPolicy(PublishCommon):

    def test_default_fills_only_empty_products(self):
        self.assertEqual(self.policy.photo_mode, 'empty')
        bare, own = self.make_product('Kosong'), self.make_product('Punya Foto', image_1920=base64.b64encode(picture('red')).decode())
        before = own.image_1920.content
        asset, _other = self.make_photo(bare), self.make_photo(own, 'green')
        self.assertEqual((bare.pi_photo_asset_id, own.image_1920.content), (asset, before))

    def test_setting_is_followed_per_company(self):
        self.policy.with_user(self.manager).photo_mode = 'never'
        product = self.make_product(company_id=self.company.id)
        asset = self.make_photo(product)
        self.assertFalse(product.image_1920)
        other = self.env['res.company'].create({'name': 'PT Kedua Foto'})
        self.assertEqual(self.env['clickerp.publish.policy']._for(other).photo_mode, 'empty')
        self.assertEqual((product._pi_photo_mode(self.company), product._pi_photo_mode(other)), ('never', 'empty'))
        self.policy.photo_mode = 'always'
        product.image_1920 = base64.b64encode(picture('red')).decode()
        asset.with_user(self.designer).write({'datas': base64.b64encode(picture('blue')).decode()})
        self.approve_asset(asset)
        self.assertEqual(product.pi_photo_asset_id, asset)

    def test_old_photos_are_counted_and_filled_by_a_manager(self):
        self.policy.photo_mode = 'never'
        policy = self.policy.with_user(self.manager)
        start = policy.photo_waiting_count
        products = self.make_product('Lama A') | self.make_product('Lama B')
        for product in products:
            self.make_photo(product)
        own = self.make_product('Punya Orang', image_1920=base64.b64encode(picture('red')).decode())
        before = own.image_1920.content
        self.make_photo(own, 'green')
        policy.invalidate_recordset(['photo_waiting_count'])
        self.assertEqual(policy.photo_waiting_count, start + 2)
        self.assertFalse(any(products.mapped('image_1920')), 'tidak ada yang terisi sebelum tombolnya ditekan')
        for user in (self.editor, self.designer, self.sales):
            with self.assertRaises(AccessError):
                self.policy.with_user(user).action_fill_photos()
        result = policy.action_fill_photos()
        self.assertTrue(all(products.mapped('image_1920')))
        self.assertEqual(own.image_1920.content, before)
        self.assertIn('2', result['params']['message'])
        policy.invalidate_recordset(['photo_waiting_count'])
        self.assertEqual(policy.photo_waiting_count, start)
