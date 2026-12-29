"""Yang disetujui tetap yang disetujui: tautan, daftar produk, dan versi berkasnya."""
import base64
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestAssetLock(CreativeCommon):

    def submitted(self, products, **vals):
        asset = self.make_asset(products, **vals)
        asset.with_user(self.designer).action_pi_submit_asset()
        return asset

    def approved(self, products, **vals):
        asset = self.submitted(products, **vals)
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(asset.pi_creative_state, 'approved')
        return asset

    def link(self, **vals):
        return {'type': 'url', 'url': 'https://video.example.com/a', 'datas': False, 'name': 'Video', **vals}

    # ------------------------------------------------------------------ tautan
    def test_new_link_returns_to_draft(self):
        asset = self.approved(self.make_product(), **self.link())
        asset.with_user(self.designer).url = 'https://video.example.com/a'
        self.assertEqual(asset.pi_creative_state, 'approved', 'alamat yang sama bukan perubahan')
        asset.with_user(self.designer).url = 'https://video.example.com/b'
        self.assertEqual((asset.pi_creative_state, asset.pi_approved_by), ('draft', self.env['res.users']))

    def test_link_is_locked_in_review_and_when_retired(self):
        asset = self.submitted(self.make_product(), **self.link())
        with self.assertRaises(UserError):
            asset.with_user(self.designer).url = 'https://video.example.com/b'
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        asset.with_user(self.manager).action_pi_retire()
        with self.assertRaises(UserError):
            asset.with_user(self.designer).url = 'https://video.example.com/b'

    def test_only_the_creative_team_changes_the_link(self):
        asset = self.approved(self.make_product(), **self.link())
        asset.sudo().access_internal = 'edit'
        with self.assertRaises(AccessError):
            asset.with_user(self.sales).url = 'https://video.example.com/b'

    # ------------------------------------------------------------------ daftar produk
    def test_new_product_list_returns_to_draft(self):
        a, b = self.make_product('Seri A'), self.make_product('Seri B')
        asset = self.approved(a)
        asset.with_user(self.designer).pi_product_ids = [(6, 0, a.ids)]
        self.assertEqual(asset.pi_creative_state, 'approved', 'daftar yang sama bukan perubahan')
        asset.with_user(self.designer).pi_product_ids = [(4, b.id)]
        self.assertEqual(asset.pi_creative_state, 'draft')
        asset.with_user(self.designer).action_pi_submit_asset()
        with self.assertRaises(UserError):
            asset.with_user(self.designer).pi_product_ids = [(5, 0, 0)]

    def test_system_may_still_fill_products(self):
        a, b = self.make_product('Seri A'), self.make_product('Seri B')
        asset = self.approved(a)
        internal(asset.sudo()).write({'pi_product_ids': [(3, a.id), (4, b.id)]})
        self.assertEqual((asset.pi_creative_state, asset.pi_product_ids), ('approved', b))
        internal(asset.sudo()).write({'pi_product_ids': [(5, 0, 0)]})
        asset.sudo().write({'pi_product_ids': [(6, 0, a.ids)]})
        self.assertEqual(asset.pi_creative_state, 'approved')

    def test_asset_of_a_finished_request_can_be_submitted_again(self):
        request = self.make_request(self.make_product('Seri A'))
        asset = self.approve_request_flow(request)
        request.with_user(self.designer).action_deliver()
        asset.with_user(self.designer).pi_product_ids = [(4, self.make_product('Seri B').id)]
        self.assertEqual(asset.pi_creative_state, 'draft')
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(asset.pi_creative_state, 'approved')

    # ------------------------------------------------------------------ versi berkas
    def test_approved_file_version_is_immune(self):
        product = self.make_product()
        asset = self.approved(product)
        version = asset.pi_approved_version_id
        document_manager = self.env['res.users'].create({'name': 'Pengelola Dokumen', 'login': 'pc_docs', 'group_ids': [(6, 0, [
            self.env.ref(g).id for g in ('base.group_user', 'clickerp_documents.group_documents_manager')])]})
        for user in (self.designer, document_manager):
            with self.assertRaises(UserError):
                version.with_user(user).write({'datas': base64.b64encode(b'diganti').decode()})
            with self.assertRaises(UserError):
                version.with_user(user).unlink()
        asset.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-baru').decode()})
        with self.assertRaises(UserError):
            version.with_user(self.designer).unlink()
        draft = asset.version_ids - version
        draft.with_user(self.designer).unlink()
        self.assertFalse(draft.exists(), 'versi yang belum pernah disetujui bebas dirapikan')

    def test_deleting_the_document_does_not_drop_the_proof(self):
        asset = self.approved(self.make_product())
        with self.assertRaises(UserError):
            asset.with_user(self.designer).unlink()
        plain = self.make_asset(self.make_product('Lain'))
        (asset | plain).sudo().active = False
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_documents_document SET trash_date = '2020-01-01' WHERE id IN %s", [tuple((asset | plain).ids)])
        self.env.invalidate_all()
        self.env['clickerp.documents.folder']._cron_purge_trash()
        self.assertTrue(asset.exists())
        self.assertFalse(plain.exists(), 'pembersihan sampah tetap berjalan untuk yang lain')

    # ------------------------------------------------------------------ produk dari permintaan
    def test_asset_gets_products_from_its_request(self):
        a, b = self.make_product('Seri A'), self.make_product('Seri B')
        many, request = self.make_request(a | b), self.make_request(a)
        self.assertFalse(self.make_asset(self.env['product.template'], request=many).pi_product_ids, 'banyak produk: pembuatnya yang memilih')
        self.assertNotIn('default_pi_product_ids', many.action_open_assets()['context'])
        self.assertEqual(request.action_open_assets()['context']['default_pi_product_ids'], [(6, 0, a.ids)])
        asset = self.make_asset(self.env['product.template'], request=request)
        self.assertEqual(asset.pi_product_ids, a)
        self.assertEqual(self.make_asset(b, request=request).pi_product_ids, b, 'pilihan orang tidak ditimpa')
        from_screen = self.env['clickerp.documents.document'].with_user(self.designer).with_context(default_pi_request_id=request.id).create(
            {'name': 'Foto.jpg', 'folder_id': self.folder.id, 'pi_asset_type_id': self.type_photo.id})
        self.assertEqual(from_screen.pi_product_ids, a)

    def _old_asset(self, products, days=0, **vals):
        asset = self.make_asset(self.env['product.template'], request=self.make_request(products), **vals)
        internal(asset.sudo()).write({'pi_product_ids': [(5, 0, 0)], 'pi_creative_state': 'approved'})
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_documents_version SET create_date = create_date - interval '1 day' * %s WHERE document_id = %s", [days, asset.id])
        self.env.invalidate_all()
        return asset

    def test_old_assets_are_filled_only_when_it_is_certain(self):
        revised, calm, other = self.make_air_product('Direvisi'), self.make_product('Tenang'), self.make_product('Lain')
        sure, many = self._old_asset(calm), self._old_asset(calm | other)
        before = self._old_asset(revised, days=5)
        photo = self._old_asset(revised, days=5, asset_type=self.type_photo, name='Foto.jpg')
        self.spec(revised, self.attr_speed, value_min=0.4, value_max=30)
        after = self._old_asset(revised, days=-1)
        assets = sure | many | before | photo | after
        self.assertEqual(assets._pi_fill_products(), sure | photo | after)
        self.assertEqual([a.pi_product_ids for a in (sure, photo, after)], [calm, revised, revised])
        self.assertFalse((many | before).pi_product_ids, 'dilengkapi orang')
        self.assertEqual(set(assets.mapped('pi_creative_state')), {'approved'})
        unfilled = self.env['clickerp.documents.document'].search([('id', 'in', assets.ids), ('pi_product_ids', '=', False), ('pi_creative_state', '!=', 'retired')])
        self.assertEqual(unfilled, many | before)
        self.assertIn('name="no_product"', self.env['clickerp.documents.document'].get_view(self.env.ref('clickerp_pi_creative.view_pi_asset_search').id, 'search')['arch'])

    # ------------------------------------------------------------------ status tidak bisa disusupkan
    def forged(self, model, **defaults):
        return self.env[model].with_user(self.designer).with_context(**{f'default_{k}': v for k, v in defaults.items()})

    def test_status_from_the_screen_is_ignored(self):
        product = self.make_product()
        file = {'name': 'x.pdf', 'folder_id': self.folder.id, 'datas': base64.b64encode(b'x').decode()}
        asset = self.forged('clickerp.documents.document', pi_creative_state='approved', pi_approved_by=self.designer.id).create(
            {**file, 'pi_asset_type_id': self.type_brochure.id, 'pi_product_ids': [(6, 0, product.ids)]})
        self.assertEqual((asset.pi_creative_state, asset.pi_approved_by.id), ('draft', False))
        version = self.forged('clickerp.documents.version', pi_approved=True).sudo().create({'document_id': asset.id, 'name': 'v'})
        self.assertFalse(version.pi_approved)
        request = self.forged('pi.creative.request', state='approved', commercial_dependency='none', revision_count=7).create({'title': 'x', 'type': 'graphic'})
        self.assertEqual((request.state, request.commercial_dependency, request.revision_count), ('new', 'technical_only', 0))
        brief = self.forged('pi.creative.brief', state='ready').create({'request_id': request.id})
        self.assertEqual((brief.state, brief.revision), ('draft', 2))
        claim = self.forged('pi.creative.claim', verified=True, verified_by=self.designer.id).create({'brief_id': brief.id, 'text': 'Paling akurat'})
        self.assertFalse(claim.verified or claim.verified_by)
        catalog = self.forged('pi.catalog', state='released', released_by=self.designer.id).create({'title': 'x'})
        self.assertEqual((catalog.state, catalog.released_by.id), ('draft', False))
        comment = self.forged('pi.asset.comment', state='resolved').create({'document_id': asset.id, 'body': 'x'})
        self.assertEqual(comment.state, 'open')

    def test_document_turned_asset_starts_as_draft(self):
        document = self.env['clickerp.documents.document'].with_user(self.designer).create({'name': 'x.pdf', 'folder_id': self.folder.id})
        internal(document.sudo()).write({'pi_creative_state': 'approved'})      # sisa dari sebelum celahnya ditutup
        document.write({'pi_asset_type_id': self.type_brochure.id, 'pi_product_ids': [(6, 0, self.make_product().ids)], 'datas': base64.b64encode(b'x').decode()})
        self.assertEqual(document.pi_creative_state, 'draft')

    # ------------------------------------------------------------------ peristiwa dan syarat produk
    def test_every_approval_is_announced(self):
        asset = self.approved(self.make_product(), **self.link())
        events = self.env['clickerp.domain.event'].search([('code', '=', 'pi.asset.approved'), ('res_id', '=', asset.id)])
        asset.with_user(self.designer).url = 'https://video.example.com/b'
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(len(self.env['clickerp.domain.event'].search([('code', '=', 'pi.asset.approved'), ('res_id', '=', asset.id)])), len(events) + 1)

    def test_product_is_optional_where_the_request_says_so(self):
        Request = self.env.registry['pi.creative.request']
        request = self.env['pi.creative.request'].with_user(self.designer).create({'title': 'Spanduk', 'type': 'graphic', 'assignee_id': self.designer.id})
        request.brief_id.write({'audience': 'Pengunjung', 'key_message': 'Selamat datang'})
        with self.assertRaisesRegex(UserError, 'produk'):
            request.brief_id.action_mark_ready()
        with patch.object(Request, '_needs_product', lambda rec: False):
            request.brief_id.action_mark_ready()
            self.assertFalse(request._start_blockers())
            asset = self.approve_request_flow(request)
            asset.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-baru').decode()})
            asset.with_user(self.designer).action_pi_submit_asset()
            self.assertEqual(asset.pi_creative_state, 'in_review')
        self.assertTrue(request._start_blockers())
