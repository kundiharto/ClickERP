"""Produk × Website dan Beranda: keadaan dibaca dari pemiliknya."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from .common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_publish')


@tagged(*TAGS)
class TestMatrix(PublishCommon):

    def page(self, product, site=None):
        row = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', (site or self.site).id)])
        row.invalidate_recordset()
        return row.with_user(self.sales)

    def plan(self, products, sites, user=None, **vals):
        wizard = self.env['clickerp.publish.plan'].with_user(user or self.writer).with_context(active_model='product.template', active_ids=products.ids).create({'website_ids': [(6, 0, sites.ids)], **vals})
        return wizard, wizard.action_apply()

    def test_bulk_plan_creates_and_updates_without_touching_pages(self):
        a, b = self.make_product('Matriks A'), self.make_product('Matriks B', pi_model='M2')
        self.env['pi.product.website'].with_user(self.writer).create({'product_tmpl_id': a.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/a'})
        form = Form(self.env['clickerp.publish.plan'].with_user(self.writer).with_context(active_model='product.template', active_ids=(a | b).ids))
        self.assertEqual(form.product_ids.ids, (a | b).ids, 'produk yang dicentang langsung terisi')
        wizard, action = self.plan(a | b, self.site | self.site2)
        self.assertEqual(wizard.product_ids, a | b)
        self.assertIn('4 pasangan', wizard.summary)
        self.assertIn('3 rencana baru', action['params']['message'])
        self.assertEqual(self.page(a).url, 'https://www.contoh-uji.co.id/a')
        self.plan(b, self.site2, intent='do_not_publish', reason='Hanya untuk situs utama')
        self.assertEqual((self.page(b).intent, self.page(b, self.site2).intent), ('publish', 'do_not_publish'))
        self.assertEqual(self.env['pi.product.website'].search_count([('product_tmpl_id', 'in', (a | b).ids)]), 4)

    def test_only_the_content_team_plans(self):
        product = self.make_product()
        for user in (self.sales, self.gudang, self.designer):
            with self.assertRaises(AccessError):
                self.env['clickerp.publish.plan'].with_user(user).create({'product_ids': [(6, 0, product.ids)], 'website_ids': [(6, 0, self.site.ids)]}).action_apply()
        other = self.env['res.company'].create({'name': 'PT Lain Rencana'})
        foreign = self.make_product('Milik lain', pi_model='X9', company_id=other.id)
        with self.assertRaises((UserError, AccessError)):
            self.plan(foreign, self.site)

    def test_each_state_is_read_from_its_owner(self):
        product = self.make_product()
        self.plan(product, self.site | self.site2)
        row = self.page(product)
        self.assertEqual((row.content_state, row.approval_state, row.publication_state, row.live_version, row.trouble), ('none', 'none', 'none', False, False))
        self.assertEqual((row.delivery_state, row.index_state), ('manual', 'unwatched'))
        content = self.content(product)
        self.assertEqual(self.page(product).content_state, 'idea')
        self.assertEqual(self.page(product, self.site2).content_state, 'none', 'kontennya tidak ditujukan ke sana')
        content.with_user(self.writer).action_start()
        content.current_version_id.with_user(self.writer).write({'body': '<p>Isi.</p>'})
        content.current_version_id.with_user(self.writer).action_submit()
        self.assertEqual((self.page(product).content_state, self.page(product).approval_state), ('review', 'in_review'))
        content.current_version_id.approval_request_id.with_user(self.editor).action_approve()
        self.titles.append(content.current_version_id.title)
        content.with_user(self.writer).action_schedule()
        self.assertEqual((self.page(product).approval_state, self.page(product).publication_state), ('approved', 'scheduled'))
        publication = content.publication_ids.with_user(self.writer)
        publication.url = 'https://www.contoh-uji.co.id/artikel/x'
        publication.action_publish()
        row = self.page(product)
        self.assertEqual((row.publication_state, row.live_version, row.matrix_publication_id, bool(row.live_since)), ('published', 'V1', content.publication_ids, True))
        content.with_user(self.writer).action_new_version()
        row = self.page(product)
        self.assertEqual((row.content_state, row.approval_state, row.publication_state, row.live_version), ('drafting', 'draft', 'published', 'V1'), 'versi tayang dan versi yang sedang ditulis tidak tercampur')
        content.publication_ids._mark_stale('Spesifikasi berubah')
        self.assertEqual((self.page(product).publication_state, self.page(product).trouble), ('stale', 'Spesifikasi berubah'))

    def test_states_can_be_filtered_but_not_typed(self):
        product, other = self.make_product(), self.make_product('Tanpa konten', pi_model='T1')
        self.plan(product | other, self.site)
        self.content(product)
        Page = self.env['pi.product.website'].with_user(self.sales)
        mine = [('product_tmpl_id', 'in', (product | other).ids)]
        self.assertEqual(Page.search([*mine, ('content_state', '=', 'none')]).product_tmpl_id, other)
        self.assertEqual(Page.search([*mine, ('content_state', '!=', 'none')]).product_tmpl_id, product)
        self.assertEqual(Page.search_count([*mine, ('publication_state', 'in', ('none', 'scheduled'))]), 2)
        for name in ('content_state', 'approval_state', 'publication_state', 'delivery_state', 'index_state'):
            self.assertTrue(Page._fields[name].readonly and not Page._fields[name].store, name)

    def test_views_load_for_every_reader(self):
        for user in (self.sales, self.writer, self.editor, self.manager):
            for model, view in (('pi.product.website', 'view_matrix_list'), ('clickerp.product.readiness', 'view_readiness_list'), ('clickerp.product.readiness', 'view_readiness_form')):
                self.env[model].with_user(user).get_view(self.env.ref(f'clickerp_publish.{view}').id, 'form' if view.endswith('form') else 'list')
            self.env['product.template'].with_user(user).get_view(view_type='form')
            self.env['pi.creative.request'].with_user(user).get_view(view_type='form')

    # ------------------------------------------------------------------ beranda
    def test_home_shows_what_needs_attention(self):
        product = self.make_product()
        self.line('graphic_design').user_id = self.designer
        request = self.ask('graphic_design')
        content = self.content(product)
        self.publish(content)
        content.publication_ids._mark_stale('Harga berubah')
        self.env['clickerp.product.readiness']._for(product)
        data = self.env['clickerp.publish.home'].with_user(self.designer).get_data()
        self.assertTrue(data['team'])
        self.assertIn((request._name, request.id), [(r['model'], r['id']) for r in data['turns']['rows']])
        self.assertIn(content.publication_ids.id, [r['id'] for r in data['problems']['rows'] if r['model'] == 'pi.publication'])
        self.assertGreaterEqual(data['almost']['all'], 1)
        plain = self.env['clickerp.publish.home'].with_user(self.gudang).get_data()
        self.assertEqual((plain['team'], plain['almost'], plain['problems']), (False, None, None))
        self.assertEqual([r['id'] for r in plain['requests']['rows']], request.ids)
        self.assertFalse(self.env['clickerp.publish.home'].with_user(self.pembelian).get_data()['requests']['rows'])
