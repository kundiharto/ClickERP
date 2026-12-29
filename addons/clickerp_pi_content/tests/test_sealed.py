"""Isian sistem tidak bisa disusupkan lewat nilai awal dari layar (`default_...`) atau nilai bawaan pengguna."""
from odoo.tests import tagged

from .test_controls import ControlCommon


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestSealedCreate(ControlCommon):

    def forged(self, model, **defaults):
        return self.env[model].with_user(self.writer).with_context(**{f'default_{k}': v for k, v in defaults.items()})

    def test_content_and_version_start_at_the_beginning(self):
        content = self.forged('pi.content', state='published', update_reason='x').create({'title': 'Palsu', 'product_ids': [(6, 0, self.make_product().ids)]})
        self.assertEqual((content.state, content.update_reason, content.name[:3]), ('idea', False, 'KN/'))
        version = self.forged('pi.content.version', state='approved', content_hash='x', approved_scope_json='{}', approved_by=self.writer.id).create(
            {'content_id': content.id, 'body': '<p>x</p>'})
        self.assertEqual((version.state, version.content_hash, version.approved_scope_json, version.approved_by.id, version.version_no), ('draft', False, False, False, 1))

    def test_nested_and_personal_defaults(self):
        content = self.forged('pi.content').create({'title': 'Palsu'})
        self.forged('pi.content', state='approved').browse(content.id).write({'version_ids': [(0, 0, {'body': '<p>x</p>'})]})
        self.assertEqual(content.version_ids.state, 'draft')
        self.env['ir.default'].sudo().set('pi.content', 'state', 'published', user_id=self.writer.id)
        self.assertEqual(self.forged('pi.content').create({'title': 'Bawaan'}).state, 'idea')

    def test_publication_is_only_scheduled(self):
        version = self.approve(self.content(self.make_product()))
        publication = self.forged('pi.publication', state='published', published_by=self.writer.id, http_status=200, excluded=False).create(
            {'content_version_id': version.id, 'website_id': self.site.id})
        self.assertEqual((publication.state, publication.published_by.id, publication.http_status), ('scheduled', False, 0))

    def test_page_check_result_is_not_typed(self):
        page = self.forged('pi.product.website', broken=True, http_status=404, link_state='ok').create(
            {'product_tmpl_id': self.make_product().id, 'website_id': self.site.id, 'url': 'https://www.contoh-uji.co.id/x'})
        self.assertEqual((page.broken, page.http_status, page.link_state), (False, 0, 'unchecked'))

    def test_specification_is_not_born_verified(self):
        spec = self.env['pi.product.spec'].with_user(self.buyer).with_context(default_verified=True, default_verified_by=self.buyer.id).create(
            {'product_tmpl_id': self.make_air_product().id, 'attribute_id': self.attr_ip.id, 'value_enum': 'IP65'})
        self.assertFalse(spec.verified or spec.verified_by)

    def test_status_columns_have_no_quick_create(self):
        for model, view in (('pi.content', 'clickerp_pi_content.view_pi_content_kanban'), ('clickerp.documents.document', 'clickerp_pi_creative.view_pi_asset_kanban'),
                            ('pi.creative.request', 'clickerp_pi_creative.view_pi_creative_request_kanban')):
            self.assertIn('quick_create="false"', self.env[model].get_view(self.env.ref(view).id, 'kanban')['arch'], view)
