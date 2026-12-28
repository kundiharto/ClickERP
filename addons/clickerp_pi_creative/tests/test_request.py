from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestRequest(CreativeCommon):

    def test_dependency_is_detected_from_the_brief_and_cannot_be_lowered(self):
        product = self.make_product()
        plain = self.make_request(product)
        self.assertEqual(plain.commercial_dependency, 'technical_only')
        priced = self.make_request(product, message='Promo diskon 10% harga spesial')
        self.assertEqual(priced.commercial_dependency, 'price')
        terms = self.make_request(product, message='Garansi 2 tahun resmi')
        self.assertEqual(terms.commercial_dependency, 'warranty_terms')
        photo = self.make_request(product, type='photo')
        self.assertEqual(photo.commercial_dependency, 'none')
        priced.with_user(self.designer).write({'dependency_manual': 'none'})
        self.assertEqual(priced.commercial_dependency, 'price', 'ketergantungan manual tidak dapat menurunkan hasil deteksi')
        plain.with_user(self.designer).write({'dependency_manual': 'warranty_terms'})
        self.assertEqual(plain.commercial_dependency, 'warranty_terms', 'manual dapat menaikkan')

    def test_material_without_price_starts_after_technical_approval_only(self):
        candidate = self.candidate()
        request = self.make_request(candidate)
        self.assertIn('belum lulus persetujuan teknis', request.blocker)
        with self.assertRaises(UserError):
            request.with_user(self.designer).action_start()
        product = self.make_product('Produk Siap Teknis')            # status master aktif, belum ada harga
        brochure = self.make_request(product)
        self.assertFalse(brochure.blocker)
        brochure.with_user(self.designer).action_start()
        self.assertEqual(brochure.state, 'in_production')
        self.assertFalse(brochure.offer_version_ids, 'tanpa harga tidak ada versi tersemat')

    def test_photo_may_start_with_sample_even_if_product_not_approved(self):
        candidate = self.candidate('Kandidat Foto')
        photo = self.make_request(candidate, type='photo')
        self.assertIn('sampel', photo.blocker)
        photo.with_user(self.designer).write({'sample_available': True})
        self.assertFalse(photo.blocker)
        photo.with_user(self.designer).action_start()
        self.assertEqual(photo.state, 'in_production')

    def test_priced_material_waits_for_active_offer_and_pins_the_version(self):
        product = self.make_product()
        request = self.make_request(product, message='Daftar harga terbaru')
        self.assertEqual(request.commercial_dependency, 'price')
        self.assertIn('Menunggu harga disetujui', request.blocker)
        with self.assertRaises(UserError):
            request.with_user(self.designer).action_start()
        version = self.make_version(product, approve=True)
        self.assertEqual(version.state, 'active')
        request.invalidate_recordset()
        self.assertFalse(request.blocker)
        request.with_user(self.designer).action_start()
        self.assertEqual(request.offer_version_ids, version)

    def test_warranty_material_needs_warranty_on_the_active_version(self):
        product = self.make_product()
        self.make_version(product, approve=True, warranty_months=0)
        request = self.make_request(product, message='Garansi resmi 1 tahun')
        self.assertIn('belum memuat garansi', request.blocker)

    def test_full_flow_with_separation_of_duties(self):
        product = self.make_product()
        request = self.make_request(product)
        request.with_user(self.designer).action_start()
        with self.assertRaises(UserError):
            request.with_user(self.designer).action_submit_review()       # belum ada aset
        asset = self.make_asset(product, request=request)
        self.assertEqual(asset.pi_creative_state, 'draft')
        request.with_user(self.designer).action_submit_review()
        self.assertEqual(request.state, 'review')
        self.assertEqual(asset.pi_creative_state, 'in_review')
        approvers = request.approval_request_id.approver_ids.user_id
        self.assertIn(self.manager, approvers)
        self.assertIn(self.manager2, approvers)
        self.assertNotIn(self.designer, approvers, 'penyetuju = Manajer Kreatif selain pelaksana/pengaju')
        with self.assertRaises(UserError):
            request.approval_request_id.with_user(self.designer).action_approve()
        request.approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertEqual(asset.pi_creative_state, 'approved')
        self.assertEqual(asset.pi_approved_by, self.manager)
        self.assertTrue(asset.pi_approved_version_id)
        request.with_user(self.designer).action_deliver()
        self.assertEqual(request.state, 'delivered')
        decisions = self.env['pi.decision'].search([('subject_model', '=', 'pi.creative.request'), ('subject_id', '=', request.id)])
        self.assertEqual(decisions.outcome, 'approved')

    def test_requester_who_is_also_the_producer_cannot_approve_even_as_manager(self):
        product = self.make_product()
        request = self.make_request(product, user=self.manager, assignee_id=self.manager.id)
        request.with_user(self.manager).action_start()
        self.make_asset(product, user=self.manager, request=request)
        request.with_user(self.manager).action_submit_review()
        approvers = request.approval_request_id.approver_ids.user_id
        self.assertIn(self.manager2, approvers)
        self.assertNotIn(self.manager, approvers, 'pelaksana/pengaju dikeluarkan dari daftar penyetuju walau ia manajer')
        with self.assertRaises((UserError, AccessError)):
            request.approval_request_id.with_user(self.manager).action_approve()

    def test_no_manager_means_clear_error(self):
        product = self.make_product()
        request = self.make_request(product, user=self.manager, assignee_id=self.manager.id)
        request.with_user(self.manager).action_start()
        self.make_asset(product, user=self.manager, request=request)
        other = self.env['res.company'].create({'name': 'PT Tanpa Manajer Kreatif'})
        self.manager.sudo().write({'company_ids': [(4, other.id)]})
        request.sudo().write({'company_id': other.id})      # tidak ada Manajer Kreatif lain di perusahaan ini
        request = request.with_user(self.manager).with_context(allowed_company_ids=[self.company.id, other.id])
        with self.assertRaises(UserError) as ctx:
            request.action_submit_review()
        self.assertIn('Manajer Kreatif', str(ctx.exception))

    def test_revision_rounds_escalate_then_manager_allows_more(self):
        product = self.make_product()
        request = self.make_request(product)
        request.with_user(self.designer).action_start()
        self.make_asset(product, request=request)
        for round_no in range(1, 4):
            request.with_user(self.designer).action_submit_review()
            request.approval_request_id.with_user(self.manager).action_refuse('Belum lengkap')
            self.assertEqual(request.state, 'revision')
            self.assertEqual(request.revision_count, round_no)
        self.assertTrue(request.escalated, 'putaran ke-3 mencapai batas default 3')
        with self.assertRaises(UserError):
            request.with_user(self.designer).action_submit_review()
        with self.assertRaises(AccessError):
            request.with_user(self.designer).action_allow_more_revisions()
        request.with_user(self.manager).action_allow_more_revisions()
        self.assertFalse(request.escalated)
        self.assertEqual(request.revision_count, 0)
        asset = request.asset_ids
        self.assertEqual(asset.pi_creative_state, 'rejected')
        request.with_user(self.designer).action_submit_review()
        self.assertEqual(request.state, 'review')

    def test_priced_delivery_is_blocked_when_pinned_version_is_superseded(self):
        product = self.make_product()
        v1 = self.make_version(product, approve=True)
        request = self.make_request(product, message='Daftar harga')
        asset = self.approve_request_flow(request)
        self.assertEqual(request.state, 'approved')
        v2 = self.make_version(product, price=1200.0, approve=True)
        self.assertEqual(v1.state, 'superseded')
        request.invalidate_recordset()
        self.assertIn('sudah tidak aktif', request.blocker)
        with self.assertRaises(UserError):
            request.with_user(self.designer).action_deliver()
        self.assertTrue(v2)
        self.assertTrue(asset)

    def test_cancel_during_review_releases_assets(self):
        product = self.make_product()
        request = self.make_request(product)
        request.with_user(self.designer).action_start()
        asset = self.make_asset(product, request=request)
        request.with_user(self.designer).action_submit_review()
        request.with_user(self.designer).action_cancel()
        self.assertEqual(request.state, 'cancelled')
        request.with_user(self.designer).action_reopen()
        self.assertEqual(request.state, 'brief_ready')
        self.assertTrue(asset)

    def test_brief_revision_locks_and_versions(self):
        product = self.make_product()
        request = self.make_request(product)
        brief = request.brief_id
        self.assertEqual(brief.state, 'ready')
        with self.assertRaises(UserError):
            brief.with_user(self.designer).write({'key_message': 'diubah diam-diam'})
        new = brief.with_user(self.designer).action_new_revision()
        draft = self.env['pi.creative.brief'].browse(new['res_id'])
        self.assertEqual(draft.revision, 2)
        draft.with_user(self.designer).write({'key_message': 'Pesan baru'})
        draft.with_user(self.designer).action_mark_ready()
        self.assertEqual(brief.state, 'superseded')
        self.assertEqual(request.brief_id, draft)

    def test_many_to_many_between_requests_and_products(self):
        a, b = self.make_product('Seri A'), self.make_product('Seri B')
        series = self.make_request(a | b)
        single = self.make_request(a, type='photo')
        self.assertEqual(series.product_ids, a | b)
        self.env.invalidate_all()
        self.assertEqual(self.env['pi.creative.request'].search([('product_ids', 'in', a.id)]), series | single)
        self.assertEqual(a.pi_creative_request_count, 2)
        self.assertEqual(b.pi_creative_request_count, 1)

    def test_claims_are_verified_only_by_technical_verifier_and_warn_on_review(self):
        product = self.make_product()
        request = self.make_request(product)
        brief = request.brief_id
        new = self.env['pi.creative.brief'].browse(brief.with_user(self.designer).action_new_revision()['res_id'])
        claim = self.env['pi.creative.claim'].with_user(self.designer).create({'brief_id': new.id, 'text': 'Akurasi ±0,1 °C', 'source': 'datasheet'})
        with self.assertRaises(AccessError):
            claim.with_user(self.designer).write({'verified': True})
        with self.assertRaises(AccessError):
            claim.with_user(self.designer).action_verify()
        self.assertEqual(new.claims_unverified, 1)
        claim.with_user(self.tech).action_verify()
        self.assertTrue(claim.verified)
        self.assertEqual(new.claims_unverified, 0)

    def test_kanban_groups_show_every_open_column_even_when_empty(self):
        Request = self.env['pi.creative.request'].with_user(self.designer)
        field = Request._fields['state']
        self.assertEqual(field.determine_group_expand(Request, ['brief_ready'], []),
                         ['new', 'brief_ready', 'in_production', 'review', 'revision', 'approved', 'delivered'])
        product = self.make_product()
        self.make_request(product)
        groups = Request.web_read_group([], ['state'], ['__count'])['groups']      # tidak boleh gagal (sempat gagal di Odoo 20)
        self.assertTrue(groups)
