"""Paket terbit: menyalin sekaligus, alamat yang diusulkan, dan pemeriksaan halaman sebelum "Catat Terbit" (tanpa jaringan sungguhan)."""
import socket
import time
from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from ..models import linkcheck
from ..models.linkcheck import LinkChecker
from .common import PUBLIC_IP, ContentCommon

URL = 'https://www.contoh-uji.co.id/cara-kerja-anemometer'


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestPublishPackage(ContentCommon):

    def scheduled(self, **vals):
        content = self.content(self.make_product(), **vals)
        self.approve(content)
        content.with_user(self.writer).action_schedule()
        return content, content.publication_ids.with_user(self.writer)

    # ------------------------------------------------------------------ salin
    def test_package_holds_everything_of_the_approved_version(self):
        content = self.content(self.make_product())
        content.with_user(self.writer).action_start()
        version = content.current_version_id.with_user(self.writer)
        version.write({'seo_title': 'Anemometer: cara kerja & <fungsi>', 'seo_description': 'Ringkasan singkat.'})
        self.approve(content, body='<p>Udara <b>mengalir</b>.</p><p><img src="/web/image/7"></p>')
        content.with_user(self.writer).action_schedule()
        for source in (version, content.with_user(self.writer), content.publication_ids.with_user(self.writer)):
            action = source.action_copy_package()
            self.assertEqual((action['type'], action['tag']), ('ir.actions.client', 'clickerp_copy_package'))
            html, text = action['params']['html'], action['params']['text']
            self.assertIn('<h1>Cara kerja anemometer</h1>', html)
            self.assertIn('<b>mengalir</b>', html)
            self.assertIn('Anemometer: cara kerja &amp; &lt;fungsi&gt;', html)
            for part in ('Cara kerja anemometer', 'mengalir', 'Anemometer: cara kerja & <fungsi>', 'Ringkasan singkat.', 'cara-kerja-anemometer'):
                self.assertIn(part, text)
            self.assertNotIn('<p>', text)
            self.assertIn('1 gambar', action['params']['message'], 'gambarnya tersimpan di ClickERP, jadi tidak ikut tertempel')

    def test_unapproved_or_replaced_version_cannot_be_copied(self):
        content = self.content(self.make_product())
        with self.assertRaisesRegex(UserError, 'disetujui'):
            content.with_user(self.writer).action_copy_package()
        content.with_user(self.writer).action_start()
        draft = content.current_version_id.with_user(self.writer)
        with self.assertRaisesRegex(UserError, 'belum disetujui'):
            draft.action_copy_package()
        old = self.approve(content)
        content.with_user(self.writer).action_new_version()
        with self.assertRaisesRegex(UserError, 'belum disetujui'):
            content.current_version_id.with_user(self.writer).action_copy_package()
        self.approve(content, body='<p>Isi baru.</p>')
        with self.assertRaisesRegex(UserError, 'versi yang lebih baru'):
            old.with_user(self.writer).action_copy_package()

    def test_package_with_changed_sources_is_refused(self):
        product = self.make_product()
        content = self.content(product)
        version = self.approve(content)
        product.sudo().write({'pi_blocked': True, 'pi_block_reason': 'recall'})
        with self.assertRaisesRegex(UserError, 'Buat Versi Baru'):
            version.with_user(self.writer).action_copy_package()

    # ------------------------------------------------------------------ alamat
    def test_page_address_is_suggested_from_website_and_slug(self):
        self.site.article_path = '/artikel/'
        content, publications = self.scheduled(website_ids=[(6, 0, (self.site | self.site2).ids)])
        first = publications.filtered(lambda p: p.website_id == self.site)
        second = publications - first
        self.assertEqual(first.url, 'https://www.contoh-uji.co.id/artikel/cara-kerja-anemometer')
        self.assertEqual(second.url, 'https://toko-uji.co.id/cara-kerja-anemometer')
        self.assertEqual(first.state, 'scheduled', 'usulan bukan tanda sudah tayang')
        second.url = 'https://toko-uji.co.id/ditulis-sendiri'
        content.with_user(self.writer).action_new_version()
        content.current_version_id.with_user(self.writer).seo_slug = 'Anemometer Baru'
        self.approve(content)
        content.with_user(self.writer).action_schedule()
        self.assertEqual(first.url, 'https://www.contoh-uji.co.id/artikel/anemometer-baru', 'usulan mengikuti slug versi baru')
        self.assertEqual(second.url, 'https://toko-uji.co.id/ditulis-sendiri', 'alamat yang ditulis orang tidak diganti')

    def test_live_page_keeps_its_address(self):
        content = self.content(self.make_product())
        self.publish(content, url='https://www.contoh-uji.co.id/lama')
        content.with_user(self.writer).action_new_version()
        self.approve(content, body='<p>Isi baru.</p>')
        content.with_user(self.writer).action_schedule()
        self.assertEqual(content.publication_ids.filtered(lambda p: p.state == 'scheduled').url, 'https://www.contoh-uji.co.id/lama')

    def test_address_follows_the_chosen_website_in_the_form(self):
        content = self.content(self.make_product(), website_ids=[(6, 0, (self.site | self.site2).ids)])
        version = self.approve(content)
        form = Form(self.env['pi.publication'].with_user(self.writer))
        form.content_version_id = version
        form.website_id = self.site
        self.assertEqual(form.url, URL)
        form.website_id = self.site2
        self.assertEqual(form.url, 'https://toko-uji.co.id/cara-kerja-anemometer')
        form.url = 'https://toko-uji.co.id/pilihan-sendiri'
        self.assertEqual(form.save().url, 'https://toko-uji.co.id/pilihan-sendiri')

    # ------------------------------------------------------------------ catat terbit
    def _doubt(self, publication, words):
        action = publication.action_publish()
        self.assertEqual((action['res_model'], action['target']), ('pi.publication.confirm', 'new'))
        self.assertEqual(publication.state, 'scheduled', 'belum dianggap terbit')
        wizard = self.env['pi.publication.confirm'].with_user(self.writer).browse(action['res_id'])
        self.assertIn(words, wizard.note)
        return wizard

    def test_open_page_with_the_right_title_is_recorded_at_once(self):
        _content, publication = self.scheduled()
        self.pages[URL] = 200, None, 'text/html', b'<html><head><title>Cara Kerja  Anemometer | Situs Uji</title></head></html>'
        self.assertIs(publication.action_publish(), True)
        self.assertEqual(publication.state, 'published')
        self.assertEqual(self.page_requests, [(URL, PUBLIC_IP)])

    def test_page_that_cannot_be_opened_is_not_recorded_until_confirmed(self):
        content, publication = self.scheduled()
        self.pages[URL] = self.html('Tidak ada', status=404)
        wizard = self._doubt(publication, '404')
        with self.assertRaises(AccessError):
            wizard.with_user(self.sales).action_confirm()
        wizard.action_confirm()
        self.assertEqual((publication.state, content.state), ('published', 'published'))
        self.assertIn('404', str(publication.message_ids.mapped('body')), 'alasannya tercatat')

    def test_page_with_another_title_warns(self):
        _content, publication = self.scheduled()
        self.pages[URL] = self.html('Beranda Situs Uji')
        self.assertIn('Beranda Situs Uji', self._doubt(publication, 'Cara kerja anemometer').note)
        self.pages[URL] = 200, None, 'application/pdf', b'%PDF-1.7'
        self._doubt(publication, 'Judul')

    def test_seo_title_also_counts(self):
        content = self.content(self.make_product())
        content.with_user(self.writer).action_start()
        content.current_version_id.with_user(self.writer).seo_title = 'Panduan Anemometer'
        self.approve(content)
        content.with_user(self.writer).action_schedule()
        self.pages[URL] = self.html('Panduan anemometer')
        self.assertIs(content.publication_ids.with_user(self.writer).action_publish(), True)

    def test_server_without_internet_never_blocks_recording(self):
        _content, publication = self.scheduled()
        self.dns['www.contoh-uji.co.id'] = socket.gaierror()
        self._doubt(publication, 'tidak ditemukan')
        self.dns.clear()
        self.pages[URL] = socket.timeout()
        self._doubt(publication, 'tidak menjawab')

        def hang(*_args):
            time.sleep(1.5)
        started = time.monotonic()
        with patch.object(self.env.registry['pi.link.checker'], '_resolve', hang), patch.object(linkcheck, 'PAGE_TIMEOUT', 0.2):
            wizard = self._doubt(publication, 'tidak')
        self.assertLess(time.monotonic() - started, 1.2, 'pencarian nama domain yang macet ditinggalkan')
        wizard.action_confirm()
        self.assertEqual(publication.state, 'published')

    def test_page_check_never_leaves_the_registered_domain(self):
        _content, publication = self.scheduled()
        for target in ('https://169.254.169.254/latest', 'https://lain.example.org/x', 'http://www.contoh-uji.co.id/x', '//10.0.0.1/'):
            self.page_requests.clear()
            self.pages[URL] = 302, target, '', b''
            self._doubt(publication, 'tidak')
            self.assertEqual(self.page_requests, [(URL, PUBLIC_IP)], target)
        self.page_requests.clear()
        self.dns['www.contoh-uji.co.id'] = ['10.0.0.5']
        self._doubt(publication, 'jaringan internal')
        self.assertEqual(self.page_requests, [])
        self.dns.clear()
        self.pages[URL] = 301, '/cara-kerja-anemometer/', '', b''
        self.assertIs(publication.action_publish(), True, 'pengalihan di domain yang sama boleh diikuti')

    def test_http_page_is_not_contacted(self):
        _content, publication = self.scheduled()
        publication.url = 'http://www.contoh-uji.co.id/cara'
        self._doubt(publication, 'https')
        self.assertEqual(self.page_requests, [])

    def test_website_with_checking_off_is_recorded_directly(self):
        _content, publication = self.scheduled()
        self.site.check_links = False
        self.assertIs(publication.action_publish(), True)
        self.assertEqual(self.page_requests, [])

    def test_real_page_request_is_limited_and_carries_no_credentials(self):
        client, server = socket.socketpair()
        self.addCleanup(server.close)
        server.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 999999999\r\n\r\n' + b'x' * 3000)
        context = MagicMock()
        context.wrap_socket.side_effect = lambda sock, server_hostname: sock
        with patch.object(socket, 'create_connection', MagicMock(return_value=client)), patch('ssl.create_default_context', return_value=context), \
                patch.object(linkcheck, 'PAGE_BYTES', 1000):
            status, _location, kind, body = LinkChecker._fetch_page(self.env['pi.link.checker'], 'www.contoh-uji.co.id', 443, PUBLIC_IP, '/a')
        self.assertEqual((status, kind, len(body)), (200, 'text/html', 1000))
        sent = server.recv(4096).decode()
        self.assertTrue(sent.startswith('GET /a HTTP/1.1\r\n'), sent)
        for header in ('cookie', 'authorization', 'referer'):
            self.assertNotIn(header, sent.lower())
