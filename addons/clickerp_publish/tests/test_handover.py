"""Permintaan tidak pernah menggantung: orangnya benar-benar bisa mengerjakan, hasilnya bisa dicapai, dan yang rahasia tetap tertutup."""
import base64
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged

from odoo.addons.clickerp_pi_content.tests.common import ContentCommon

from .common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_publish')
BASE = 'https://www.contoh-uji.co.id'


@tagged(*TAGS)
class TestWorker(PublishCommon):

    def told(self, request):
        return self.env['mail.message'].search([('model', '=', request._name), ('res_id', '=', request.id), ('subject', 'ilike', 'Permintaan baru')]).partner_ids

    def test_person_must_be_able_to_do_the_work(self):
        for code, user in (('graphic_design', self.gudang), ('product_photo', self.buyer), ('product_article', self.designer), ('seo_improvement', self.gudang), ('web_listing', self.designer)):
            with self.assertRaises(ValidationError, msg=code), self.cr.savepoint():
                self.line(code).with_user(self.manager).user_id = user
        self.line('graphic_design').with_user(self.manager).user_id = self.designer
        self.line('product_article').with_user(self.manager).user_id = self.writer

    def test_person_who_lost_the_right_is_skipped_and_managers_hear(self):
        self.line('graphic_design').user_id = self.designer
        self.designer.group_ids -= self.env.ref('clickerp_pi_core.group_pi_creative')
        request = self.ask('graphic_design')
        self.assertFalse(request.assignee_id)
        self.assertIn(self.manager.partner_id, self.told(request))
        self.assertTrue(self.line('graphic_design').unfit, 'pengaturannya menandai orang yang tidak lagi berhak')

    def test_content_gets_the_person_chosen_later(self):
        request = self.ask('product_article', products=self.make_product())
        self.assertFalse(request.content_ids.owner_id)
        with self.assertRaisesRegex(UserError, 'Konten & Web'), self.cr.savepoint():
            request.with_user(self.manager).assignee_id = self.designer
        request.with_user(self.manager).assignee_id = self.writer
        self.assertEqual(request.content_ids.owner_id, self.writer)
        request.with_user(self.manager).assignee_id = self.editor
        self.assertEqual(request.content_ids.owner_id, self.writer, 'penulis yang sudah ada tidak ditimpa')

    def test_whoever_starts_writing_becomes_the_owner(self):
        request = self.ask('product_article', products=self.make_product())
        request.content_ids.with_user(self.writer).action_start()
        self.assertEqual((request.content_ids.owner_id, request.assignee_id), (self.writer, self.writer))

    def test_requester_with_a_team_role_can_withdraw_and_sees_the_result(self):
        product = self.make_product()
        request = self.ask('web_listing', user=self.buyer, products=product)
        me = request.with_user(self.buyer)
        arch = me.get_view(view_type='form')['arch']
        self.assertIn('action_withdraw', arch)
        self.assertIn('result_html', arch)
        self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': f'{BASE}/p'})
        self.assertIn(f'{BASE}/p', me.result_html)
        other = self.ask('graphic_design', user=self.buyer)
        other.with_user(self.buyer).action_withdraw()
        self.assertEqual(other.state, 'cancelled')

    # ------------------------------------------------------------------ website tujuan
    def plan(self, request, sites, **vals):
        action = request.with_user(self.writer).action_plan_websites()
        wizard = self.env['clickerp.publish.plan'].with_user(self.writer).with_context(**action['context']).create({'website_ids': [(6, 0, sites.ids)], **vals})
        return wizard.action_apply()

    def test_wrong_website_can_be_corrected(self):
        product = self.make_product()
        request = self.ask('web_listing', products=product)
        self.plan(request, self.site2)
        self.plan(request, self.site)
        self.assertEqual(request.website_ids, self.site)
        self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', self.site.id)]).with_user(self.writer).url = f'{BASE}/p'
        self.assertEqual(request.state, 'delivered')

    def test_forbidden_website_is_not_waited_for(self):
        product = self.make_product()
        request = self.ask('web_listing', products=product)
        self.plan(request, self.site | self.site2)
        Page = self.env['pi.product.website'].with_user(self.writer)
        rows = Page.search([('product_tmpl_id', '=', product.id)])
        rows.filtered(lambda r: r.website_id == self.site).url = f'{BASE}/p'
        self.assertEqual(request.state, 'in_production')
        rows.filtered(lambda r: r.website_id == self.site2).intent = 'do_not_publish'
        self.assertEqual(request.state, 'delivered')
        barred = self.ask('web_listing', products=self.make_product('Lain', pi_model='Z1'))
        self.plan(barred, self.site)
        self.plan(barred, self.site, intent='do_not_publish')
        self.assertFalse(barred.website_ids)
        self.assertNotEqual(barred.state, 'delivered', 'tidak ada yang tayang')

    def test_plan_stays_inside_the_company(self):
        other = self.env['res.company'].create({'name': 'PT Lain Situs'})
        self.editor.company_ids |= other
        foreign = self.env['pi.website'].create({'name': 'Situs PT Lain', 'base_url': 'https://pt-lain-uji.co.id', 'company_id': other.id})
        request = self.ask('web_listing', products=self.make_product())
        context = {**request.with_user(self.editor).action_plan_websites()['context'], 'allowed_company_ids': (self.company | other).ids}
        wizard = self.env['clickerp.publish.plan'].with_user(self.editor).with_context(**context).create({'website_ids': [(6, 0, foreign.ids)]})
        with self.assertRaisesRegex(UserError, 'perusahaan lain'):
            wizard.action_apply()
        self.assertEqual(wizard.company_ids, self.company)

    def test_reason_changed_later_is_kept(self):
        product = self.make_product()
        Plan = self.env['clickerp.publish.plan'].with_user(self.writer)
        values = {'product_ids': [(6, 0, product.ids)], 'website_ids': [(6, 0, self.site.ids)], 'intent': 'do_not_publish'}
        Plan.create({**values, 'reason': 'Hak distribusi'}).action_apply()
        action = Plan.create({**values, 'reason': 'Hanya untuk pemerintah'}).action_apply()
        self.assertEqual(self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).intent_reason, 'Hanya untuk pemerintah')
        self.assertIn('1 diubah', action['params']['message'])

    def test_forbidden_page_that_is_still_up_is_visible(self):
        product = self.make_product()
        page = self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': f'{BASE}/p'})
        action = self.env['clickerp.publish.plan'].with_user(self.writer).create({'product_ids': [(6, 0, product.ids)], 'website_ids': [(6, 0, self.site.ids)], 'intent': 'do_not_publish'}).action_apply()
        self.assertIn('1 halaman masih tayang', action['params']['message'])
        page.invalidate_recordset()
        self.assertEqual(page.publication_state, 'forbidden')
        self.assertIn(page, self.env['pi.product.website'].search([('publication_state', '=', 'forbidden')]))
        self.assertIn(page.id, [r['id'] for r in self.env['clickerp.publish.home'].with_user(self.writer).get_data()['problems']['rows'] if r['model'] == page._name])
        page.url = False
        page.invalidate_recordset()
        self.assertEqual(page.publication_state, 'none')

    # ------------------------------------------------------------------ konten yang diperbaiki
    def test_seo_takes_one_page_and_keeps_the_task_until_work_starts(self):
        product = self.make_product()
        main = self.content(product, title='Halaman produk', type='product')
        self.publish(main, url=f'{BASE}/utama')
        article = self.content(product, title='Artikel lain', type='educational')
        self.publish(article, url=f'{BASE}/artikel')
        main._mark_update_needed(['Spesifikasi berubah'])
        self.line('seo_improvement').user_id = self.writer
        request = self.ask('seo_improvement', products=product)
        self.assertEqual(request.content_ids, main)
        self.assertEqual(request.state, 'brief_ready')
        self.assertTrue(request.activity_ids, 'belum ada yang dikerjakan')
        self.assertFalse(request.result_html)
        request.with_user(self.writer).content_ids = article
        self.assertEqual(request.state, 'brief_ready', 'halaman yang sudah tayang sebelum diminta bukan hasilnya')
        article.with_user(self.writer).action_new_version()
        self.assertEqual(request.state, 'in_production')

    def test_reopened_request_gets_its_idea_back(self):
        request = self.ask('product_article', products=self.make_product())
        idea = request.content_ids
        request.with_user(self.gudang).action_withdraw()
        self.assertEqual(idea.state, 'archived')
        request.with_user(self.manager).action_reopen()
        self.assertEqual((idea.state, request.content_ids, request.state), ('idea', idea, 'brief_ready'))

    # ------------------------------------------------------------------ draf
    def test_draft_without_a_type_is_closed_and_gets_one(self):
        product = self.make_product()
        request = self.ask('product_photo', products=product)
        Doc = self.env['clickerp.documents.document']
        asset = Doc.with_user(self.designer).create({'name': 'mentah.jpg', 'folder_id': self.folder.id, 'pi_request_id': request.id})
        self.assertEqual(asset.pi_asset_type_id, self.type_photo)
        self.env.cr.execute('UPDATE clickerp_documents_document SET pi_asset_type_id = NULL, pi_is_asset = false WHERE id = %s', [asset.id])
        self.env.invalidate_all()
        self.assertFalse(asset.with_user(self.gudang).has_access('read'))
        self.assertTrue(asset.with_user(self.sales).has_access('read'))

    def test_material_without_a_product_can_be_renewed(self):
        """Spanduk yang sudah diserahkan lalu diganti berkasnya masih bisa disetujui lagi."""
        request = self.ask('graphic_design')
        brief = request.brief_id.with_user(self.designer)
        brief.audience = 'Tamu'
        brief.action_mark_ready()
        request.with_user(self.designer).write({'assignee_id': self.designer.id})
        request.with_user(self.designer).action_start()
        asset = self.make_asset(self.env['product.template'], request=request)
        request.with_user(self.designer).action_submit_review()
        request.approval_request_id.with_user(self.manager).action_approve()
        request.with_user(self.designer).action_deliver()
        asset.with_user(self.designer).datas = base64.b64encode(b'%PDF-uji-2').decode()
        self.assertEqual(asset.pi_creative_state, 'draft')
        asset.with_user(self.designer).action_pi_submit_asset()
        self.assertEqual(asset.pi_creative_state, 'in_review')

    # ------------------------------------------------------------------ panduan
    def test_guides_of_the_studio_are_left_alone(self):
        rules = self.env['clickerp.guide.rule'].search([('code', '=like', 'guide_creative_req_%')])
        self.assertTrue(rules)
        self.assertFalse(rules.filtered(lambda r: 'result_kind' in (r.domain or '')), 'aturan modul lain tidak memakai isian modul ini, jadi tetap utuh bila modulnya dilepas')

        def codes(user, request):
            return {g['code'] for g in self.env['clickerp.guide.service'].with_user(user).for_record(request._name, request.id)}
        article, photo = self.ask('product_article', products=self.make_product()), self.ask('graphic_design')
        self.assertIn('guide_publish_content_wait', codes(self.writer, article))
        self.assertNotIn('guide_creative_req_brief_ready', codes(self.writer, article))
        self.assertIn('guide_creative_req_new', codes(self.designer, photo))
        self.assertEqual(codes(self.gudang, photo), {'guide_publish_mine_wait'})


@tagged(*TAGS)
class TestReadinessKept(PublishCommon):

    def test_change_during_the_count_is_not_lost(self):
        product = self.make_product()
        Row = self.env['clickerp.product.readiness']
        row = Row._for(product)
        self.assertTrue(row.lack_photo)
        product.description_sale = 'Berubah'        # sudah menunggu dihitung
        original, done = self.registry['clickerp.product.readiness']._evaluate, []

        def evaluate(this, products, company):
            out = original(this, products, company)
            if product in products and not done:     # fotonya masuk tepat sesudah produknya dibaca
                done.append(True)
                self.photo(product)
            return out
        with patch.object(self.registry['clickerp.product.readiness'], '_evaluate', evaluate):
            Row._cron_refresh()
        Row._cron_refresh()
        self.assertTrue(done)
        self.assertFalse(row.lack_photo)

    def test_new_product_wakes_the_job(self):
        cron = self.env.ref('clickerp_publish.cron_readiness')
        self.env.cr.precommit.run()
        before = self.env['ir.cron.trigger'].search_count([('cron_id', '=', cron.id)])
        product = self.make_product()
        self.env.flush_all()
        self.env.cr.precommit.run()
        self.assertGreater(self.env['ir.cron.trigger'].search_count([('cron_id', '=', cron.id)]), before)
        self.assertEqual(product.web_state, 'pending')

    def test_button_tells_what_is_known(self):
        product, service = self.make_product(), self.make_product('Jasa', type='service', pi_model='J9')
        self.assertEqual((product.web_state, service.web_state), ('pending', 'off'))
        self.env['clickerp.product.readiness']._for(product)
        product.invalidate_recordset()
        self.assertEqual(product.web_state, 'lacking')
        self.policy.track_readiness = False
        product.invalidate_recordset()
        self.assertEqual(product.web_state, 'off')

    def test_reminder_closes_itself_when_the_need_is_met(self):
        product = self.make_product(description_sale=False)
        row = self.env['clickerp.product.readiness']._for(product)
        for lack in ('description', 'spec'):
            row.with_user(self.sales).with_context(lack=lack).action_ask()
        self.assertEqual(len(product.activity_ids), 2)
        product.description_sale = 'Alat ukur debu'
        self.env['clickerp.product.readiness']._cron_refresh()
        self.assertEqual(product.activity_ids.mapped('summary'), ['Lengkapi untuk website: Isi angka teknis'])


@tagged(*TAGS)
class TestPublicFolder(PublishCommon, HttpCase):

    def setUp(self):
        super(ContentCommon, self).setUp()

    def test_carried_files_and_drafts_stay_out_of_public_links(self):
        product = self.make_product()
        folder = self.env['clickerp.documents.folder'].create({'name': 'Dibagikan', 'access_internal': 'edit', 'link_access': 'view'})
        carried = self.make_asset(product, folder_id=folder.id, name='denah-pelanggan.pdf', asset_type=self.type_brochure)
        carried.sudo().write({'pi_asset_type_id': False, 'service_source': True})
        draft = self.make_asset(product, folder_id=folder.id, name='brosur-draf.pdf')
        ready = self.make_asset(product, folder_id=folder.id, name='brosur-jadi.pdf')
        ready.sudo()._creative_mark_approved(self.manager)
        self.env.flush_all()
        url = f'/documents/share/{folder.access_token}'
        page = self.url_open(url).text
        self.assertIn('brosur-jadi.pdf', page)
        for secret in (carried, draft):
            self.assertNotIn(secret.name, page)
            self.assertEqual(self.url_open(f'{url}/{secret.id}').status_code, 404)
        self.assertEqual(self.url_open(f'{url}/{ready.id}').status_code, 200)
