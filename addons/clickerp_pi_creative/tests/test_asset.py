import base64

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestAsset(CreativeCommon):

    def standalone_approved(self, products, **vals):
        asset = self.make_asset(products, **vals)
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        return asset

    def test_one_asset_many_products_and_one_product_many_assets(self):
        a, b = self.make_product('Seri A'), self.make_product('Seri B')
        series = self.make_asset(a | b)
        single = self.make_asset(a, asset_type=self.type_photo, name='Foto A.jpg')
        self.env.invalidate_all()
        self.assertEqual(series.pi_product_ids, a | b)
        self.assertEqual(self.env['clickerp.documents.document'].search([('pi_product_ids', 'in', a.id)]), series | single)
        self.assertEqual(a.pi_asset_count, 2)
        self.assertEqual(b.pi_asset_count, 1)

    def test_standalone_asset_approval_and_new_file_version_resets_to_draft(self):
        product = self.make_product()
        asset = self.standalone_approved(product)
        self.assertEqual(asset.pi_creative_state, 'approved')
        self.assertEqual(asset.pi_approved_version_id, asset.version_ids)
        asset.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-uji-2').decode()})
        self.assertEqual(asset.version_count, 2)
        self.assertEqual(asset.pi_creative_state, 'draft', 'versi file baru harus disetujui ulang')
        self.assertFalse(asset.pi_approved_version_id)

    def test_asset_in_review_is_locked_and_requester_cannot_approve(self):
        product = self.make_product()
        asset = self.make_asset(product)
        asset.with_user(self.designer).action_pi_submit_asset()
        with self.assertRaises(UserError):
            asset.with_user(self.designer).write({'datas': base64.b64encode(b'ganti').decode()})
        with self.assertRaises(UserError):
            asset.with_user(self.designer).write({'pi_asset_type_id': self.type_photo.id})
        with self.assertRaises(UserError):
            asset.pi_approval_request_id.with_user(self.designer).action_approve()

    def test_request_linked_asset_cannot_be_submitted_alone(self):
        product = self.make_product()
        request = self.make_request(product)
        asset = self.make_asset(product, request=request)
        with self.assertRaises(UserError):
            asset.with_user(self.designer).action_pi_submit_asset()

    def test_priced_asset_retires_when_version_is_superseded(self):
        product = self.make_product()
        v1 = self.make_version(product, approve=True)
        asset = self.make_asset(product, name='Daftar Harga.pdf')
        asset.with_user(self.designer).action_pi_embed_active_versions()
        self.assertEqual(asset.pi_offer_version_ids, v1)
        self.assertTrue(asset.pi_priced)
        self.assertIn('V1', asset.pi_priced_label)
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(asset.pi_creative_state, 'approved')
        self.make_version(product, price=1500.0, approve=True)
        self.assertEqual(v1.state, 'superseded')
        self.process_events()
        self.assertEqual(asset.pi_creative_state, 'retired')
        self.assertIn('digantikan', asset.pi_retired_reason)
        self.process_events()      # idempoten
        self.assertEqual(self.env['pi.decision'].search_count([('subject_model', '=', asset._name), ('subject_id', '=', asset.id), ('decision_type', '=', 'asset_retired')]), 1)
        with self.assertRaises(UserError):
            asset.with_user(self.designer).write({'datas': base64.b64encode(b'x').decode()})
        asset.with_user(self.designer).action_pi_reopen()
        self.assertEqual(asset.pi_creative_state, 'draft')
        self.assertFalse(asset.pi_offer_version_ids, 'versi usang dilepas supaya aset menyematkan versi baru')

    def test_priced_asset_retires_when_version_expires_by_time(self):
        product = self.make_product()
        version = self.make_version(product, approve=True)
        asset = self.make_asset(product)
        asset.with_user(self.designer).action_pi_embed_active_versions()
        self.shift(version, 'selling_price', -10, -1)
        self.shift(version, 'product_offer', -10, -1)
        self.env['pi.offer.version']._sync_lifecycle(self.env.cr.now())
        self.process_events()
        self.assertEqual(version.state, 'expired')
        self.assertEqual(asset.pi_creative_state, 'retired')
        self.assertIn('berakhir', asset.pi_retired_reason)

    def test_priced_asset_cannot_embed_without_active_version_or_be_submitted_stale(self):
        product = self.make_product()
        asset = self.make_asset(product)
        with self.assertRaises(UserError):
            asset.with_user(self.designer).action_pi_embed_active_versions()
        version = self.make_version(product, approve=True)
        asset.with_user(self.designer).action_pi_embed_active_versions()
        self.make_version(product, price=900.0, approve=True)      # versi lama diganti
        with self.assertRaises(UserError):
            asset.with_user(self.designer).action_pi_submit_asset()
        self.assertTrue(version)

    def test_spec_change_flags_sensitive_assets_only_and_resolves(self):
        product = self.make_air_product()
        brochure = self.make_asset(product)
        photo = self.make_asset(product, asset_type=self.type_photo, name='Foto.jpg')
        retired = self.make_asset(product, name='Lama.pdf')
        internal(retired).write({'pi_creative_state': 'retired'})
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        self.assertTrue(brochure.pi_spec_stale)
        self.assertEqual(brochure.pi_spec_stale_revision, product.pi_spec_revision)
        self.assertFalse(photo.pi_spec_stale, 'foto polos tidak memuat informasi teknis')
        self.assertFalse(retired.pi_spec_stale)
        impacts = self.env['pi.spec.impact'].search([('res_model', '=', brochure._name), ('res_id', '=', brochure.id)])
        self.assertEqual(len(impacts), 1)
        self.process_events()
        self.assertEqual(self.env['pi.spec.impact'].search_count([('res_model', '=', brochure._name)]), 1, 'idempoten')
        with self.assertRaises(UserError):
            photo.with_user(self.designer).action_pi_spec_reviewed()
        brochure.with_user(self.designer).action_pi_spec_reviewed()
        self.assertFalse(brochure.pi_spec_stale)
        self.assertEqual(impacts.state, 'done')

    def test_spec_flag_cleared_by_acknowledging_impact_and_by_new_file(self):
        product = self.make_air_product()
        a = self.make_asset(product)
        b = self.make_asset(product, name='B.pdf')
        spec = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        impact = self.env['pi.spec.impact'].search([('res_model', '=', a._name), ('res_id', '=', a.id)])
        impact.with_user(self.designer).action_done()
        self.assertFalse(a.pi_spec_stale)
        b.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-baru').decode()})
        self.assertFalse(b.pi_spec_stale)
        spec.write({'value_max': 31})
        self.process_events()
        self.assertTrue(a.pi_spec_stale, 'revisi baru → penandaan baru')
        self.assertEqual(self.env['pi.spec.impact'].search_count([('res_model', '=', a._name), ('res_id', '=', a.id)]), 2)

    def test_asset_built_after_the_revision_is_not_flagged(self):
        product = self.make_air_product()
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        late = self.make_asset(product, name='Sesudah.pdf')
        self.env.cr.execute("UPDATE clickerp_documents_document SET create_date = create_date + interval '1 hour' WHERE id = %s", [late.id])
        self.env['clickerp.documents.document'].invalidate_model(['create_date'])
        self.process_events()
        self.assertFalse(late.pi_spec_stale)

    def test_rights_are_optional_but_warn(self):
        product = self.make_product()
        asset = self.make_asset(product)
        self.assertIn('Hak guna belum dicatat', asset.pi_rights_warning)
        asset.with_user(self.designer).write({'pi_usage_rights': 'own'})
        self.assertFalse(asset.pi_rights_warning)
        asset.with_user(self.designer).write({'pi_usage_rights': 'supplier_license', 'pi_usage_until': '2020-01-01'})
        self.assertIn('berakhir', asset.pi_rights_warning)
        self.standalone_approved(product)      # tidak diblokir walau hak guna kosong (DK-16)

    def test_asset_state_cannot_be_forged_and_non_creative_cannot_edit_assets(self):
        product = self.make_product()
        asset = self.make_asset(product)
        with self.assertRaises(AccessError):
            asset.with_user(self.designer).write({'pi_creative_state': 'approved'})
        with self.assertRaises(AccessError):
            asset.with_user(self.sales).write({'datas': base64.b64encode(b'x').decode()})
        with self.assertRaises(AccessError):
            asset.with_user(self.sales).write({'pi_product_ids': [(5, 0, 0)]})
        forged = self.env['clickerp.documents.document'].with_user(self.designer).create({
            'name': 'x.pdf', 'folder_id': self.folder.id, 'pi_asset_type_id': self.type_brochure.id, 'pi_creative_state': 'approved'})
        self.assertEqual(forged.pi_creative_state, 'draft')
        with self.assertRaises(AccessError):
            asset.with_user(self.designer).action_pi_retire()
        asset.with_user(self.manager).action_pi_retire()
        self.assertEqual(asset.pi_creative_state, 'retired')
