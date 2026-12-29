"""Datasheet, permintaan materi, katalog, dan halaman website ikut pindah saat produk digabung."""
import base64
import json
import unittest

from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .test_merge import MergeCommon


@tagged('post_install', '-at_install')
class TestMergeContent(MergeCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pi.product.website' not in cls.env or 'pi.creative.request' not in cls.env:
            raise unittest.SkipTest('butuh modul konten')
        cls.site, cls.other = cls.env['pi.website'].create([
            {'name': 'Situs Gabung', 'base_url': 'https://gabung-uji.co.id'}, {'name': 'Toko Gabung', 'base_url': 'https://toko-gabung.co.id'}])

    def page(self, product, site=None, **vals):
        return self.env['pi.product.website'].create({'product_tmpl_id': product.id, 'website_id': (site or self.site).id, **vals})

    def test_datasheet_request_and_catalog_follow(self):
        folder = self.env['clickerp.documents.folder'].create({'name': 'Uji Gabung'})
        sheets = self.env['clickerp.documents.document'].create([
            {'name': 'Datasheet.pdf', 'folder_id': folder.id, 'datas': base64.b64encode(b'x').decode(), 'res_model': record._name, 'res_id': record.id}
            for record in (self.b, self.b.product_variant_id)])
        other = self.env['clickerp.documents.document'].create({'name': 'Bukan', 'folder_id': folder.id, 'res_model': 'res.partner', 'res_id': self.b.id})
        request = self.env['pi.creative.request'].create({'title': 'Brosur Gabung', 'type': 'graphic', 'product_ids': [(6, 0, self.b.ids)]})
        catalog = self.env['pi.catalog'].create({'title': 'Katalog Gabung', 'product_ids': [(6, 0, (self.a | self.b).ids)]})
        log = self.merge()
        self.assertEqual([(d.res_model, d.res_id) for d in sheets],
                         [('product.template', self.a.id), ('product.product', self.a.product_variant_id.id)])
        self.assertEqual(other.res_id, self.b.id)
        self.assertEqual(request.product_ids, self.a)
        self.assertEqual(catalog.product_ids, self.a)
        for part in ('Datasheet.pdf', request.display_name, catalog.display_name):
            self.assertIn(part, log.moved)

    def test_compiled_catalog_must_be_compiled_again(self):
        self.b.sudo().write({'pi_state': 'active'})
        self.a.sudo().write({'pi_state': 'active'})
        catalog = self.env['pi.catalog'].create({'title': 'Katalog Tersusun', 'product_ids': [(6, 0, self.b.ids)]})
        catalog.action_compile()
        self.merge()
        self.assertEqual((catalog.state, catalog.product_ids), ('draft', self.a))

    def test_page_without_clash_moves(self):
        page = self.page(self.b, url='https://gabung-uji.co.id/b')
        self.merge()
        self.assertEqual((page.product_tmpl_id, page.url), (self.a, 'https://gabung-uji.co.id/b'))

    def test_clashing_pages_become_one_without_losing_a_url(self):
        kept = self.page(self.a, url='https://gabung-uji.co.id/a')
        lost = self.page(self.b, url='https://gabung-uji.co.id/b', note='Catatan lama')
        empty = self.page(self.a, self.other)
        filler = self.page(self.b, self.other, url='https://toko-gabung.co.id/b')
        log = self.merge()
        self.assertEqual((kept.url, kept.note), ('https://gabung-uji.co.id/a', 'Catatan lama'))
        row = self.env['pi.url.history'].search([('old_url', '=', 'https://gabung-uji.co.id/b')])
        self.assertEqual((row.new_url, row.kind, row.redirect, row.user_id), ('https://gabung-uji.co.id/a', 'merged', True, self.manager))
        self.assertEqual(empty.url, 'https://toko-gabung.co.id/b', 'alamat satu-satunya dipakai terus')
        self.assertTrue((lost | filler).exists(), 'tidak ada baris yang dihapus')
        self.assertFalse((lost | filler).filtered('url'), 'alamat lama tidak lagi diperiksa atas nama produk arsip')
        self.assertIn('Situs Gabung', log.moved)
        self.assertIn('https://gabung-uji.co.id/b', log.kept)

    def live(self, product, title, rev=None):
        """Konten yang sedang tayang, dibuat langsung supaya tes ini tidak mengulang alur persetujuan."""
        content = internal(self.env['pi.content']).create({'title': title, 'state': 'published', 'product_ids': [(6, 0, product.ids)], 'website_ids': [(6, 0, self.site.ids)]})
        version = internal(self.env['pi.content.version']).create({
            'content_id': content.id, 'body': '<p>x</p>', 'state': 'approved', 'spec_snapshot_json': json.dumps({str(p.id): p.pi_spec_revision for p in product})})
        internal(version).write({'approved_scope_json': version._current_scope()})
        internal(version).write({'content_hash': version._hash()})
        return internal(self.env['pi.publication']).create({'content_version_id': version.id, 'website_id': self.site.id, 'state': 'published',
                                                            'url': f'https://gabung-uji.co.id/{title.lower()}'})

    def specs(self, product, low, high):
        self.env['pi.product.spec'].create({'product_tmpl_id': product.id, 'attribute_id': self.env.ref('clickerp_pi_dossier.attr_air_speed').id, 'value_min': low, 'value_max': high})

    def problems(self, publication):
        self.env.invalidate_all()
        return self.env['pi.content.sources'].problems(publication.content_version_id)

    def test_same_specs_keep_every_page_fresh(self):
        (self.a | self.b).write({'pi_state': 'active'})
        self.specs(self.b, 0.4, 30)
        self.b.pi_brand = 'XQ'
        old, own = self.live(self.b, 'Lama'), self.live(self.a, 'Sendiri')
        self.assertFalse(self.problems(old) + self.problems(own))
        log = self.merge()
        self.assertEqual((self.a.pi_spec_ids.value_max, self.a.pi_brand), (30, 'XQ'))
        self.assertFalse(self.problems(old), 'angkanya sama, jadi tidak perlu ditulis ulang')
        self.assertFalse(self.problems(own))
        self.assertFalse(log.effects)
        self.env['clickerp.domain.event']._cron_process()
        self.assertEqual({p.content_id.state for p in old | own}, {'published'})

    def test_different_specs_are_named_before_and_after(self):
        (self.a | self.b).write({'pi_state': 'active'})
        self.specs(self.a, 0.4, 30)
        self.specs(self.b, 0.4, 20)
        old, own = self.live(self.b, 'Lama'), self.live(self.a, 'Sendiri')
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create({'kind': 'product', 'product_a_id': self.a.id, 'product_b_id': self.b.id, 'keep': 'a'})
        self.assertIn('"Lama"', wizard.effects)
        self.assertNotIn('"Sendiri"', wizard.effects)
        log = self.merge()
        self.assertIn('"Lama"', log.effects)
        self.assertTrue(self.problems(old))
        self.assertFalse(self.problems(own))

    def test_consequences_are_shown_before_merging(self):
        (self.a | self.b).write({'pi_state': 'active'})
        self.page(self.a)
        page = self.live(self.a, 'Tayang')
        catalog = self.env['pi.catalog'].create({'title': 'Katalog Tersusun', 'product_ids': [(6, 0, self.b.ids)]})
        catalog.action_compile()
        self.page(self.b, intent='do_not_publish', intent_reason='Dilarang prinsipal')
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create({'kind': 'product', 'product_a_id': self.a.id, 'product_b_id': self.b.id, 'keep': 'a'})
        for part in ('Situs Gabung', 'Dilarang prinsipal', 'Tayang @ Situs Gabung', 'Katalog Tersusun'):
            self.assertIn(part, wizard.effects)
        wizard.action_merge()
        log = self.env['clickerp.merge.log'].search([('loser_ref', '=', self.b.id)])
        for part in ('Dilarang prinsipal', 'Tayang @ Situs Gabung', 'Katalog Tersusun'):
            self.assertIn(part, log.effects)
        self.assertEqual((page.state, catalog.state), ('unpublish_requested', 'draft'))
        page_row = self.env['pi.product.website'].search([('product_tmpl_id', '=', self.a.id)])
        page_row.intent = 'publish'
        self.assertEqual(page.state, 'published', 'larangan bawaan penggabungan juga bisa dilepas')

    def test_ban_of_the_old_product_is_not_lost(self):
        kept = self.page(self.a, url='https://gabung-uji.co.id/a')
        self.page(self.b, intent='do_not_publish', intent_reason='Dilarang prinsipal')
        self.merge()
        self.assertEqual((kept.intent, kept.intent_reason), ('do_not_publish', 'Dilarang prinsipal'))

