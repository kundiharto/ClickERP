"""Permintaan konten dan halaman website mengikuti hasilnya, tanpa persetujuan kedua."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_publish')


@tagged(*TAGS)
class TestResults(PublishCommon):

    def test_article_follows_its_content_with_one_approval(self):
        product = self.make_product()
        self.line('product_article').user_id = self.writer
        request = self.ask('product_article', products=product, need='Cara memilih anemometer')
        content = request.content_ids
        self.assertEqual((len(content), content.type, content.state, content.product_ids, content.owner_id, content.due_date), (1, 'product', 'idea', product, self.writer, request.due_date))
        self.assertNotIn(self.gudang.partner_id, content.message_partner_ids)
        self.assertEqual((request.state, request.blocker, request.result_kind), ('brief_ready', False, 'content'))
        self.assertTrue(request.activity_ids)
        for method in ('action_start', 'action_submit_review', 'action_deliver'):
            with self.assertRaisesRegex(UserError, 'mengikuti kontennya'):
                getattr(request.with_user(self.designer), method)()
        content.with_user(self.writer).action_start()
        self.assertEqual(request.state, 'in_production')
        self.assertFalse(request.activity_ids, 'kini kontennya yang menjadi pekerjaannya')
        content.with_user(self.writer).website_ids = self.site
        version, _publication = self.publish(content)
        self.assertEqual((content.state, request.state), ('published', 'delivered'))
        self.assertFalse(request.approval_request_id)
        approvals = self.env['clickerp.approval.request'].search([('res_model', 'in', ('pi.creative.request', 'pi.content.version')), ('res_id', 'in', (request.id, version.id))])
        self.assertEqual(approvals.filtered(lambda a: a.res_model == 'pi.creative.request' and a.res_id == request.id).ids, [])
        self.assertEqual(len(approvals.filtered(lambda a: a.res_model == 'pi.content.version' and a.res_id == version.id)), 1)
        self.assertIn('contoh-uji.co.id/artikel/anemometer', request.with_user(self.gudang).result_html)
        with self.assertRaises(AccessError):
            content.with_user(self.gudang).read(['title'])

    def test_refused_content_sends_the_request_back(self):
        request = self.ask('product_article', products=self.make_product())
        content = request.content_ids.with_user(self.writer)
        content.owner_id = self.writer
        content.action_start()
        content.current_version_id.write({'body': '<p>Isi.</p>'})
        content.current_version_id.action_submit()
        self.assertEqual(request.state, 'review')
        content.current_version_id.approval_request_id.with_user(self.editor).action_refuse('Belum lengkap')
        self.assertEqual(request.state, 'in_production')

    def test_seo_improves_the_live_page_instead_of_a_new_one(self):
        product = self.make_product()
        content = self.content(product)
        self.publish(content)
        request = self.ask('seo_improvement', products=product)
        self.assertEqual(request.content_ids, content)
        self.assertEqual(request.state, 'brief_ready', 'yang sudah tayang sebelum diminta bukan hasilnya')
        content.with_user(self.writer).action_new_version()
        self.assertEqual(request.state, 'in_production')
        self.publish(content, body='<p>Versi yang diperbaiki.</p>')
        self.assertEqual(request.state, 'delivered')
        alone = self.ask('seo_improvement', products=self.make_product('Belum tayang', pi_model='B9'))
        self.assertEqual((alone.content_ids.type, alone.content_ids.state), ('seo', 'idea'))

    def test_cancelling_archives_only_its_own_idea(self):
        product = self.make_product()
        request = self.ask('product_article', products=product)
        idea = request.content_ids
        request.with_user(self.gudang).action_withdraw()
        self.assertEqual(idea.state, 'archived')
        content = self.content(product)
        self.publish(content)
        seo = self.ask('seo_improvement', products=product)
        seo.with_user(self.gudang).action_withdraw()
        self.assertEqual(content.state, 'published')
        request.with_user(self.manager).action_reopen()
        self.assertEqual(request.state, 'brief_ready')

    def test_deleted_idea_is_made_again(self):
        request = self.ask('product_article', products=self.make_product())
        request.content_ids.unlink()
        with self.assertRaises(AccessError):
            request.with_user(self.tech).action_open_contents()
        self.assertEqual(request.with_user(self.writer).action_open_contents()['res_id'], request.content_ids.id)
        self.assertEqual(request.content_ids.state, 'idea')

    def test_website_request_ends_when_every_product_is_live(self):
        a, b = self.make_product('Alat A'), self.make_product('Alat B', pi_model='B1')
        request = self.ask('web_listing', products=a | b)
        self.assertEqual((request.state, request.result_kind, bool(request.content_ids)), ('brief_ready', 'publication', False))
        Page = self.env['pi.product.website'].with_user(self.writer)
        Page.create({'product_tmpl_id': a.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/a'})
        self.assertEqual(request.state, 'in_production')
        page = Page.create({'product_tmpl_id': b.id, 'website_id': self.site.id})
        self.assertEqual(request.state, 'in_production')
        page.url = 'https://www.contoh-uji.co.id/b'
        self.assertEqual(request.state, 'delivered')
        self.assertIn('contoh-uji.co.id/b', request.with_user(self.gudang).result_html)

    def test_pages_from_before_the_request_do_not_finish_it(self):
        product = self.make_product()
        self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/lama'})
        request = self.ask('web_listing', products=product)
        self.assertEqual(request.state, 'brief_ready')

    def test_website_request_with_named_sites_waits_for_all_of_them(self):
        product = self.make_product()
        request = self.ask('web_listing', products=product)
        action = request.with_user(self.writer).action_plan_websites()
        plan = self.env['clickerp.publish.plan'].with_user(self.writer).with_context(**action['context']).create({'website_ids': [(6, 0, (self.site | self.site2).ids)]})
        plan.action_apply()
        self.assertEqual((request.website_ids, request.state), (self.site | self.site2, 'in_production'))
        content = self.content(product)
        self.publish(content)
        self.assertEqual((request.state, request.publication_ids), ('in_production', content.publication_ids))
        self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', self.site2.id)]).with_user(self.writer).url = 'https://toko-uji.co.id/p'
        self.assertEqual(request.state, 'delivered')
