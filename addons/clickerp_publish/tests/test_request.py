"""Meminta layanan: siapa yang boleh, apa yang dibawa, dan apa yang terlihat oleh pemohon biasa."""
import base64

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, HttpCase, new_test_user, tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_content.tests.common import ContentCommon
from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib import registry
from .common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_publish')


@tagged(*TAGS)
class TestRequest(PublishCommon):

    # ------------------------------------------------------------------ jalur biasa
    def test_ordinary_staff_asks_for_a_photo(self):
        product = self.make_product('Anemometer Foto', default_code='AF-1')
        for user in (self.gudang, self.pembelian):
            self.assertFalse(user.has_group('clickerp_pi_core.group_pi_user'))
        request = self.ask('product_photo', products=product, need='Tampak depan dan samping')
        self.assertEqual((request.type, request.service_code, request.result_kind, request.state, request.requester_id), ('photo', 'product_photo', 'asset', 'new', self.gudang))
        self.assertEqual(request.product_ids, product)
        self.assertEqual(request.request_note, 'Tampak depan dan samping')
        self.assertEqual(request.brief_id.key_message, 'Tampak depan dan samping')
        self.assertEqual((request.due_date - request.create_date.date()).days in (4, 5, 6), True)
        for word in ('Anemometer Foto', 'AF-1', 'belum ada foto utama'):
            self.assertIn(word, request.brief_id.references)

    def test_only_two_things_are_required(self):
        form = Form(self.env['clickerp.service.request'].with_user(self.gudang))
        form.service_id = self.line('graphic_design')
        form.need = 'Spanduk ruang tunggu'
        wizard = form.save()
        action = wizard.action_send()
        self.assertEqual(action['tag'], 'display_notification')
        self.assertEqual(self.env['pi.creative.request'].search([('requester_id', '=', self.gudang.id)]).title, 'Desain Grafis: Spanduk ruang tunggu')

    def test_product_is_required_only_where_it_makes_sense(self):
        with self.assertRaisesRegex(UserError, 'Pilih produknya'):
            self.ask('product_photo')
        request = self.ask('graphic_design')
        self.assertFalse(request.product_ids)
        self.assertNotIn('produk', (request.blocker or '').lower())
        brief = request.brief_id.with_user(self.designer)
        brief.audience = 'Tamu kantor'
        brief.action_mark_ready()
        self.assertEqual((request.state, request.blocker), ('brief_ready', ''))
        request.with_user(self.designer).action_start()
        self.assertEqual(request.state, 'in_production')

    def test_product_still_required_for_old_requests_and_product_services(self):
        old = self.env['pi.creative.request'].with_user(self.designer).create({'title': 'Tanpa produk'})
        self.assertIn('Pilih minimal satu produk', old.blocker)
        old.brief_id.with_user(self.designer).write({'audience': 'a', 'key_message': 'b'})
        with self.assertRaisesRegex(UserError, 'Pilih minimal satu produk'):
            old.brief_id.with_user(self.designer).action_mark_ready()
        photo = self.ask('product_photo', products=self.make_product())
        photo.with_user(self.designer).product_ids = False
        self.assertIn('Pilih minimal satu produk', photo.blocker)

    def test_need_is_required(self):
        with self.assertRaisesRegex(UserError, 'Tulis kebutuhannya'):
            self.ask('graphic_design', need='   ')

    # ------------------------------------------------------------------ pemeriksaan server
    def test_switched_off_service_is_refused(self):
        self.line('graphic_design').enabled = False
        service = self.env['clickerp.service.registry'].with_user(self.gudang)
        self.assertNotIn('graphic_design', service._available().mapped('code'))
        with self.assertRaisesRegex(AccessError, 'tidak dibuka'):
            service._request('graphic_design', need='x')

    def test_requester_groups_narrow_the_service(self):
        purchase = self.env.ref('purchase.group_purchase_user')
        self.policy.group_ids = purchase
        service = self.env['clickerp.service.registry']
        self.assertFalse(service.with_user(self.gudang)._available())
        self.assertTrue(service.with_user(self.pembelian)._available())
        with self.assertRaisesRegex(AccessError, 'belum termasuk'):
            service.with_user(self.gudang)._request('graphic_design', need='x')
        self.line('graphic_design').group_ids = self.env.ref('stock.group_stock_user')
        self.assertEqual(service.with_user(self.gudang)._available().mapped('code'), ['graphic_design'], 'baris layanan mengalahkan aturan umumnya')

    def test_portal_user_cannot_ask(self):
        portal = new_test_user(self.env, 'pb_portal', 'base.group_portal')
        with self.assertRaises(AccessError):
            self.env['clickerp.service.registry'].with_user(portal)._request('graphic_design', need='x')
        with self.assertRaises(AccessError):
            self.env['clickerp.service.request'].with_user(portal).create({})

    def test_unknown_source_is_refused(self):
        with self.assertRaisesRegex(UserError, 'belum bisa diminta'):
            self.env['clickerp.service.registry'].with_user(self.gudang)._source('res.partner', self.partner.id)

    def test_forged_values_from_the_browser_are_ignored(self):
        product = self.make_product()
        context = {'default_requester_id': self.manager.id, 'default_origin_id': 999, 'default_origin_model': 'res.users', 'default_state': 'approved', 'default_service_code': 'web_listing',
                   'default_assignee_id': self.designer.id, 'default_company_id': 999, 'default_product_ids': [(6, 0, product.ids)], 'default_content_ids': [(6, 0, [1])]}
        request = self.env['clickerp.service.registry'].with_user(self.gudang).with_context(**context)._request('graphic_design', need='Spanduk')
        self.assertEqual((request.requester_id, request.origin_id, request.origin_model, request.state, request.service_code, request.assignee_id, request.company_id),
                         (self.gudang, 0, False, 'new', 'graphic_design', self.env['res.users'], self.company))
        self.assertFalse(request.sudo().product_ids | request.sudo().content_ids.product_ids)
        manual = self.env['pi.creative.request'].with_user(self.sales).with_context(**{k: v for k, v in context.items() if k != 'default_company_id'}).create({'title': 'Lewat papan', 'origin_id': 5})
        self.assertEqual((manual.service_code, manual.origin_model, manual.origin_id, manual.state), (False, False, 0, 'new'))
        for values in ({'service_code': 'web_listing'}, {'origin_id': 1}, {'request_note': 'x'}):
            with self.assertRaises(AccessError):
                manual.with_user(self.designer).write(values)
        with self.assertRaises(AccessError):
            manual.with_user(self.sales).write({'content_ids': [(5, 0, 0)]})

    def test_products_of_another_company_are_refused(self):
        other = self.env['res.company'].create({'name': 'PT Lain Layanan'})
        foreign = self.make_product('Milik PT Lain', company_id=other.id)
        with self.assertRaises((AccessError, UserError)):
            self.ask('product_photo', products=foreign)
        user = new_test_user(self.env, 'pb_dua', 'base.group_user', company_id=self.company.id, company_ids=[(6, 0, (self.company | other).ids)])
        with self.assertRaisesRegex(UserError, 'perusahaan lain'):
            self.env['clickerp.service.registry'].with_user(user).with_context(allowed_company_ids=(self.company | other).ids)._request('product_photo', need='x', products=foreign)

    def test_same_open_request_is_shown_first(self):
        product = self.make_product()
        first = self.ask('product_photo', products=product)
        wizard = self.env['clickerp.service.request'].with_user(self.pembelian)._open_for(None, 'product_photo')
        wizard.write({'need': 'Foto juga', 'product_ids': [(6, 0, product.ids)]})
        self.assertIn(first.name, wizard.same)
        with self.assertRaisesRegex(UserError, first.name):
            wizard.action_send()
        wizard.action_send_anyway()
        self.assertEqual(self.env['pi.creative.request'].search_count([('product_ids', 'in', product.id), ('service_code', '=', 'product_photo')]), 2)
        internal(self.env['pi.creative.request'].search([('product_ids', 'in', product.id)])).write({'state': 'cancelled'})
        wizard.invalidate_recordset(['same'])
        self.assertFalse(wizard.same)

    # ------------------------------------------------------------------ yang dibawa
    def test_context_carries_verified_facts_and_no_cost(self):
        product = self.make_air_product('Anemometer Fakta', default_code='FK-9', standard_price=777333)
        supplier = self.env['res.partner'].create({'name': 'Pemasok Rahasia'})
        self.env['product.supplierinfo'].create({'partner_id': supplier.id, 'product_tmpl_id': product.id, 'price': 777111})
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30).with_user(self.tech).action_verify()
        self.spec(product, self.attr_ip, value_enum=self.attr_ip._options()[0])
        sheet = self.make_doc(product, self.env.ref('clickerp_pi_dossier.doctype_datasheet'), 'Lembar data')
        self.photo(product)
        request = self.ask('product_brochure', products=product)
        brief = request.brief_id
        self.assertIn(sheet, brief.source_asset_ids)
        self.assertEqual(brief.claim_ids.mapped('verified'), [True])
        self.assertIn('1 spesifikasi terverifikasi', brief.references)
        self.assertIn('foto utama ada', brief.references)
        text = ' '.join(str(value) for rec in (request, brief) for value in rec.read()[0].values())
        for secret in ('777333', '777111', '777.', 'Pemasok Rahasia'):
            self.assertNotIn(secret, text)

    def test_default_person_and_days_come_from_the_policy(self):
        self.line('graphic_design').write({'user_id': self.designer.id, 'days': 3})
        request = self.ask('graphic_design')
        self.assertEqual(request.assignee_id, self.designer)
        self.assertEqual(request.activity_ids.user_id, self.designer)
        self.assertEqual(self.ask('graphic_design', need='Lain lagi', due_date='2031-05-06').due_date.isoformat(), '2031-05-06')
        self.designer.active = False
        self.assertFalse(self.ask('graphic_design', need='Tanpa orang').assignee_id)

    def test_managers_hear_about_unassigned_requests(self):
        request = self.ask('graphic_design')
        told = self.env['mail.message'].search([('model', '=', request._name), ('res_id', '=', request.id), ('subject', 'ilike', 'Permintaan baru')]).partner_ids
        self.assertIn(self.manager.partner_id, told)
        self.assertNotIn(self.gudang.partner_id, told)

    # ------------------------------------------------------------------ yang terlihat pemohon
    def finished(self, request):
        """Alur studio lengkap sampai diserahkan."""
        brief = request.brief_id.with_user(self.designer)
        brief.audience = 'Pelanggan'
        brief.action_mark_ready()
        request.with_user(self.designer).write({'assignee_id': self.designer.id})
        request.with_user(self.designer).action_start()
        asset = self.make_asset(request.product_ids, request=request, asset_type=self.type_photo)
        request.with_user(self.designer).action_submit_review()
        return asset

    def test_requester_sees_own_request_and_only_approved_results(self):
        product = self.make_product()
        request, other = self.ask('product_photo', products=product), self.ask('graphic_design', user=self.pembelian)
        mine = self.env['pi.creative.request'].with_user(self.gudang)
        self.assertEqual(mine.search([]), request)
        with self.assertRaises(AccessError):
            other.with_user(self.gudang).read(['title'])
        for call in (lambda: request.with_user(self.gudang).write({'title': 'x'}), lambda: request.with_user(self.gudang).action_start(), lambda: mine.create({'title': 'x'}),
                     lambda: request.brief_id.with_user(self.gudang).read(['audience'])):
            with self.assertRaises(AccessError):
                call()
        asset = self.finished(request)
        self.assertFalse(request.with_user(self.gudang).result_html, 'masih ditinjau')
        docs = self.env['clickerp.documents.document'].with_user(self.gudang)
        self.assertFalse(docs.search([('id', '=', asset.id)]))
        with self.assertRaises(AccessError):
            asset.with_user(self.gudang).read(['datas'])
        self.assertTrue(asset.with_user(self.sales).name, 'tim Produk tetap membacanya')
        request.approval_request_id.with_user(self.manager).action_approve()
        self.assertIn(f'/clickerp_publish/hasil/{request.id}/{asset.id}', request.with_user(self.gudang).result_html)
        self.assertTrue(docs.search([('id', '=', asset.id)]))

    def test_requester_screens_load_without_pi_rights(self):
        request = self.ask('product_photo', products=self.make_product())
        me = request.with_user(self.gudang)
        for kind in ('form', 'list', 'kanban', 'search'):
            arch = me.get_view(view_type=kind)['arch']
            for name in ('brief_id', 'asset_ids', 'offer_version_ids', 'commercial_dependency'):
                self.assertNotIn(name, arch)
        spec = {name: {} for name in ('title', 'progress', 'origin_name', 'result_html', 'request_note', 'due_date')}
        self.assertEqual(me.web_read(spec)[0]['progress'], 'Menunggu dikerjakan')
        self.assertIn('action_start', request.with_user(self.designer).get_view(view_type='form')['arch'])
        me.message_post(body='Tolong latar putih')
        visible = self.env['ir.ui.menu'].with_user(self.gudang)._visible_menu_ids()
        for name, seen in (('menu_ask', True), ('menu_mine', True), ('menu_home', True), ('menu_board', False), ('menu_readiness', False), ('menu_policy', False)):
            self.assertEqual(self.env.ref(f'clickerp_publish.{name}').id in visible, seen, name)

    def test_requester_is_told_once_and_the_worker_is_done(self):
        self.line('product_photo').user_id = self.designer
        request = self.ask('product_photo', products=self.make_product())
        self.finished(request)
        request.approval_request_id.with_user(self.manager).action_approve()
        self.assertTrue(request.activity_ids.filtered(lambda a: a.user_id == self.designer))
        request.with_user(self.designer).action_deliver()
        self.assertFalse(request.activity_ids.filtered(lambda a: a.user_id == self.designer))
        told = self.env['mail.message'].search([('model', '=', request._name), ('res_id', '=', request.id), ('subject', '=like', 'Selesai:%')])
        self.assertEqual((len(told), told.partner_ids), (1, self.gudang.partner_id))
        self.assertIn('/clickerp_publish/hasil/', told.body)

    def test_requester_withdraws_before_work_starts(self):
        request = self.ask('product_photo', products=self.make_product())
        with self.assertRaises(AccessError):
            request.with_user(self.pembelian).action_withdraw()
        request.with_user(self.gudang).action_withdraw()
        self.assertEqual(request.state, 'cancelled')
        started = self.ask('product_photo', products=self.make_product('Lain', pi_model='L2'))
        internal(started).write({'state': 'in_production'})
        with self.assertRaisesRegex(UserError, 'sudah dikerjakan'):
            started.with_user(self.gudang).action_withdraw()

    # ------------------------------------------------------------------ kamus
    def test_registry_and_assistant_limits(self):
        self.assertEqual({s.code for s in registry.SERVICES.values()} >= {'product_article', 'product_brochure', 'product_photo', 'product_video', 'graphic_design', 'web_listing', 'seo_improvement'}, True)
        self.assertEqual(set(self.policy.service_ids.mapped('code')), set(registry.SERVICES))
        for model in ('clickerp.publish.policy', 'clickerp.publish.service', 'clickerp.product.readiness', 'clickerp.publish.readiness.rule', 'clickerp.service.request', 'clickerp.publish.plan'):
            self.assertIn(model, WRITE_DENIED_MODELS)
        types = dict(self.env['pi.creative.request']._fields['type'].selection)
        self.assertTrue(all(service.type in types for service in registry.SERVICES.values()))


@tagged(*TAGS)
class TestResultFile(PublishCommon, HttpCase):

    def setUp(self):
        super(ContentCommon, self).setUp()      # tanpa penutup jaringan, karena tes ini membuka alamat di server uji sendiri

    def test_file_is_served_only_when_approved_and_only_to_readers(self):
        product = self.make_product()
        request = self.ask('product_photo', products=product)
        asset = self.make_asset(product, request=request, asset_type=self.type_photo, datas=base64.b64encode(b'gambar-uji').decode(), name='foto.png')
        self.env.flush_all()
        url = f'/clickerp_publish/hasil/{request.id}/{asset.id}'
        for user in (self.gudang, self.pembelian):
            user.sudo().password = f'{user.login}-Rahasia-1!'
        self.authenticate('pb_gudang', 'pb_gudang-Rahasia-1!')
        self.assertEqual(self.url_open(url).status_code, 404, 'draf tidak keluar')
        asset.sudo()._creative_mark_approved(self.manager)
        self.env.flush_all()
        response = self.url_open(url)
        self.assertEqual((response.status_code, response.content), (200, b'gambar-uji'))
        self.authenticate('pb_pembelian', 'pb_pembelian-Rahasia-1!')
        self.assertEqual(self.url_open(url).status_code, 404, 'permintaan orang lain')
