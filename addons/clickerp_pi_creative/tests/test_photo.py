"""Foto yang disetujui menjadi foto utama produk, dan galerinya dibaca dari Pustaka Aset."""
import base64
import io
from datetime import timedelta
from unittest.mock import patch

from lxml import etree
from PIL import Image

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib.photo import BadPhoto, shrink, whole
from .common import CreativeCommon, picture


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestMainPhoto(CreativeCommon):

    def setUp(self):
        super().setUp()
        self.mode('empty')

    def mode(self, value):
        """Pengaturannya milik ClickPublish; di sini cukup hasilnya."""
        patcher = patch.object(self.env.registry['product.template'], '_pi_photo_mode', lambda rec, company: value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def replace(self, asset, color):
        asset.with_user(self.designer).write({'datas': base64.b64encode(picture(color)).decode()})
        return self.approve_asset(asset)

    def test_approved_photo_fills_an_empty_product(self):
        product = self.make_product()
        asset = self.make_photo(product, approve=False)
        self.assertFalse(product.image_1920, 'draf tidak pernah menjadi foto produk')
        self.approve_asset(asset)
        self.assertTrue(product.image_1920)
        self.assertEqual((product.pi_photo_asset_id, product.pi_photo_version_id), (asset, asset.pi_approved_version_id))
        self.assertFalse(self.manager.has_group('product.group_product_manager'))
        with self.assertRaises(AccessError):
            product.with_user(self.manager).write({'image_1920': False})

    def test_photo_of_a_person_is_kept(self):
        product = self.make_product(image_1920=base64.b64encode(picture('red')).decode())
        before = product.image_1920.content
        self.make_photo(product)
        self.assertEqual(product.image_1920.content, before)
        self.assertFalse(product.pi_photo_asset_id)

    def test_new_version_follows_its_own_asset_only(self):
        product = self.make_product()
        asset = self.make_photo(product, 'red')
        first = product.image_1920.content
        other = self.make_photo(product, 'green')
        self.assertEqual(product.image_1920.content, first, 'sudah berfoto: foto kedua hanya masuk galeri')
        asset.with_user(self.designer).write({'datas': base64.b64encode(picture('blue')).decode()})
        self.assertEqual(product.image_1920.content, first, 'versi baru belum disetujui')
        self.approve_asset(asset)
        self.assertNotEqual(product.image_1920.content, first)
        self.assertEqual(product.pi_photo_version_id, asset.pi_approved_version_id)
        second = product.image_1920.content
        self.replace(other, 'black')
        self.assertEqual(product.image_1920.content, second)

    def test_hand_made_change_ends_the_link(self):
        product = self.make_product()
        asset = self.make_photo(product, 'red')
        product.image_1920 = base64.b64encode(picture('yellow')).decode()
        self.assertFalse(product.pi_photo_asset_id or product.pi_photo_version_id)
        mine = product.image_1920.content
        self.replace(asset, 'blue')
        self.assertEqual(product.image_1920.content, mine)
        product.product_variant_id.image_1920 = False
        self.replace(asset, 'green')
        self.assertEqual(product.pi_photo_asset_id, asset, 'fotonya sudah dikosongkan orang, jadi boleh diisi lagi')

    def test_always_and_never(self):
        product = self.make_product(company_id=self.company.id, image_1920=base64.b64encode(picture('red')).decode())
        mine = product.image_1920.content
        self.mode('never')
        asset = self.make_photo(product, 'green')
        bare = self.make_product('Tanpa Foto')
        self.make_photo(bare)
        self.assertEqual((product.image_1920.content, bool(bare.image_1920)), (mine, False))
        self.mode('always')
        self.replace(asset, 'blue')
        self.assertEqual(product.pi_photo_asset_id, asset)
        second = self.make_photo(product, 'black')
        self.assertEqual(product.pi_photo_asset_id, second)

    def test_photos_approved_together_keep_the_first_one(self):
        """Satu permintaan foto menghasilkan beberapa tampak. Yang diunggah lebih dulu yang menjadi foto utama."""
        self.mode('always')
        product = self.make_product()
        request = self.make_request(product, type='photo')
        request.with_user(self.designer).action_start()
        front = self.make_photo(product, 'red', approve=False, request=request)
        side = self.make_photo(product, 'green', approve=False, request=request)
        request.with_user(self.designer).action_submit_review()
        request.approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual((front | side).mapped('pi_creative_state'), ['approved', 'approved'])
        self.assertEqual(product.pi_photo_asset_id, front)

    def test_bad_files_never_stop_the_approval(self):
        broken = picture()[:900]
        cases = {'rusak': (broken, 'a.jpg'), 'bukan gambar': (b'%PDF-1.4 bukan foto', 'b.pdf'), 'tautan': (b'', 'c')}
        for label, (content, name) in cases.items():
            with self.subTest(label):
                product = self.make_product(f'Produk {label}')
                vals = {'type': 'url', 'url': 'https://foto.example.com/a', 'datas': False} if label == 'tautan' else {}
                asset = self.make_photo(product, content=content, name=name, **vals)
                self.assertEqual(asset.pi_creative_state, 'approved')
                self.assertFalse(product.image_1920)
                self.assertIn('belum terisi', ' '.join(asset.message_ids.mapped('body')))
        product = self.make_product('Produk raksasa')
        with patch('odoo.addons.clickerp_pi_creative.lib.photo.MAX_PIXELS', 1000):
            asset = self.make_photo(product)
        self.assertEqual((asset.pi_creative_state, bool(product.image_1920)), ('approved', False))

    def test_cut_files_are_told_from_whole_ones(self):
        for fmt in ('JPEG', 'PNG', 'WEBP', 'GIF'):
            content = picture(size=(900, 700), fmt=fmt)
            self.assertTrue(whole(content, fmt), fmt)
            shrink(content)
            if fmt != 'GIF':
                with self.assertRaises(BadPhoto, msg=fmt):
                    shrink(content[:len(content) * 2 // 3])
        shrink(picture() + b'video \xff\xda tempelan kamera')      # foto bergerak dari ponsel
        turned = io.BytesIO()
        exif = Image.Exif()
        exif[0x0112] = 6
        Image.new('RGB', (400, 200), 'red').save(turned, 'JPEG', exif=exif)
        self.assertEqual(Image.open(io.BytesIO(shrink(turned.getvalue())[0])).size, (200, 400), 'posisinya mengikuti kamera')

    def test_unexpected_failure_is_contained(self):
        product = self.make_product()
        with patch.object(self.env.registry['product.template'], '_pi_put_photo', side_effect=RuntimeError('penyimpanan penuh')), self.assertLogs('odoo.addons.clickerp_pi_creative.models.photo', 'ERROR'):
            asset = self.make_photo(product)
        self.assertEqual(asset.pi_creative_state, 'approved')

    def test_other_kinds_of_assets_do_not_touch_the_product(self):
        product = self.make_product()
        self.approve_asset(self.make_asset(product, name='Brosur.jpg', datas=base64.b64encode(picture()).decode()))
        self.assertFalse(product.image_1920)

    def test_retired_asset_leaves_the_photo_but_is_visible(self):
        product = self.make_product()
        asset = self.make_photo(product, 'red')
        asset.with_user(self.manager).action_pi_retire()
        self.assertTrue(product.image_1920)
        self.assertIn(product.name, ' '.join(asset.message_ids.mapped('body')))
        found = self.env['product.template'].with_user(self.designer).search([('pi_photo_asset_id.pi_creative_state', '=', 'retired')])
        self.assertIn(product, found)
        main = product.with_user(self.designer).action_pi_gallery()['main']
        self.assertEqual((main['source'], main['level']), ('asset', 'warning'))
        fresh = self.make_photo(product, 'green')
        self.assertEqual(product.pi_photo_asset_id, fresh, 'asal fotonya sudah ditarik, jadi penggantinya dipakai')

    def test_expired_rights_do_not_reach_the_product(self):
        product = self.make_product()
        self.make_photo(product, pi_usage_rights='stock', pi_usage_until=fields.Date.today() - timedelta(days=1))
        self.assertFalse(product.image_1920)
        self.assertFalse(product._publish_photos())

    def test_button_on_the_asset(self):
        product = self.make_product(image_1920=base64.b64encode(picture('red')).decode())
        asset = self.make_photo(product, 'green')
        with self.assertRaises(AccessError):
            asset.with_user(self.sales).action_pi_make_main_photo()
        asset.with_user(self.designer).action_pi_make_main_photo()
        self.assertEqual(product.pi_photo_asset_id, asset)
        draft = self.make_photo(product, 'blue', approve=False)
        with self.assertRaises(UserError):
            draft.with_user(self.designer).action_pi_make_main_photo()
        broken = self.make_photo(product, content=picture()[:900])
        with self.assertRaisesRegex(UserError, 'rusak'):
            broken.with_user(self.designer).action_pi_make_main_photo()

    def test_origin_cannot_be_forged(self):
        product, asset = self.make_product(), self.make_photo(self.make_product('Lain'))
        with self.assertRaises(AccessError):
            product.with_user(self.admin_product).write({'pi_photo_asset_id': asset.id})
        with self.assertRaises(AccessError):
            product.write({'pi_photo_order': [asset.id]})
        made = self.env['product.template'].with_context(default_pi_photo_asset_id=asset.id).create({'name': 'Titipan', 'pi_photo_version_id': asset.pi_approved_version_id.id})
        self.assertFalse(made.pi_photo_asset_id or made.pi_photo_version_id)
        self.assertFalse(product.copy({'name': 'Salinan Uji', 'pi_duplicate_reason': 'uji'}).pi_photo_asset_id)

    # ------------------------------------------------------------------ foto lama
    def test_old_photos_are_filled_on_demand(self):
        Product = self.env['product.template']
        self.mode('never')
        empty, own, broken = self.make_product('Kosong'), self.make_product('Punya', image_1920=base64.b64encode(picture('red')).decode()), self.make_product('Rusak')
        front, _side = self.make_photo(empty, 'green'), self.make_photo(empty, 'blue')
        self.make_photo(own, 'green')
        self.make_photo(broken, content=picture()[:900])
        waiting = Product._pi_photo_waiting(self.company)
        self.assertTrue(empty | broken <= waiting)
        self.assertNotIn(own, waiting)
        before = own.image_1920.content
        filled, failed = (empty | broken)._pi_fill_photos(self.company)
        self.assertEqual((filled, list(failed)), (empty, [broken]))
        self.assertIn('rusak', failed[broken])
        self.assertEqual((empty.pi_photo_asset_id, own.image_1920.content), (front, before))
        self.assertNotIn(empty, Product._pi_photo_waiting(self.company))


    def test_waiting_count_skips_what_can_never_be_used(self):
        Product = self.env['product.template']
        self.mode('never')
        link, paper, expired = self.make_product('Tautan'), self.make_product('Bukan Gambar'), self.make_product('Habis')
        self.make_photo(link, type='url', url='https://foto.example.com/a', datas=False)
        self.make_photo(paper, content=b'%PDF-1.4', name='x.pdf')
        self.make_photo(expired, pi_usage_rights='stock', pi_usage_until=fields.Date.today() - timedelta(days=1))
        self.assertFalse((link | paper | expired) & Product._pi_photo_waiting(self.company))
        huge = self.make_product('Raksasa')
        self.make_photo(huge)
        with patch('odoo.addons.clickerp_pi_creative.lib.photo.MAX_PIXELS', 1000):
            failed = huge._pi_fill_photos(self.company)[1]
        self.assertIn('megapiksel', failed[huge])

    # ------------------------------------------------------------------ foto buatan orang tidak hilang
    def saved(self, product):
        return self.env['ir.attachment'].search([('res_model', '=', 'product.template'), ('res_id', '=', product.id), ('res_field', '=', False)])

    def test_replaced_photo_of_a_person_is_saved_in_the_product_messages(self):
        self.mode('always')
        own = picture('red')
        for label in ('tombol', 'otomatis'):
            with self.subTest(label):
                product = self.make_product(f'Punya Orang {label}', company_id=self.company.id, image_1920=base64.b64encode(own).decode())
                before = product.image_1920.content
                if label == 'tombol':
                    self.mode('empty')
                asset = self.make_photo(product, 'green')
                if label == 'tombol':
                    self.assertFalse(self.saved(product))
                    product.with_user(self.designer).action_pi_gallery_main(asset.id)
                    self.mode('always')
                self.assertEqual(product.pi_photo_asset_id, asset)
                self.assertEqual(self.saved(product).raw.content, before)
                self.assertEqual(product.message_ids.attachment_ids, self.saved(product))
                self.assertFalse(product.product_document_count, 'tidak menjadi lampiran yang bisa ikut penawaran')
                self.make_photo(product, 'blue')
                self.assertEqual(len(self.saved(product)), 1, 'foto dari aset sudah tersimpan di asetnya')

    def test_copy_does_not_take_the_photo_of_an_asset(self):
        product = self.make_product()
        self.make_photo(product)
        self.assertFalse(product.copy({'name': 'Salinan Aset', 'pi_duplicate_reason': 'uji'}).image_1920)
        own = self.make_product('Punya Orang', image_1920=base64.b64encode(picture('red')).decode())
        self.assertTrue(own.copy({'name': 'Salinan Orang', 'pi_duplicate_reason': 'uji'}).image_1920)

    def test_shared_photo_is_shrunk_once(self):
        products = self.env['product.template'].union(*(self.make_product(f'Seri {n}') for n in range(3)))
        asset = self.make_photo(products, approve=False)
        with patch('odoo.addons.clickerp_pi_creative.models.photo.shrink', side_effect=shrink) as small:
            self.approve_asset(asset)
            self.assertEqual((small.call_count, products.pi_photo_asset_id), (1, asset))
            asset.with_user(self.designer).action_pi_make_main_photo()
            self.assertEqual(small.call_count, 2)

    # ------------------------------------------------------------------ antarperusahaan
    def test_other_company_does_not_replace_a_shared_photo(self):
        other = self.env['res.company'].create({'name': 'PT Sebelah Foto'})
        manager = self.env['res.users'].create({'name': 'Manajer Sebelah', 'login': 'pc_sebelah', 'company_id': other.id, 'company_ids': [(6, 0, other.ids)],
                                                'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'clickerp_pi_creative.group_pi_creative_manager')])]})
        self.mode('always')

        def theirs(products, color):
            asset = self.make_photo(products, color, approve=False, user=manager, company_id=other.id)
            self.assertEqual(asset.company_id, other)
            asset._creative_mark_approved(manager)
            return asset
        shared, own, bare = self.make_product('Bersama'), self.make_product('Foto Orang', image_1920=base64.b64encode(picture('red')).decode()), self.make_product('Kosong')
        mine = self.make_photo(shared, 'red')
        kept = own.image_1920.content
        first = theirs(shared | own | bare, 'green')
        self.assertEqual((shared.pi_photo_asset_id, own.image_1920.content, bare.pi_photo_asset_id), (mine, kept, first))
        mine.with_user(self.manager).action_pi_retire()
        theirs(shared, 'blue')
        self.assertEqual(shared.pi_photo_asset_id, mine, 'sudah berfoto, jadi menunggu orang')
        self.assertEqual(self.make_photo(shared, 'black'), shared.pi_photo_asset_id, 'perusahaannya sendiri tetap boleh')
        only = self.make_product('Khusus', company_id=self.company.id, image_1920=base64.b64encode(picture('red')).decode())
        self.assertEqual(self.make_photo(only, 'green'), only.pi_photo_asset_id)

    def test_button_only_touches_products_the_user_may_read(self):
        other = self.env['res.company'].create({'name': 'PT Tertutup Foto'})
        mine, hidden = self.make_product('Terbaca'), self.make_product('Tersembunyi', company_id=other.id)
        asset = self.make_photo(mine)
        internal(asset.sudo()).write({'company_id': False, 'pi_product_ids': [(4, hidden.id)]})
        mine.sudo().image_1920 = False
        asset.with_user(self.designer).action_pi_make_main_photo()
        self.assertEqual((mine.pi_photo_asset_id, bool(hidden.image_1920)), (asset, False))

    # ------------------------------------------------------------------ saringan di layar lain
    def test_filters_also_run_on_variants_and_stock_reports(self):
        bare, shown = self.make_product('Tanpa Foto Saring'), self.make_product('Berfoto Saring', image_1920=base64.b64encode(picture('red')).decode())
        views = [('product.template', 'product.product_template_search_view'), ('product.product', 'product.product_search_form_view'),
                 ('product.product', 'stock.stock_product_search_form_view'), ('product.product', 'stock.product_search_form_view_stock_report')]
        for model, xmlid in views:
            view = self.env.ref(xmlid, raise_if_not_found=False)
            if not view:
                continue
            Model = self.env[model].with_user(self.designer)
            arch = etree.fromstring(Model.get_view(view.id, 'search')['arch'])
            names = {node.get('name'): safe_eval(node.get('domain')) for node in arch.iter('filter') if (node.get('name') or '').startswith('pi_') and node.get('domain')}
            with self.subTest(xmlid):
                self.assertTrue({'pi_no_photo', 'pi_photo_retired'} <= set(names))
                for domain in names.values():
                    Model.search(domain, limit=1)
                found = Model.search([*names['pi_no_photo'], ('name', 'ilike', 'Foto Saring')]) | Model.search([*names['pi_no_photo'], ('name', 'ilike', 'Berfoto Saring')])
                self.assertEqual(found.mapped('name'), [bare.name])


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestGallery(CreativeCommon):

    def upload(self, name='Baru.png', content=None):
        return {'name': name, 'data': base64.b64encode(picture(fmt='PNG') if content is None else content).decode()}

    def test_order_and_main_photo(self):
        product = self.make_product()
        a, b, c = (self.make_photo(product, color, name=f'{color}.jpg') for color in ('red', 'green', 'blue'))
        self.assertEqual(product._publish_photos().document_id, a | b | c)
        gallery = product.with_user(self.designer)
        gallery.action_pi_gallery_sort([a.id, c.id, b.id])
        self.assertEqual(product._publish_photos().document_id.ids, [a.id, c.id, b.id])
        gallery.action_pi_gallery_main(b.id)
        photos = product._publish_photos()
        self.assertEqual(photos.document_id.ids, [b.id, a.id, c.id], 'yang utama selalu di depan')
        self.assertEqual(photos, (b | a | c).pi_approved_version_id)
        self.assertEqual([p['id'] for p in gallery.action_pi_gallery()['photos']], [b.id, a.id, c.id])
        self.assertEqual(product.pi_photo_asset_id, b)

    def test_only_approved_photos_are_published(self):
        product = self.make_product()
        photo = self.make_photo(product, 'red')
        self.make_photo(product, 'green', approve=False)
        self.make_photo(product, content=b'%PDF-1.4', name='x.pdf')
        self.approve_asset(self.make_asset(product))
        self.assertEqual(product._publish_photos(), photo.pi_approved_version_id)
        photo.with_user(self.manager).action_pi_retire()
        self.assertFalse(product._publish_photos())

    def test_upload_becomes_a_draft(self):
        product = self.make_product()
        product.with_user(self.designer).action_pi_gallery_upload([self.upload(), self.upload('Samping')])
        assets = self.env['clickerp.documents.document'].search([('pi_product_ids', 'in', product.id)])
        self.assertEqual(set(assets.mapped('pi_creative_state')), {'draft'})
        self.assertEqual((assets.pi_asset_type_id, set(assets.mapped('name'))), (self.type_photo, {'Baru.png', 'Samping.png'}))
        self.assertFalse(product.image_1920 or product._publish_photos())
        shown = product.with_user(self.designer).action_pi_gallery()
        self.assertEqual((len(shown['photos']), shown['drafts']), (2, 2))
        self.assertFalse(product.with_user(self.sales).action_pi_gallery()['photos'], 'draf hanya untuk tim Kreatif')
        product.with_user(self.designer).action_pi_gallery_submit()
        self.assertEqual(set(assets.mapped('pi_creative_state')), {'in_review'})

    def test_bad_upload_is_refused_with_a_reason(self):
        product = self.make_product().with_user(self.designer)
        for item in (self.upload('x.pdf', b'%PDF-1.4'), self.upload('x.svg', b'<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>'), self.upload('x.jpg', picture()[:900]), {'name': 'x.jpg', 'data': '***'}):
            with self.assertRaisesRegex(UserError, 'x'):
                product.action_pi_gallery_upload([item])

    def test_rights(self):
        product, other = self.make_product(), self.make_product('Lain')
        asset, stray = self.make_photo(product), self.make_photo(other)
        sales = product.with_user(self.sales)
        self.assertFalse(sales.action_pi_gallery()['can_edit'])
        self.assertEqual([p['id'] for p in sales.action_pi_gallery()['photos']], [asset.id])
        for call in (lambda: sales.action_pi_gallery_sort([asset.id]), lambda: sales.action_pi_gallery_main(asset.id), lambda: sales.action_pi_gallery_upload([self.upload()]), sales.action_pi_gallery_submit):
            with self.assertRaises(AccessError):
                call()
        plain = self.env['res.users'].create({'name': 'Karyawan Biasa', 'login': 'pc_biasa', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        shown = product.product_variant_id.with_user(plain).action_pi_gallery()
        self.assertEqual(([p['id'] for p in shown['photos']], shown['can_edit']), ([asset.id], False), 'tanpa peran PI pun fotonya terlihat')
        with self.assertRaises(UserError):
            product.with_user(self.designer).action_pi_gallery_main(stray.id)
        with self.assertRaises(AccessError):
            sales.action_pi_gallery_adopt()
        product.with_user(self.designer).action_pi_gallery_sort([stray.id, asset.id])
        self.assertEqual(product.pi_photo_order, [asset.id])

    def test_variant_screen_shows_the_same_gallery(self):
        product = self.make_product()
        asset = self.make_photo(product)
        variant = product.product_variant_id.with_user(self.designer)
        self.assertEqual([p['id'] for p in variant.action_pi_gallery()['photos']], [asset.id])
        for model in ('product.template', 'product.product'):
            self.assertIn('pi_photo_gallery', self.env[model].with_user(self.sales).get_view(view_type='form')['arch'])

    def test_two_companies(self):
        product = self.make_product()
        mine = self.make_photo(product, 'red')
        other_company = self.env['res.company'].create({'name': 'Perusahaan Kedua'})
        designer = self.env['res.users'].create({'name': 'Desainer Kedua', 'login': 'pc_designer_2', 'company_id': other_company.id, 'company_ids': [(6, 0, other_company.ids)],
                                                 'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'clickerp_pi_creative.group_pi_creative_manager')])]})
        there = product.with_user(designer)
        self.assertFalse(there.action_pi_gallery()['photos'], 'aset perusahaan lain tidak terlihat')
        there.action_pi_gallery_upload([self.upload()])
        theirs = self.env['clickerp.documents.document'].search([('pi_product_ids', 'in', product.id)]) - mine
        self.assertEqual(theirs.company_id, other_company)
        there.action_pi_gallery_sort([theirs.id])
        self.assertFalse(product._publish_photos(other_company))
        self.assertEqual(product._publish_photos(self.company).document_id, mine)
        only_here = self.make_product('Khusus', company_id=self.company.id)
        self.assertFalse(only_here._pi_photo_fits(theirs), 'produk khusus satu perusahaan tidak memakai foto perusahaan lain')

    def test_only_drafts_are_submitted_together(self):
        product = self.make_product()
        refused = self.make_photo(product, 'red', approve=False)
        refused.with_user(self.designer).action_pi_submit_asset()
        refused.pi_approval_request_id.with_user(self.manager).action_refuse('Buram')
        gallery = product.with_user(self.designer)
        self.assertEqual((refused.pi_creative_state, gallery.action_pi_gallery()['drafts']), ('rejected', 0))
        draft = self.make_photo(product, 'green', approve=False)
        self.assertEqual(gallery.action_pi_gallery_submit(), 1)
        self.assertEqual((refused.pi_creative_state, draft.pi_creative_state), ('rejected', 'in_review'))

    def test_note_tells_trash_expiry_and_retirement_apart(self):
        product = self.make_product()
        asset = self.make_photo(product)
        note = lambda: product.with_user(self.designer).action_pi_gallery()['main']['note']
        self.assertFalse(note())
        internal(asset.sudo()).write({'pi_usage_until': fields.Date.today() - timedelta(days=1)})
        self.assertIn('hak guna', note().lower())
        self.assertTrue(product.with_user(self.designer).action_pi_gallery()['photos'][0]['problem'])
        internal(asset.sudo()).write({'pi_usage_until': False})
        asset.sudo().active = False
        self.assertIn('sampah', note())
        self.assertNotIn('ditarik', note())
        asset.sudo().active = True
        asset.with_user(self.manager).action_pi_retire()
        self.assertIn('ditarik', note())

    # ------------------------------------------------------------------ foto yang dipasang langsung
    def test_photo_of_a_person_can_be_submitted_from_the_gallery(self):
        product = self.make_product('Difoto Orang', image_1920=base64.b64encode(picture('red')).decode())
        before, gallery = product.image_1920.content, product.with_user(self.designer)
        main = gallery.action_pi_gallery()['main']
        self.assertEqual((main['source'], bool(main['src']), main['adoptable']), ('person', True, True))
        self.assertFalse(product.with_user(self.sales).action_pi_gallery()['main']['adoptable'])
        asset = self.env['clickerp.documents.document'].browse(gallery.action_pi_gallery_adopt())
        self.assertEqual((asset.pi_creative_state, asset.pi_product_ids, asset.pi_asset_type_id, asset.datas.content), ('draft', product, self.type_photo, before))
        self.assertFalse(product._publish_photos(), 'tetap menunggu persetujuan')
        self.assertFalse(gallery.action_pi_gallery()['main']['adoptable'])
        with self.assertRaises(UserError):
            gallery.action_pi_gallery_adopt()
        self.approve_asset(asset)
        self.assertEqual((product.pi_photo_asset_id, product.image_1920.content), (asset, before), 'gambarnya sama, jadi cukup asalnya yang dicatat')
        self.assertFalse(self.env['ir.attachment'].search([('res_model', '=', 'product.template'), ('res_id', '=', product.id), ('res_field', '=', False)]))
        self.assertEqual(product._publish_photos().document_id, asset)
        with self.assertRaises(UserError):
            self.make_product('Kosong').with_user(self.designer).action_pi_gallery_adopt()
