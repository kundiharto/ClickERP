from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import ContentCommon


def texts(data):
    return str(data)


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestPresence(ContentCommon):

    def test_product_360_digital_tab_lists_every_website_and_url(self):
        product = self.make_product('Produk Digital')
        content = self.content(product)
        self.publish(content)
        self.env['pi.product.website'].with_user(self.writer).create(
            {'product_tmpl_id': product.id, 'website_id': self.site2.id, 'url': 'https://toko-uji.co.id/p/1'})
        service = self.env['pi.product.360'].with_user(self.sales)
        digital = texts(service.get_tab(product.id, 'digital'))
        for needle in ('Situs Uji', 'Toko Uji', 'https://toko-uji.co.id/p/1', 'https://www.contoh-uji.co.id/artikel/anemometer', 'V1'):
            self.assertIn(needle, digital)
        self.assertIn(content.title, texts(service.get_tab(product.id, 'marketing')))
        self.assertEqual((product.pi_website_count, product.pi_content_count), (2, 1))

    def test_matrix_states_and_cell_detail(self):
        product = self.make_product('Matriks', default_code='MTX-1')
        Mapping = self.env['pi.product.website'].with_user(self.writer)
        Mapping.create({'product_tmpl_id': product.id, 'website_id': self.site.id})
        broken = Mapping.create({'product_tmpl_id': product.id, 'website_id': self.site2.id, 'url': 'https://toko-uji.co.id/x'})
        self.responses[broken.url] = (404, None)
        broken.action_recheck()
        Map = self.env['pi.presence.map'].with_user(self.sales)
        data = Map.get_matrix(search='MTX-1')
        row = data['rows'][0]
        self.assertEqual(row['cells'][str(self.site.id)]['status'], 'missing')
        self.assertEqual(row['cells'][str(self.site2.id)]['status'], 'broken')
        self.assertEqual((data['counts']['broken'], data['counts']['missing']), (1, 1))
        self.assertEqual(Map.get_matrix(only='stale', search='MTX-1')['total'], 0)
        detail = Map.get_cell(product.id, self.site2.id)
        self.assertEqual(detail['mapping']['url'], broken.url)
        outsider = self.env['res.users'].create({'name': 'Luar', 'login': 'pk_out2', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['pi.presence.map'].with_user(outsider).get_matrix()

    def test_paste_urls_never_overwrites_and_needs_no_network(self):
        first = self.make_product('Alat Satu', default_code='A-1')
        second = self.make_product('Alat Dua', default_code='A-2', pi_model='2')
        existing = self.env['pi.product.website'].with_user(self.writer).create(
            {'product_tmpl_id': second.id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/lama'})
        wizard = self.env['pi.content.url.wizard'].with_user(self.writer).create({'text': '\n'.join([
            'A-1 https://www.contoh-uji.co.id/alat-satu', 'A-2 https://www.contoh-uji.co.id/baru',
            'A-1 https://tak-terdaftar.org/x', 'tanpa url'])})
        wizard.action_analyze()
        self.assertEqual(wizard.line_ids.mapped('include'), [True, False, False, False])
        wizard.action_apply()
        self.assertEqual(self.env['pi.product.website'].search([('product_tmpl_id', '=', first.id)]).url, 'https://www.contoh-uji.co.id/alat-satu')
        self.assertEqual(existing.url, 'https://www.contoh-uji.co.id/lama')
        self.assertEqual(self.requests, [])

    def test_ideas_from_product_knowledge(self):
        product = self.make_product('Sumber Ide')
        self.env['pi.product.application'].create({'product_tmpl_id': product.id, 'name': 'saluran HVAC'})
        self.env['pi.product.faq'].create({'product_tmpl_id': product.id, 'question': 'Perlu kalibrasi?', 'answer': 'Ya', 'reviewed': True})
        self.env['pi.product.faq'].create({'product_tmpl_id': product.id, 'question': 'Belum ditinjau?', 'answer': '-'})
        self.env['clickerp.knowledge.article'].create({'name': 'Panduan HVAC', 'pi_product_ids': [(6, 0, product.ids)]})
        wizard = self.env['pi.content.idea.wizard'].with_user(self.writer).create({'product_ids': [(6, 0, product.ids)]})
        wizard.action_load()
        titles = wizard.line_ids.mapped('title')
        self.assertIn('Perlu kalibrasi?', titles)
        self.assertNotIn('Belum ditinjau?', titles)
        self.assertIn('Panduan HVAC', titles)
        with self.assertRaises(UserError):
            wizard.action_create()
        wizard.line_ids.filtered(lambda l: l.title == 'Panduan HVAC').include = True
        wizard.action_create()
        idea = self.env['pi.content'].search([('title', '=', 'Panduan HVAC')])
        self.assertEqual((idea.state, idea.product_ids, len(idea.article_ids)), ('idea', product, 1))
        wizard.action_load()
        self.assertNotIn('Panduan HVAC', wizard.line_ids.mapped('title'))

    def test_views_and_insights_load(self):
        for model in ('pi.website', 'pi.product.website', 'pi.content', 'pi.content.version', 'pi.publication', 'pi.link.check'):
            for view in ('form', 'list', 'search'):
                self.env[model].with_user(self.editor).get_view(view_type=view)
        self.env['pi.content'].with_user(self.writer).get_view(view_type='calendar')
        self.env['product.template'].with_user(self.sales).get_view(view_type='form')
        content = self.content(self.make_product())
        content._set_state('update_needed')
        from ..models.insight_rules import pi_content_stale
        self.assertTrue(pi_content_stale(self.env))
