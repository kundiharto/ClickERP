"""Alamat halaman yang diganti selalu meninggalkan jejak, dan yang pernah tayang menjadi calon pengalihan."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

from .test_controls import ControlCommon

BASE = 'https://www.contoh-uji.co.id'


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestUrlHistory(ControlCommon):

    def history(self, **find):
        return self.env['pi.url.history'].search([(k, '=', v) for k, v in find.items()])

    def change(self, record, url, **vals):
        action = record.with_user(self.writer).action_change_url()
        wizard = Form(self.env[action['res_model']].with_user(self.writer).with_context(action['context']))
        wizard.new_url = url
        for key, value in vals.items():
            wizard[key] = value
        return wizard.save().action_apply()

    # ------------------------------------------------------------------ pemetaan
    def test_mapping_change_is_recorded(self):
        product = self.make_product('Alat Pindah')
        mapping = self.plan(product, intent='publish', url=f'{BASE}/lama')
        self.assertFalse(self.history(old_url=f'{BASE}/lama'))
        mapping.url = f'{BASE}/baru'
        row = self.history(old_url=f'{BASE}/lama')
        self.assertEqual((row.new_url, row.user_id, row.website_id, row.redirect), (f'{BASE}/baru', self.writer, self.site, True))
        self.assertIn('Alat Pindah', row.name)
        self.assertTrue(row.create_date and row.kind)
        mapping.url = False
        self.assertFalse(self.history(old_url=f'{BASE}/baru').new_url)
        mapping.url = f'{BASE}/lagi'
        mapping.unlink()
        self.assertEqual(self.history(old_url=f'{BASE}/lagi').kind, 'removed')

    def test_same_address_is_not_a_change(self):
        mapping = self.plan(self.make_product(), intent='publish', url=f'{BASE}/lama')
        mapping.url = f'{BASE}/lama'
        self.assertFalse(self.history(old_url=f'{BASE}/lama'))

    # ------------------------------------------------------------------ publikasi
    def test_live_address_is_changed_with_the_button(self):
        _version, publication = self.publish(self.content(self.make_product()), url=f'{BASE}/lama')
        with self.assertRaisesRegex(UserError, 'Ganti Alamat'):
            publication.with_user(self.writer).url = f'{BASE}/baru'
        self.change(publication, f'{BASE}/baru', reason='Struktur situs ditata ulang')
        self.assertEqual((publication.url, publication.state), (f'{BASE}/baru', 'published'))
        row = self.history(old_url=f'{BASE}/lama')
        self.assertEqual((row.new_url, row.kind, row.redirect, row.reason, row.user_id),
                         (f'{BASE}/baru', 'moved', True, 'Struktur situs ditata ulang', self.writer))

    def test_wrong_note_is_not_a_redirect(self):
        _version, publication = self.publish(self.content(self.make_product()), url=f'{BASE}/salh')
        self.change(publication, f'{BASE}/salah', kind='correction')
        self.assertFalse(self.history(old_url=f'{BASE}/salh').redirect)

    def test_new_address_must_be_valid_and_different(self):
        _version, publication = self.publish(self.content(self.make_product()), url=f'{BASE}/lama')
        for url in (f'{BASE}/lama', 'https://lain.example.org/x'):
            with self.assertRaises(Exception):
                self.change(publication, url)
        self.assertEqual(publication.url, f'{BASE}/lama')

    def test_new_version_keeps_the_live_slug(self):
        content = self.content(self.make_product())
        self.publish(content, url=f'{BASE}/alamat-tayang')
        content.with_user(self.writer).action_new_version()
        draft = content.current_version_id.with_user(self.writer)
        self.assertEqual(draft.seo_slug, 'alamat-tayang')
        with self.assertRaisesRegex(UserError, 'Ganti Alamat'):
            draft.seo_slug = 'slug-lain'
        draft.write({'title': 'Judul lain', 'seo_slug': 'alamat-tayang'})
        self.approve(content, body='<p>Isi baru.</p>')
        publication = self.scheduled(content)
        self.assertEqual(publication.url, f'{BASE}/alamat-tayang')
        self.assertIn('alamat-tayang', publication.action_copy_package()['params']['text'])

    def test_replacement_moves_only_on_purpose(self):
        content = self.content(self.make_product())
        self.publish(content, url=f'{BASE}/lama')
        content.with_user(self.writer).action_new_version()
        self.approve(content, body='<p>Isi baru.</p>')
        publication = self.scheduled(content)
        with self.assertRaisesRegex(UserError, 'Ganti Alamat'):
            publication.url = f'{BASE}/diam-diam'
        self.change(publication, f'{BASE}/baru', reason='Nama produk berubah')
        self.assertFalse(self.history(old_url=f'{BASE}/lama'), 'belum tayang, jadi belum pindah')
        self.assertIn('SLUG\nbaru\n', publication.action_copy_package()['params']['text'])
        publication.action_publish()
        row = self.history(old_url=f'{BASE}/lama')
        self.assertEqual((row.new_url, row.redirect, row.reason), (f'{BASE}/baru', True, 'Nama produk berubah'))

    def test_slug_never_changes_for_page_that_was_never_live(self):
        content = self.content(self.make_product())
        content.with_user(self.writer).action_start()
        content.current_version_id.with_user(self.writer).seo_slug = 'pilihan-penulis'
        self.approve(content)
        publication = self.scheduled(content)
        self.assertEqual(publication.url, f'{BASE}/pilihan-penulis')
        publication.url = f'{BASE}/belum-tayang'
        publication.url = f'{BASE}/belum-tayang-2'
        self.assertEqual(self.history(old_url=f'{BASE}/belum-tayang').redirect, False)

    # ------------------------------------------------------------------ calon pengalihan
    def moved(self, url='a', **vals):
        _version, publication = self.publish(self.content(self.make_product(), **vals), url=f'{BASE}/{url}')
        return publication

    def redirects(self):
        rows = self.env['pi.url.history'].search([('redirect', '=', True), ('website_id', '=', self.site.id)])
        self.assertTrue(all(rows.mapped('redirect')))
        return {row.old_url.removeprefix(BASE): row.target_url.removeprefix(BASE) for row in rows}

    def test_going_back_leaves_no_loop(self):
        publication = self.moved()
        self.change(publication, f'{BASE}/b')
        self.assertEqual(self.redirects(), {'/a': '/b'})
        self.change(publication, f'{BASE}/a')
        self.assertEqual(self.redirects(), {'/b': '/a'}, 'a dipakai lagi, jadi tidak dialihkan')

    def test_chain_goes_straight_to_the_last_address(self):
        publication = self.moved()
        for url in 'bcd':
            self.change(publication, f'{BASE}/{url}')
        self.assertEqual(self.redirects(), {'/a': '/d', '/b': '/d', '/c': '/d'})
        publication.with_user(self.writer).action_request_unpublish()
        publication.with_user(self.writer).action_confirm_unpublished()
        self.assertEqual(self.redirects(), {}, 'tidak mengalihkan ke halaman yang sudah turun')

    def test_old_address_used_by_another_page_is_not_redirected(self):
        publication = self.moved()
        self.change(publication, f'{BASE}/b')
        self.moved('a/', title='Halaman lain')
        self.assertEqual(self.redirects(), {})

    def test_address_of_another_page_is_refused_by_name(self):
        self.moved(title='Panduan Lama')
        other = self.moved('b', title='Panduan Lain')
        with self.assertRaisesRegex(UserError, 'Panduan Lama'):
            self.change(other, 'https://contoh-uji.co.id/a/')
        waiting = self.content(self.make_product(), title='Panduan Ketiga')
        self.approve(waiting)
        publication = self.scheduled(waiting)
        with self.assertRaisesRegex(UserError, 'Panduan Lama'):
            publication.url = f'{BASE}/a'
        with self.assertRaisesRegex(UserError, 'Panduan Lama'):
            self.plan(self.make_product('Tak Terkait'), intent='publish', url=f'{BASE}/a')

    def test_suggestion_never_points_to_a_used_address(self):
        first = self.content(self.make_product())
        self.publish(first, url=f'{BASE}/cara-kerja-anemometer')
        second = self.content(self.make_product('Kembar'))
        self.approve(second)
        self.assertFalse(self.scheduled(second).url, 'penulisnya memilih alamat lain')

    def test_products_on_one_page_may_share_its_address(self):
        content = self.content(self.make_product('Seri A') | self.make_product('Seri B'))
        self.publish(content, url=f'{BASE}/seri')
        pages = self.env['pi.product.website'].with_user(self.writer).search([('product_tmpl_id', 'in', content.product_ids.ids)])
        for page in pages:
            page.url = f'{BASE}/seri'
        self.assertEqual(pages.mapped('url'), [f'{BASE}/seri'] * 2)

    def test_deleting_a_product_keeps_its_addresses(self):
        product = self.make_product('Alat Dihapus')
        self.plan(product, intent='publish', url=f'{BASE}/hapus')
        product.sudo().unlink()
        row = self.history(old_url=f'{BASE}/hapus')
        self.assertEqual((row.kind, row.new_url), ('removed', False))
        self.assertIn('Alat Dihapus', row.name)

    # ------------------------------------------------------------------ daftar dan hak
    def test_history_cannot_be_touched_and_only_the_team_reads_it(self):
        mapping = self.plan(self.make_product(), intent='publish', url=f'{BASE}/lama')
        mapping.url = f'{BASE}/baru'
        row = self.history(old_url=f'{BASE}/lama')
        for user in (self.writer, self.editor, self.env.user):
            with self.assertRaises(AccessError):
                row.with_user(user).write({'old_url': 'x'})
            with self.assertRaises(AccessError):
                row.with_user(user).unlink()
            with self.assertRaises(AccessError):
                self.env['pi.url.history'].with_user(user).create({'website_id': self.site.id, 'old_url': 'x'})
        self.assertEqual(self.env['pi.url.history'].with_user(self.writer).search([('id', '=', row.id)]), row)
        with self.assertRaises(AccessError):
            self.env['pi.url.history'].with_user(self.sales).search([])
        other = self.env['res.company'].create({'name': 'PT Lain Alamat'})
        self.site.sudo().company_id = other
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertFalse(self.env['pi.url.history'].with_user(self.writer).search([('id', '=', row.id)]))
        self.assertIn('pi.url.history', WRITE_DENIED_MODELS)

    def test_views_load(self):
        for view in ('list', 'form', 'search'):
            self.env['pi.url.history'].with_user(self.writer).get_view(view_type=view)
        menu = self.env.ref('clickerp_pi_content.menu_pi_url_history')
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.writer)._visible_menu_ids())
        self.assertNotIn(menu.id, self.env['ir.ui.menu'].with_user(self.sales)._visible_menu_ids())
