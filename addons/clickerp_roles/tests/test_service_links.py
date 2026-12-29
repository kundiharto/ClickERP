"""Meminta layanan dari Produk, Inquiry, Peluang, dan Proyek Pasar lewat registri ClickPublish."""
from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_publish.tests.common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_roles', 'clickerp_publish')


class LinkCommon(PublishCommon):

    def send(self, record, code, user=None, need=None, anyway=False):
        """Tombol di dokumennya, lalu layar Minta Layanan."""
        action = record.with_user(user or self.sales).with_context(service_code=code).action_request_service()
        wizard = self.env[action['res_model']].with_user(user or self.sales).browse(action['res_id'])
        if need:
            wizard.need = need
        before = self.env['pi.creative.request'].search([])
        wizard.action_send_anyway() if anyway else wizard.action_send()
        return self.env['pi.creative.request'].search([]) - before

    def make_inquiry(self, products, **vals):
        lines = [(0, 0, {'name': 'Butuh %s' % p.name, 'product_tmpl_id': p.id, 'qty': 3, 'requirement_ids': [(0, 0, {'name': 'Rentang', 'operator': '>=', 'value': '60', 'unit': 'm/s'})]}) for p in products]
        return self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'partner_id': self.partner.id, 'priority': '2', 'deadline': '2027-02-01', 'purpose_text': 'Dipakai untuk pameran K3', 'line_ids': lines, **vals})


@tagged(*TAGS)
class TestInquiryParity(LinkCommon):
    """Empat perilaku jembatan lama (clickerp_pi_creative_inquiry), kini lewat registri."""

    def test_request_carries_products_customer_needs_deadline(self):
        a, b = self.make_product('Seri A Jembatan'), self.make_product('Seri B Jembatan', pi_model='J2')
        inquiry = self.make_inquiry(a | b, note='Mohon dibuatkan brosur', budget=99887766)
        request = self.send(inquiry, 'product_brochure')
        self.assertEqual(request.product_ids, a | b)
        self.assertEqual((request.origin_model, request.origin_id, request.inquiry_ids), ('pi.inquiry', inquiry.id, inquiry))
        self.assertEqual((request.priority, str(request.due_date), request.type), ('2', '2027-02-01', 'brochure_catalog'))
        self.assertIn(self.partner.name, request.customer_names)
        brief = request.brief_id
        self.assertIn(self.partner.name, brief.audience)
        self.assertEqual(brief.key_message, 'Dipakai untuk pameran K3')
        self.assertIn('Rentang ≥ 60 m/s', brief.references)
        self.assertNotIn('99887766', ''.join(str(v) for v in [*brief.read()[0].values(), *request.read()[0].values()]))
        self.assertEqual({x.field_label: x.source for x in brief.autofill_ids}['Audiens'], 'lookup')
        self.assertEqual((inquiry.creative_request_count, inquiry.service_request_total, inquiry.service_request_open), (1, 1, 1))

    def test_attachments_come_along_without_reupload_or_duplicates(self):
        inquiry = self.make_inquiry(self.make_product('Produk Lampiran'))
        self.env['ir.attachment'].create({'name': 'spek-pelanggan.pdf', 'res_model': 'pi.inquiry', 'res_id': inquiry.id, 'raw': b'%PDF-1', 'mimetype': 'application/pdf'})
        first = self.send(inquiry, 'product_brochure')
        self.assertEqual(first.brief_id.source_asset_ids.mapped('name'), ['spek-pelanggan.pdf'])
        second = self.send(inquiry, 'product_brochure', anyway=True)
        self.assertEqual(second.brief_id.source_asset_ids, first.brief_id.source_asset_ids)
        copy = self.env['clickerp.documents.document'].search([('name', '=', 'spek-pelanggan.pdf')])
        self.assertEqual(len(copy), 1)
        self.assertTrue(copy.with_user(self.sales).has_access('read'))
        self.assertFalse(copy.with_user(self.gudang).has_access('read'), 'lampiran pelanggan tidak terbuka bagi semua karyawan')

    def test_attachments_stay_private_without_central_filing(self):
        self.env['clickerp.documents.central'].search([('res_model', '=', 'pi.inquiry')]).unlink()
        inquiry = self.make_inquiry(self.make_product('Produk Lampiran'))
        self.env['ir.attachment'].create({'name': 'denah-pabrik.pdf', 'res_model': 'pi.inquiry', 'res_id': inquiry.id, 'raw': b'%PDF-1', 'mimetype': 'application/pdf'})
        copy = self.send(inquiry, 'product_brochure').brief_id.source_asset_ids
        self.assertEqual((copy.name, copy.service_source), ('denah-pabrik.pdf', True))
        for user, allowed in ((self.gudang, False), (self.sales, True), (self.designer, True)):
            self.assertEqual(copy.with_user(user).has_access('read'), allowed, user.name)
        with self.assertRaises(AccessError):
            copy.with_user(self.sales).service_source = False

    def test_worker_reads_only_the_files_that_came_along(self):
        """Desainer tanpa hak Inquiry membaca lampirannya, bukan Inquiry-nya, dan hanya selama ia mengerjakannya."""
        inquiry = self.make_inquiry(self.make_product('Produk Lampiran'))
        self.env['ir.attachment'].create({'name': 'gambar-kerja.pdf', 'res_model': 'pi.inquiry', 'res_id': inquiry.id, 'raw': b'%PDF-1', 'mimetype': 'application/pdf'})
        request = self.send(inquiry, 'product_brochure')
        file = request.brief_id.source_asset_ids
        self.assertEqual(file.name, 'gambar-kerja.pdf')
        self.assertFalse(file.with_user(self.designer).has_access('read'))
        request.with_user(self.manager).assignee_id = self.designer
        self.env.invalidate_all()
        self.assertTrue(file.with_user(self.designer).has_access('read'))
        self.assertFalse(inquiry.with_user(self.designer).has_access('read'))
        request.with_user(self.manager).assignee_id = self.manager
        self.env.invalidate_all()
        self.env.transaction.invalidate_access_cache()      # hak baca diingat selama satu transaksi; di pemakaian nyata tiap permintaan punya transaksinya sendiri
        self.assertFalse(file.with_user(self.designer).has_access('read'))
        self.assertTrue(file.with_user(self.manager).has_access('read'))

    def test_same_work_is_found_from_the_other_document(self):
        product = self.make_product('Produk Kembar')
        inquiry = self.make_inquiry(product)
        first = self.send(inquiry, 'product_brochure')
        with self.assertRaisesRegex(UserError, first.name):
            self.send(product, 'product_brochure', user=self.gudang, need='Brosur')
        photo = self.send(product, 'product_photo', user=self.gudang, need='Foto')
        action = inquiry.with_user(self.sales).with_context(service_code='product_photo').action_request_service()
        self.assertIn(photo.name, self.env[action['res_model']].with_user(self.sales).browse(action['res_id']).same)

    def test_only_one_way_to_ask(self):
        for model, names in (('product.template', ('action_pi_new_creative_request', 'action_pi_open_creative_requests')), ('pi.inquiry', ('action_new_creative_request', 'action_open_creative_requests'))):
            arch = etree.fromstring(self.env[model].with_user(self.sales).get_view(view_type='form')['arch'])
            for name in names:
                for button in arch.xpath(f"//button[@name='{name}']"):
                    self.assertIn(button.get('invisible'), ('1', 'True'), name)
            self.assertTrue(arch.xpath("//button[@name='action_request_service']"))

    def test_many_requests_per_inquiry(self):
        inquiry = self.make_inquiry(self.make_product('Produk Banyak'))
        one = self.send(inquiry, 'product_brochure')
        with self.assertRaisesRegex(UserError, one.name):
            self.send(inquiry, 'product_brochure')
        two = self.send(inquiry, 'product_brochure', anyway=True)
        three = self.send(inquiry, 'product_photo')
        self.assertEqual(inquiry.creative_request_ids, one | two | three)
        self.assertEqual(self.env['pi.creative.request'].search(inquiry.action_view_service_requests()['domain']), one | two | three)

    def test_needs_selected_product(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'Belum dicocokkan', 'qty': 1})]})
        with self.assertRaisesRegex(UserError, 'Pilih produknya'):
            self.send(inquiry, 'product_brochure', need='Brosur')
        self.assertFalse(self.send(inquiry, 'graphic_design', need='Poster').product_ids)


@tagged(*TAGS)
class TestSources(LinkCommon):

    def test_product_page_works_for_staff_without_pi(self):
        product = self.make_product('Alat Gudang', default_code='AG-7')
        arch = etree.fromstring(self.env['product.template'].with_user(self.gudang).get_view(view_type='form')['arch'])
        self.assertTrue(arch.xpath("//button[@name='action_request_service']"))
        self.assertTrue(product.with_user(self.gudang).service_can_request)
        request = self.send(product, 'product_photo', user=self.gudang, need='Foto kotaknya')
        self.assertEqual((request.origin_model, request.origin_id, request.product_ids, request.requester_id), ('product.template', product.id, product, self.gudang))
        self.assertIn('Alat Gudang', request.with_user(self.gudang).origin_name)
        self.assertEqual(request.with_user(self.gudang).action_open_origin()['res_id'], product.id)
        for user, count in ((self.gudang, 1), (self.pembelian, 0), (self.designer, 1)):
            product.invalidate_recordset()
            self.assertEqual(product.with_user(user).service_request_total, count, user.name)

    def test_variant_screen_asks_for_its_product(self):
        product = self.make_product()
        variant = product.product_variant_id
        self.assertIn('action_request_service', self.env['product.product'].with_user(self.gudang).get_view(view_type='form')['arch'])
        request = self.send(variant, 'product_photo', user=self.gudang, need='Foto')
        self.assertEqual((request.origin_model, request.origin_id), ('product.template', product.id))
        self.assertEqual((variant.with_user(self.gudang).service_request_total, variant.with_user(self.gudang).service_can_request), (1, True))
        self.assertEqual(variant.with_user(self.sales).action_pi_open_readiness()['res_model'], 'clickerp.product.readiness')

    def test_finished_work_leaves_one_note_on_the_origin(self):
        product = self.make_product()
        request = self.send(product, 'web_listing', user=self.gudang, need='Tampilkan')
        before = product.message_ids
        self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/p'})
        self.assertEqual(request.state, 'delivered')
        notes = (product.message_ids - before).filtered(lambda m: request.name in (m.body or ''))
        self.assertEqual(len(notes), 1)

    def test_lead_brings_customer_and_its_inquiry_products(self):
        product = self.make_product()
        lead = self.env['crm.lead'].with_user(self.sales).create({'name': 'Lab baru', 'partner_id': self.partner.id, 'type': 'opportunity', 'expected_revenue': 123454321, 'user_id': self.sales.id})
        self.make_inquiry(product, lead_id=lead.id)
        request = self.send(lead, 'product_brochure', need='Brosur untuk rapat')
        self.assertEqual(request.product_ids, product)
        self.assertIn(self.partner.name, request.brief_id.audience)
        self.assertNotIn('123454321', str(request.read()) + str(request.brief_id.read()))

    def test_unreadable_source_is_refused(self):
        lead = self.env['crm.lead'].create({'name': 'Milik orang lain', 'type': 'opportunity', 'user_id': self.sales.id})
        with self.assertRaises(AccessError):
            self.env['clickerp.service.registry'].with_user(self.gudang)._request('graphic_design', lead, need='x')
        forged = self.env['clickerp.service.request'].with_user(self.gudang).create({'source_model': 'crm.lead', 'source_id': lead.id, 'service_id': self.line('graphic_design').id, 'need': 'x'})
        self.assertFalse(forged.source_name or forged.available_ids or forged.carried)
        with self.assertRaises(AccessError):
            forged.action_send()

    def test_source_of_another_company_is_refused(self):
        other = self.env['res.company'].create({'name': 'PT Lain Asal'})
        lead = self.env['crm.lead'].create({'name': 'Peluang PT lain', 'type': 'opportunity', 'company_id': other.id, 'user_id': False})
        with self.assertRaises(AccessError):
            self.env['clickerp.service.registry'].with_user(self.sales)._request('graphic_design', lead, need='x')

    def test_closed_market_project_keeps_its_name(self):
        sales = new_test_user(self.env, 'pb_pasar', 'sales_team.group_sale_salesman_all_leads,clickerp_pi_core.group_pi_sales', company_id=self.company.id)
        project = self.env['clickerp.market.project'].with_user(sales).create({'name': 'Gedung Rahasia', 'end_user_name': 'RS Contoh', 'need': 'alat ukur debu', 'value': 135797531})
        rule = self.env['clickerp.market.rule']._for(self.company)
        rule.visibility = 'closed'
        request = self.send(project, 'graphic_design', user=sales, need='Presentasi')
        brief = request.brief_id
        text = ' '.join(filter(None, [request.title, request.request_note, brief.audience, brief.key_message, brief.references, *brief.autofill_ids.mapped('value')]))
        for secret in ('Gedung Rahasia', 'RS Contoh', '135797531'):
            self.assertNotIn(secret, text)
        self.assertIn(project.code, request.title)
        self.assertIn('tidak bisa Anda buka', request.with_user(self.designer).origin_name)
        rule.visibility = 'name'
        named = self.send(project, 'product_video', user=sales, need='Video')
        self.assertIn('Gedung Rahasia', named.title)
        text = f'{named.brief_id.audience} {named.brief_id.references}'
        self.assertNotIn('RS Contoh', text, 'yang dijanjikan terlihat hanya nama, tahap, dan pemegangnya')
        self.assertNotIn('alat ukur debu', text)
        rule.visibility = 'open'
        text = self.send(project, 'seo_improvement', user=sales, need='SEO').brief_id
        self.assertIn('RS Contoh', text.audience)
        self.assertIn('alat ukur debu', text.references)

    # ------------------------------------------------------------------ Pekerjaan Saya dan proses
    def items(self, user):
        return {(i['model'], i['res_id']): i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items']}

    def test_content_request_is_not_listed_twice(self):
        self.line('product_article').user_id = self.writer
        request = self.send(self.make_product(), 'product_article', user=self.gudang, need='Artikel')
        self.assertIn((request._name, request.id), self.items(self.writer))
        content = request.content_ids
        content.with_user(self.writer).action_start()
        self.env.flush_all()
        items = self.items(self.writer)
        self.assertIn((content._name, content.id), items)
        self.assertNotIn((request._name, request.id), items)

    def test_content_without_an_owner_stays_with_the_request(self):
        """Selama kontennya belum bertuan, permintaannya yang tetap tampil bagi pelaksananya."""
        request = self.send(self.make_product(), 'product_article', user=self.gudang, need='Artikel')
        request.with_user(self.manager).assignee_id = self.writer
        request.content_ids.owner_id = False
        request.content_ids.action_start()          # dimulai sistem, jadi belum bertuan
        self.assertEqual(request.state, 'in_production')
        self.env.flush_all()
        self.assertIn((request._name, request.id), self.items(self.writer))
        request.content_ids.owner_id = self.writer
        self.assertNotIn((request._name, request.id), self.items(self.writer))
        self.assertIn((request.content_ids._name, request.content_ids.id), self.items(self.writer))

    def test_settings_are_reachable_from_the_shared_menu(self):
        menu = self.env.ref('clickerp_roles.menu_clickerp_settings_publish')
        self.assertEqual(menu.action, self.env.ref('clickerp_publish.action_policy'))

    def test_following_is_a_lawful_order(self):
        product = self.make_product()
        request = self.send(product, 'web_listing', user=self.gudang, need='Tampilkan')
        self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/q'})
        moves = self.env['clickerp.insight.transition'].sudo().search([('res_model', '=', request._name), ('res_id', '=', request.id)])
        self.assertTrue(moves)
        self.assertTrue(all(moves.mapped('legal')), moves.mapped(lambda m: (m.before, m.after)))

    def test_settings_changes_are_logged(self):
        rule = self.env['clickerp.change.rule'].search([('model', '=', 'clickerp.publish.service')])
        self.assertTrue(rule)
