import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestExtras(CreativeCommon):

    def tasks(self, record, code=None):
        domain = [('pi_origin_model', '=', record._name), ('pi_origin_id', '=', record.id)]
        if code:
            domain.append(('pi_task_code', '=like', code + '%'))
        return self.env['project.task'].search(domain)

    # ------------------------------------------------------------------ tugas lintas departemen
    def test_asset_retired_creates_one_task_for_owner(self):
        product = self.make_product()
        self.priced(product)
        asset = self.make_asset(product, user=self.designer)
        asset.with_user(self.designer).action_pi_embed_active_versions()
        self.priced(product, price=1700.0)
        self.process_events()
        self.assertEqual(asset.pi_creative_state, 'retired')
        task = self.tasks(asset, 'creative.asset.retired')
        self.assertEqual(len(task), 1)
        self.assertEqual(task.user_ids, self.designer)
        self.assertEqual(task.project_id, self.env.ref('clickerp_pi_creative.project_creative'))
        self.assertTrue(task.date_deadline)
        asset._creative_retire('lagi')           # idempoten: tetap satu tugas terbuka
        self.assertEqual(len(self.tasks(asset, 'creative.asset.retired')), 1)

    def test_spec_change_creates_task_per_revision(self):
        product = self.make_air_product()
        asset = self.make_asset(product, user=self.designer)
        spec = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        self.assertEqual(len(self.tasks(asset, 'creative.asset.spec_stale')), 1)
        self.assertIn(product.name, self.tasks(asset, 'creative.asset.spec_stale').name)
        spec.write({'value_max': 31})
        self.process_events()
        self.assertEqual(len(self.tasks(asset, 'creative.asset.spec_stale')), 2, 'revisi baru → tugas baru')

    def test_blocked_request_raises_tasks_in_the_other_departments(self):
        candidate = self.candidate('Kandidat Tugas')
        request = self.make_request(candidate)
        task = self.tasks(request, 'creative.request.need_product_approval')
        self.assertEqual(len(task), 1)
        self.assertIn(self.admin_product, task.user_ids)
        self.assertNotEqual(task.project_id, self.env.ref('clickerp_pi_creative.project_creative'))
        product = self.make_product('Perlu Harga Tugas')
        priced = self.make_request(product, message='Promo harga')
        task = self.tasks(priced, 'creative.request.need_price')
        self.assertEqual(len(task), 1)
        self.assertIn(self.pricer, task.user_ids)

    def test_escalation_task_goes_to_managers_and_template_can_be_disabled(self):
        product = self.make_product()
        request = self.make_request(product)
        request.with_user(self.designer).action_start()
        self.make_asset(product, request=request)
        for _i in range(3):
            request.with_user(self.designer).action_submit_review()
            request.approval_request_id.with_user(self.manager).action_refuse('Belum lengkap')
        task = self.tasks(request, 'creative.request.escalated')
        self.assertEqual(len(task), 1)
        self.assertTrue(task.user_ids & (self.manager | self.manager2))
        self.env.ref('clickerp_pi_creative.tpl_escalated').write({'active': False})
        self.assertFalse(self.env['pi.creative.tasks'].create_for('creative.request.escalated', request, key='x'))

    # ------------------------------------------------------------------ PDF katalog
    def test_pdf_is_generated_from_compiled_catalog_and_saved_as_versioned_asset(self):
        product = self.make_product('Produk PDF')
        self.priced(product)
        blocked = self.make_product('Produk Diblokir PDF')
        blocked.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'Recall'})
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Katalog PDF', 'kind': 'catalog', 'with_prices': True,
                                                                          'product_ids': [(6, 0, (product | blocked).ids)]})
        with self.assertRaises(UserError):
            catalog.with_user(self.designer)._render_pdf()          # belum disusun
        catalog.with_user(self.designer).action_compile()
        data = catalog.with_user(self.designer)._render_pdf()
        self.assertTrue(data.startswith(b'%PDF'))
        action = catalog.with_user(self.designer).action_pdf_to_asset()
        asset = catalog.asset_id
        self.assertEqual(action['res_id'], asset.id)
        self.assertEqual(asset.pi_product_ids, product, 'hanya produk yang termuat')
        self.assertEqual(asset.pi_offer_version_ids, catalog.line_ids.offer_version_id)
        self.assertTrue(asset.pi_priced)
        self.assertEqual(asset.version_count, 1)
        catalog.with_user(self.designer).action_pdf_to_asset()
        self.assertEqual(catalog.asset_id, asset)
        self.assertEqual(asset.version_count, 2, 'versi file baru pada aset yang sama')
        url = catalog.with_user(self.designer).action_download_pdf()['url']
        self.assertIn('/web/content/', url)
        with self.assertRaises((UserError, AccessError)):
            catalog.with_user(self.sales).action_pdf_to_asset()

    # ------------------------------------------------------------------ komentar & A/B
    def test_compare_wizard_defaults_to_last_two_versions_and_pins_comments(self):
        import base64
        product = self.make_product()
        asset = self.make_asset(product)
        asset.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-versi-2').decode()})
        versions = asset.version_ids.sorted('id')
        wiz = self.env['pi.asset.review'].with_user(self.designer).browse(asset.with_user(self.designer).action_pi_compare()['res_id'])
        self.assertEqual((wiz.version_a_id, wiz.version_b_id), (versions[0], versions[1]))
        wiz.write({'target': 'b', 'pos_x': 140.0, 'pos_y': 25.5, 'body': 'Logo terlalu kecil'})
        wiz.action_add_comment()
        comment = asset.pi_comment_ids
        self.assertEqual(comment.version_id, versions[1])
        self.assertEqual((comment.pos_x, comment.pos_y), (100.0, 25.5), 'posisi dibatasi 0–100')
        self.assertTrue(comment.pinned)
        pins = json.loads(wiz.pins_b)
        self.assertEqual(pins[0]['n'], 1)
        self.assertEqual(json.loads(wiz.pins_a), [])
        self.assertEqual(asset.pi_open_comment_count, 1)
        comment.with_user(self.designer).action_resolve()
        self.assertEqual(comment.state, 'resolved')
        self.assertEqual(asset.pi_open_comment_count, 0)
        with self.assertRaises(UserError):
            wiz.action_add_comment()                  # komentar kosong

    def test_comment_state_cannot_be_forged_and_sales_may_comment_only(self):
        product = self.make_product()
        asset = self.make_asset(product)
        comment = self.env['pi.asset.comment'].with_user(self.sales).create({'document_id': asset.id, 'body': 'Perlu garansi', 'state': 'resolved'})
        self.assertEqual(comment.state, 'open')
        with self.assertRaises(AccessError):
            comment.with_user(self.sales).write({'state': 'resolved'})
        with self.assertRaises(AccessError):
            comment.with_user(self.sales).write({'body': 'ubah'})

    # ------------------------------------------------------------------ marketing automation
    def make_campaign(self, assets):
        model = self.env['ir.model']._get('res.partner')
        return self.env['marketing.campaign'].create({'name': 'Kampanye Uji Aset', 'model_id': model.id, 'pi_asset_ids': [(6, 0, assets.ids)]})

    def test_campaign_cannot_start_with_unapproved_asset(self):
        product = self.make_product()
        asset = self.make_asset(product)
        campaign = self.make_campaign(asset)
        with self.assertRaises(UserError) as ctx:
            campaign.action_start()
        self.assertIn('Draf', str(ctx.exception))
        internal(asset).write({'pi_creative_state': 'approved'})
        self.assertFalse(campaign._pi_asset_problems())
        internal(asset).write({'pi_spec_stale': True})
        self.assertTrue(campaign._pi_asset_problems())

    def test_running_campaign_stops_when_its_asset_is_retired(self):
        product = self.make_product()
        asset = self.make_asset(product)
        internal(asset).write({'pi_creative_state': 'approved'})
        campaign = self.make_campaign(asset)
        campaign.write({'state': 'running'})
        asset._creative_retire('harga berganti')
        self.process_events()
        self.assertEqual(campaign.state, 'stopped')
        self.assertEqual(len(self.tasks(campaign, 'creative.campaign.stopped')), 1)
        self.assertIn('dihentikan otomatis', ' '.join(campaign.message_ids.mapped('body')))

    # ------------------------------------------------------------------ tanda tangan
    def test_catalog_uses_sign_mixin(self):
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Katalog TTD'})
        self.assertEqual(catalog.sign_request_count, 0)
        self.assertTrue(hasattr(catalog, 'action_request_signature'))
        catalog._clickerp_on_signed(self.env['clickerp.sign.request'])  # hook tidak error

    # ------------------------------------------------------------------ AI
    def test_ai_only_suggests_and_nothing_is_sent_about_money(self):
        product = self.make_product('Produk AI')
        self.priced(product, price=7654321.0)
        request = self.make_request(product)
        brief = self.env['pi.creative.brief'].browse(request.brief_id.with_user(self.designer).action_new_revision()['res_id'])
        wiz = self.env['pi.creative.ai.wizard'].with_user(self.designer).create({'brief_id': brief.id})
        facts = wiz._facts()
        self.assertIn('Produk AI', facts)
        for secret in ('7654321', 'purchase', 'margin'):
            self.assertNotIn(secret, facts)
        with self.assertRaises(UserError):
            wiz.action_generate()                      # tanpa penyedia AI: galat jelas, fitur lain tetap jalan
        fake = {'audience': 'Teknisi', 'key_message': 'Ukur cepat', 'prohibitions': 'Tanpa harga'}
        with patch('odoo.addons.clickerp_ai.models.ai_service.AiService.ask_json', return_value=fake):
            wiz.action_generate()
        self.assertEqual(wiz.key_message, 'Ukur cepat')
        wiz.apply_prohibitions = False
        wiz.action_apply()
        self.assertEqual((brief.audience, brief.key_message, brief.prohibitions), ('Teknisi', 'Ukur cepat', False))
        log = {a.field_label: a for a in brief.autofill_ids}
        self.assertEqual((log['Audiens'].source, log['Audiens'].confidence), ('ai', 'low'))
        self.assertNotIn('Larangan', log)
        self.assertEqual(brief.autofill_low, 2)
