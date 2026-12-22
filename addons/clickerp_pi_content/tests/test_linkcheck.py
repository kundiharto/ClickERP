import socket
from datetime import timedelta
from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.clickerp_pi_core.models.util import internal

from ..models.linkcheck import LinkChecker, _PinnedHTTPConnection, is_public_address
from .common import PUBLIC_IP, ContentCommon


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestLinkCheck(ContentCommon):

    def mapping(self, path='/produk/a', product=None):
        return self.env['pi.product.website'].with_user(self.writer).create({
            'product_tmpl_id': (product or self.make_product()).id, 'website_id': self.site.id,
            'url': 'https://www.contoh-uji.co.id' + path})

    def check(self, url):
        return self.env['pi.link.checker']._check(url, self.site)

    # ------------------------------------------------------------------ registri & URL
    def test_website_rejects_internal_or_odd_addresses(self):
        Site = self.env['pi.website'].with_user(self.editor)
        for bad in ('http://localhost', 'http://127.0.0.1', 'http://[::1]/', 'http://10.0.0.5', 'http://server.local', 'http://db',
                    'ftp://contoh.co.id', 'https://user:pw@contoh.co.id', 'https://contoh.co.id:8443', 'https://2130706433',
                    'https://0x7f.0.0.1', 'https://169.254.169.254/latest', 'https://a.co\\@127.0.0.1', 'bukan url'):
            with self.assertRaises(ValidationError, msg=bad):
                Site.create({'name': 'x', 'base_url': bad})

    def test_only_manager_registers_website_and_domain_is_unique(self):
        with self.assertRaises(AccessError):
            self.env['pi.website'].with_user(self.writer).create({'name': 'x', 'base_url': 'https://lain.co.id'})
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.env['pi.website'].with_user(self.editor).create({'name': 'ganda', 'base_url': 'https://contoh-uji.co.id'})

    def test_url_must_be_on_registered_domain(self):
        product = self.make_product()
        Mapping = self.env['pi.product.website'].with_user(self.writer)
        for bad in ('https://jahat.example.org/x', 'https://contoh-uji.co.id.jahat.org/x', 'halaman produk kami', 'https://toko-uji.co.id/x'):
            with self.assertRaises(ValidationError, msg=bad):
                Mapping.create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': bad})
        ok = Mapping.create({'product_tmpl_id': product.id, 'website_id': self.site.id, 'url': 'https://contoh-uji.co.id/tanpa-www'})
        self.assertEqual(ok.link_state, 'unchecked')
        with self.assertRaises(ValidationError):
            self.site.with_user(self.editor).write({'base_url': 'https://domain-baru.co.id'})

    # ------------------------------------------------------------------ SSRF
    def test_address_classification(self):
        for ip in ('127.0.0.1', '10.1.2.3', '172.16.0.1', '192.168.1.1', '169.254.169.254', '100.64.0.1', '0.0.0.0', '224.0.0.1',
                   '255.255.255.255', '::1', '::', 'fe80::1', 'fc00::1', '::ffff:127.0.0.1', '::ffff:10.0.0.1', '2002:7f00:1::',
                   '64:ff9b::7f00:1', 'ff02::1', 'fe80::1%en0', 'bukan-ip'):
            self.assertFalse(is_public_address(ip), ip)
        for ip in (PUBLIC_IP, '8.8.8.8', '2606:4700:4700::1111'):
            self.assertTrue(is_public_address(ip), ip)

    def test_private_dns_answers_are_never_contacted(self):
        for answers in (['127.0.0.1'], ['10.0.0.1'], [PUBLIC_IP, '192.168.0.1'], ['::1'], []):
            self.dns['www.contoh-uji.co.id'] = answers
            result = self.check('https://www.contoh-uji.co.id/a')
            self.assertEqual(result['kind'], 'hard', answers)
        self.assertEqual(self.requests, [])

    def test_request_goes_to_the_checked_address(self):
        self.dns['www.contoh-uji.co.id'] = [PUBLIC_IP]
        self.assertEqual(self.check('https://www.contoh-uji.co.id/a b'.replace(' ', '%20'))['kind'], 'ok')
        self.assertEqual(self.requests, [('HEAD', 'https://www.contoh-uji.co.id/a%20b', PUBLIC_IP)])
        with patch.object(socket, 'create_connection', MagicMock()) as connect:
            _PinnedHTTPConnection('www.contoh-uji.co.id', 80, PUBLIC_IP, timeout=3).connect()
        connect.assert_called_once_with((PUBLIC_IP, 80), 3)

    def test_real_fetch_sends_host_header_and_reads_only_headers(self):
        """Kode sambungan yang asli dijalankan di atas pasangan soket dalam memori (tanpa jaringan)."""
        for scheme, port in (('http', 80), ('https', 443)):
            client, server = socket.socketpair()
            self.addCleanup(server.close)
            server.sendall(b'HTTP/1.1 301 Pindah\r\nLocation: /baru\r\nContent-Length: 999999999\r\n\r\n')
            context = MagicMock()
            context.wrap_socket.side_effect = lambda sock, server_hostname: sock
            with patch.object(socket, 'create_connection', MagicMock(return_value=client)) as connect, \
                    patch('ssl.create_default_context', return_value=context):
                result = LinkChecker._fetch(self.env['pi.link.checker'], 'HEAD', scheme, 'www.contoh-uji.co.id', port, PUBLIC_IP, '/a?q=1')
            self.assertEqual(result, (301, '/baru'))
            connect.assert_called_once_with((PUBLIC_IP, port), 8)
            sent = server.recv(4096).decode()
            self.assertTrue(sent.startswith('HEAD /a?q=1 HTTP/1.1\r\n'), sent)
            self.assertIn('Host: www.contoh-uji.co.id\r\n', sent)
            if scheme == 'https':
                context.wrap_socket.assert_called_once_with(client, server_hostname='www.contoh-uji.co.id')

    def test_redirects_are_revalidated(self):
        base = 'https://www.contoh-uji.co.id'
        self.responses[base + '/luar'] = (302, 'http://169.254.169.254/latest/meta-data')
        self.assertEqual(self.check(base + '/luar')['kind'], 'hard')
        self.assertEqual(len(self.requests), 1, 'tujuan pengalihan di luar domain tidak dihubungi')
        self.requests.clear()
        self.responses[base + '/pindah'] = (301, '/baru')
        self.assertEqual(self.check(base + '/pindah')['kind'], 'ok')
        self.assertEqual([r[1] for r in self.requests], [base + '/pindah', base + '/baru'])
        self.requests.clear()
        self.responses[base + '/putar'] = (302, base + '/putar')
        self.assertEqual(self.check(base + '/putar')['kind'], 'hard')
        self.assertEqual(len(self.requests), 4)
        self.requests.clear()
        self.dns['contoh-uji.co.id'] = ['127.0.0.1']
        self.responses[base + '/apex'] = (302, 'https://contoh-uji.co.id/x')
        self.assertEqual(self.check(base + '/apex')['kind'], 'hard')
        self.assertEqual(len(self.requests), 1, 'alamat privat hasil pengalihan tidak dihubungi')

    def test_status_kinds_and_get_fallback(self):
        base = 'https://www.contoh-uji.co.id'
        self.responses.update({base + '/404': (404, None), base + '/500': (500, None), base + '/429': (429, None),
                               base + '/403': (403, None), base + '/timeout': socket.timeout(),
                               ('HEAD', base + '/head'): (405, None), ('GET', base + '/head'): (200, None)})
        kinds = {p: self.check(base + '/' + p)['kind'] for p in ('404', '500', '429', '403', 'timeout', 'head')}
        self.assertEqual(kinds, {'404': 'hard', '500': 'soft', '429': 'skip', '403': 'soft', 'timeout': 'soft', 'head': 'ok'})
        self.dns['www.contoh-uji.co.id'] = socket.gaierror()
        self.assertEqual(self.check(base + '/x')['kind'], 'soft')

    # ------------------------------------------------------------------ terjadwal
    def test_broken_after_404_once_or_transient_twice_then_recovers(self):
        gone = self.mapping('/hilang')
        flaky = self.mapping('/goyang', self.make_product('Lain', pi_model='999'))
        self.responses[gone.url] = (404, None)
        self.responses[flaky.url] = (503, None)
        self.env['pi.link.checker']._cron_check_links()
        self.assertEqual((gone.link_state, flaky.link_state), ('broken', 'unchecked'))
        flaky.with_user(self.writer).action_recheck()
        self.assertEqual(flaky.link_state, 'broken')
        self.process_events()
        self.assertEqual(len(self.tasks(gone, 'content.link.broken')), 1)
        self.assertEqual(self.tasks(gone, 'content.link.broken').user_ids, self.editor)
        self.responses[gone.url] = (200, None)
        gone.with_user(self.writer).action_recheck()
        self.assertEqual(gone.link_state, 'ok')
        self.assertEqual(self.env['pi.link.check'].search_count([('res_id', '=', gone.id), ('res_model', '=', gone._name)]), 2)
        self.assertEqual(self.site.health, 'problem')

    def test_cron_skips_recently_checked_and_inactive_websites(self):
        mapping = self.mapping()
        other = self.env['pi.product.website'].with_user(self.writer).create({
            'product_tmpl_id': mapping.product_tmpl_id.id, 'website_id': self.site2.id, 'url': 'https://toko-uji.co.id/p'})
        self.site2.with_user(self.editor).check_links = False
        self.env['pi.link.checker']._cron_check_links()
        self.assertEqual(len(self.requests), 1)
        self.env['pi.link.checker']._cron_check_links()
        self.assertEqual(len(self.requests), 1, 'sudah diperiksa dalam 24 jam')
        internal(mapping.sudo()).write({'last_checked_at': self.env.cr.now() - timedelta(days=2)})
        self.env['pi.link.checker']._cron_check_links()
        self.assertEqual(len(self.requests), 2)
        self.assertFalse(other.last_checked_at)

    def test_one_failing_url_does_not_stop_the_batch(self):
        first = self.mapping('/satu')
        second = self.mapping('/dua', self.make_product('Dua', pi_model='222'))
        self.responses[first.url] = RuntimeError('tak terduga')
        with self.assertLogs('odoo.addons.clickerp_pi_content.models.linkcheck', level='ERROR'):
            self.env['pi.link.checker']._cron_check_links()
        self.assertEqual(second.link_state, 'ok')

    def test_status_fields_and_history_cannot_be_forged(self):
        mapping = self.mapping()
        for vals in ({'http_status': 200}, {'broken': False}, {'last_checked_at': self.env.cr.now()}):
            with self.assertRaises(AccessError):
                mapping.with_user(self.writer).write(vals)
        with self.assertRaises(AccessError):
            self.env['pi.link.check'].sudo().create({'url': 'x'})
        with self.assertRaises(AccessError):
            mapping.with_user(self.sales).action_recheck()
        mapping.with_user(self.writer).action_recheck()
        with self.assertRaises(AccessError):
            self.env['pi.link.check'].search([], limit=1).write({'url': 'y'})
