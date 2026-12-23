import json
import socket
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from odoo.addons.clickerp_mcp.lib import cimd, protocol
from odoo.addons.clickerp_mcp.models.ai_core import mask
from odoo.addons.clickerp_mcp.models.client import same_redirect, valid_redirect

M = protocol.META


def modern(method='tools/list', **params):
    return {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': {**params, '_meta': {M + 'protocolVersion': protocol.MODERN, M + 'clientCapabilities': {}}}}


@tagged('post_install', '-at_install', 'clickerp_mcp')
class TestProtocol(BaseCase):

    def _fail(self, data, headers=None):
        with self.assertRaises(protocol.McpError) as caught:
            protocol.parse(data if isinstance(data, bytes) else json.dumps(data).encode(), headers or {})
        return caught.exception

    def test_malformed(self):
        for data, code in ((b'{', -32700), (b'\xff\xfe', -32700), (b'[' * 50000, -32700), (b'{"jsonrpc":"2.0","id":1,"method":"x","params":{"a":NaN}}', -32700), ([], -32600), ([modern()], -32600),
                           ({'id': 1, 'method': 'x'}, -32600), ({'jsonrpc': '2.0', 'id': 1}, -32600), ({'jsonrpc': '2.0', 'id': True, 'method': 'x'}, -32600),
                           ({'jsonrpc': '2.0', 'id': None, 'method': 'x'}, -32600), ({'jsonrpc': '2.0', 'id': 1, 'method': 'x', 'params': [1]}, -32602)):
            error = self._fail(data)
            self.assertEqual((error.status, error.code), (400, code), str(data)[:60])

    def test_versions(self):
        error = self._fail(modern(), {'MCP-Protocol-Version': '1999-01-01', 'Mcp-Method': 'tools/list'})
        self.assertEqual(error.code, -32020)
        data = modern()
        data['params']['_meta'][M + 'protocolVersion'] = '1999-01-01'
        error = self._fail(data, {'MCP-Protocol-Version': '1999-01-01'})
        self.assertEqual(error.code, -32022)
        self.assertEqual(error.data, {'supported': list(protocol.SUPPORTED), 'requested': '1999-01-01'})
        self.assertFalse(protocol.parse(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'}).encode(), {'MCP-Protocol-Version': '2025-06-18'}).modern)
        self.assertEqual(protocol.negotiate('2025-06-18'), '2025-06-18')
        self.assertEqual(protocol.negotiate('2099-01-01'), '2025-11-25')

    def test_modern_headers_must_match(self):
        good = {'MCP-Protocol-Version': protocol.MODERN, 'Mcp-Method': 'tools/call', 'Mcp-Name': 'cek_stok'}
        data = modern('tools/call', name='cek_stok')
        self.assertTrue(protocol.parse(json.dumps(data).encode(), good).modern)
        self.assertTrue(protocol.parse(json.dumps(data).encode(), {**good, 'Mcp-Name': '=?base64?Y2VrX3N0b2s=?='}).modern)
        for change in ({'Mcp-Method': 'tools/list'}, {'Mcp-Name': 'lain'}, {'Mcp-Name': ''}, {'MCP-Protocol-Version': ''}, {'MCP-Protocol-Version': '2025-11-25'}, {'Mcp-Name': '=?base64?###?='}):
            self.assertEqual(self._fail(data, {**good, **change}).code, -32020, change)
        del data['params']['_meta'][M + 'clientCapabilities']
        self.assertEqual(self._fail(data, good).code, -32602)

    def test_mask(self):
        self.assertEqual(mask({'domain': [['password', '=', 'abc']], 'api_key': 'x', 'n': 1}), {'domain': [['password', '=', '***']], 'api_key': '***', 'n': 1})
        self.assertNotIn('A' * 40, mask('cmcp_' + 'A' * 40))
        self.assertEqual(mask('Toko Maju'), 'Toko Maju')

    # ---- alamat kembali
    def test_redirects(self):
        for uri in ('https://a.example/cb', 'http://localhost:1234/cb', 'http://127.0.0.1/cb', 'http://[::1]:9/cb'):
            self.assertTrue(valid_redirect(uri), uri)
        for uri in ('http://a.example/cb', 'javascript:alert(1)', 'data:text/html,x', 'https://a.example/#x', 'https://u:p@a.example/', 'https://*.example/', '', None,
                    'https://a.example/ x', 'app.contoh:/cb', 'https:///x', 'http://localhost.jahat.example/'):
            self.assertFalse(valid_redirect(uri), uri)
        self.assertTrue(valid_redirect('app.contoh://cb', allow_scheme=True))
        self.assertFalse(valid_redirect('javascript:alert(1)', allow_scheme=True))
        self.assertTrue(same_redirect('http://localhost/cb', 'http://localhost:5511/cb'))
        for a, b in (('https://a.example/cb', 'https://a.example/cb2'), ('https://a.example/cb', 'https://a.example:444/cb'), ('http://localhost/cb', 'http://localhost/lain'),
                     ('https://a.example/cb', 'https://a.example/cb?x=1'), ('http://localhost/cb', 'http://jahat.example/cb')):
            self.assertFalse(same_redirect(a, b), b)

    # ---- dokumen identitas (tanpa jaringan)
    def test_document_urls(self):
        self.assertTrue(cimd.is_document_url('https://app.example/oauth/client.json'))
        for url in ('http://app.example/c.json', 'https://app.example', 'https://app.example/', 'https://app.example:8443/c', 'https://u@app.example/c', 'https://app.example/a/../c',
                    'https://app.example/c#x', 'app_123', '', None, 'https://app.example/a b'):
            self.assertFalse(cimd.is_document_url(url), url)

    def test_internal_addresses_never_contacted(self):
        for address in ('127.0.0.1', '10.0.0.5', '192.168.1.1', '169.254.169.254', '::1', 'fd00::1', '::ffff:127.0.0.1', '100.64.0.1', '0.0.0.0', '64:ff9b::7f00:1'):
            self.assertFalse(cimd.is_public_address(address), address)
            with patch.object(socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('8.8.8.8', 443)), (2, 1, 6, '', (address, 443))]), \
                    patch.object(socket, 'create_connection', side_effect=AssertionError('jaringan disentuh')), self.assertRaises(ValueError):
                cimd.fetch_document('https://jahat.example/c.json')
        self.assertTrue(cimd.is_public_address('8.8.8.8'))

    def test_document_content(self):
        url = 'https://app.example/c.json'
        good = {'client_id': url, 'client_name': 'Aplikasi', 'redirect_uris': ['https://app.example/cb']}
        with patch.object(cimd, '_read', return_value=json.dumps(good).encode()):
            self.assertEqual(cimd.fetch_document(url)['client_name'], 'Aplikasi')
        for bad in ({**good, 'client_id': 'https://lain.example/c.json'}, {**good, 'client_name': ''}, {**good, 'redirect_uris': []}, {**good, 'redirect_uris': 'x'},
                    {**good, 'token_endpoint_auth_method': 'client_secret_basic'}, []):
            with patch.object(cimd, '_read', return_value=json.dumps(bad).encode()), self.assertRaises(ValueError):
                cimd.fetch_document(url)
        with patch.object(cimd, '_read', return_value=b'<html>'), self.assertRaises(ValueError):
            cimd.fetch_document(url)
