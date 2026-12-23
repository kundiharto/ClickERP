import base64
import hashlib
import re
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from odoo import fields
from odoo.tests import tagged

from odoo.addons.clickerp_mcp.lib import cimd

from .common import BASE, McpHttpCase

VERIFIER = 'v' * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip('=')
REDIRECT = 'https://ai.example/callback?x=1'


@tagged('post_install', '-at_install', 'clickerp_mcp')
class TestOauth(McpHttpCase):

    def setUp(self):
        super().setUp()
        self.icp = self.env['ir.config_parameter'].sudo()
        self.icp.set_bool('clickerp_mcp.oauth_enabled', True)
        self.client = self.env['clickerp.mcp.client'].create({'name': 'AI Contoh', 'redirect_uris': REDIRECT})

    def _params(self, **change):
        return {'client_id': self.client.client_ref, 'redirect_uri': REDIRECT, 'response_type': 'code', 'code_challenge': CHALLENGE, 'code_challenge_method': 'S256',
                'state': 'keadaan', 'resource': BASE + '/mcp', **change}

    def _open(self, **change):
        return self.url_open('/mcp/oauth/authorize?' + urlencode(self._params(**change)), allow_redirects=False)

    def _decide(self, decision='allow', user='ada', scope=('area_sales',), **change):
        self.authenticate('mcp_' + user, f'mcp_{user}_sandi')
        page = self._open(**change)
        self.assertEqual(page.status_code, 200, page.text[:300])
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
        response = self.url_open('/mcp/oauth/authorize', data={**self._params(**change), 'csrf_token': token, 'decision': decision, **{f: '1' for f in scope}}, allow_redirects=False)
        return response, {k: v[0] for k, v in parse_qs(urlsplit(response.headers.get('Location', '')).query).items()}

    def _token(self, **data):
        return self.url_open('/mcp/oauth/token', data={'client_id': self.client.client_ref, 'resource': BASE + '/mcp', **data}, allow_redirects=False)

    def _exchange(self, code, **change):
        return self._token(**{'grant_type': 'authorization_code', 'code': code, 'redirect_uri': REDIRECT, 'code_verifier': VERIFIER, **change})

    def test_metadata(self):
        unauthorized = self.rpc('tools/list')
        self.assertIn(f'resource_metadata="{BASE}/.well-known/oauth-protected-resource/mcp"', unauthorized.headers['WWW-Authenticate'])
        resource = self.url_open('/.well-known/oauth-protected-resource/mcp').json()
        self.assertEqual((resource['resource'], resource['authorization_servers']), (BASE + '/mcp', [BASE]))
        server = self.url_open('/.well-known/oauth-authorization-server').json()
        self.assertEqual((server['issuer'], server['code_challenge_methods_supported']), (BASE, ['S256']))
        self.assertNotIn('registration_endpoint', server)

    def test_everything_off_by_default(self):
        self.icp.set_bool('clickerp_mcp.oauth_enabled', False)
        self.assertNotIn('resource_metadata', self.rpc('tools/list').headers['WWW-Authenticate'])
        for path in ('/.well-known/oauth-protected-resource', '/.well-known/oauth-authorization-server'):
            self.assertEqual(self.url_open(path).status_code, 404)
        self.assertEqual(self._token(grant_type='refresh_token').status_code, 404)

    def test_full_flow(self):
        response, back = self._decide(scope=('area_sales', 'free_search'))
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers['Location'].startswith('https://ai.example/callback?x=1&'))
        self.assertEqual((back['state'], back['iss']), ('keadaan', BASE))
        tokens = self._exchange(back['code'])
        self.assertEqual(tokens.headers['Cache-Control'], 'no-store')
        tokens = tokens.json()
        self.assertEqual((tokens['token_type'], tokens['expires_in'], tokens['scope']), ('Bearer', 3600, 'mcp:read'))
        connection = self.env['clickerp.mcp.connection'].search([('client_id', '=', self.client.id)])
        self.assertEqual((connection.user_id, connection.method, connection.free_search, connection.area_finance, connection.allow_propose), (self.user, 'oauth', True, False, False))
        self.assertEqual(self.rpc('tools/list', key=tokens['access_token']).status_code, 200)
        self.assertEqual(self.rpc('tools/list', key=tokens['refresh_token']).status_code, 401)
        # pembaruan berputar; token lama berhenti berlaku
        fresh = self._token(grant_type='refresh_token', refresh_token=tokens['refresh_token']).json()
        self.assertEqual(self.rpc('tools/list', key=tokens['access_token']).status_code, 401)
        self.assertEqual(self.rpc('tools/list', key=fresh['access_token']).status_code, 200)
        # token pembaruan lama dipakai lagi = bocor: seluruh koneksi dicabut
        self.assertEqual(self._token(grant_type='refresh_token', refresh_token=tokens['refresh_token']).json()['error'], 'invalid_grant')
        self.assertEqual(self.rpc('tools/list', key=fresh['access_token']).status_code, 401)
        self.assertEqual(self._token(grant_type='refresh_token', refresh_token=fresh['refresh_token']).status_code, 400)
        self.env.invalidate_all()
        self.assertEqual(connection.state, 'revoked')

    def test_code_rules(self):
        for change in ({'code_verifier': 'w' * 50}, {'code_verifier': ''}, {'redirect_uri': 'https://ai.example/lain'}):
            _response, back = self._decide()
            self.assertEqual(self._exchange(back['code'], **change).status_code, 400, change)
            self.assertEqual(self._exchange(back['code']).status_code, 400, 'kode hangus setelah percobaan salah')
        _response, back = self._decide()
        self.assertEqual(self._exchange(back['code'], resource='https://lain.example/mcp').json()['error'], 'invalid_target')
        self.env['clickerp.mcp.code'].sudo().search([]).expires_at = fields.Datetime.now() - timedelta(seconds=1)
        self.assertEqual(self._exchange(back['code']).status_code, 400)

    def test_code_replay_revokes(self):
        _response, back = self._decide()
        tokens = self._exchange(back['code']).json()
        self.assertEqual(self._exchange(back['code']).status_code, 400)
        self.assertEqual(self.rpc('tools/list', key=tokens['access_token']).status_code, 401)

    def test_code_belongs_to_one_client(self):
        other = self.env['clickerp.mcp.client'].create({'name': 'Lain', 'redirect_uris': REDIRECT})
        _response, back = self._decide()
        self.assertEqual(self._exchange(back['code'], client_id=other.client_ref).status_code, 400)
        self.assertEqual(self._exchange(back['code'], client_id='ngawur').status_code, 401)

    def test_denied(self):
        _response, back = self._decide('deny')
        self.assertEqual((back['error'], back['iss'], back['state']), ('access_denied', BASE, 'keadaan'))
        self.assertNotIn('code', back)

    def test_bad_requests_never_redirect_to_strangers(self):
        self.authenticate('mcp_ada', 'mcp_ada_sandi')
        for change in ({'client_id': 'ngawur'}, {'redirect_uri': 'https://jahat.example/'}, {'redirect_uri': REDIRECT + '2'}, {'redirect_uri': ''}):
            response = self._open(**change)
            self.assertEqual(response.status_code, 400, change)
            self.assertNotIn('Location', response.headers)
        for change, code in (({'code_challenge': ''}, 'invalid_request'), ({'code_challenge_method': 'plain'}, 'invalid_request'), ({'response_type': 'token'}, 'unsupported_response_type'),
                             ({'resource': 'https://lain.example/mcp'}, 'invalid_target')):
            response = self._open(**change)
            self.assertEqual(parse_qs(urlsplit(response.headers['Location']).query)['error'], [code])

    def test_consent_page_protection(self):
        self.assertIn('/web/login', self._open().headers['Location'])
        self.authenticate('mcp_tanpa_grup', 'mcp_tanpa_grup_sandi')
        self.assertEqual(self._open().status_code, 403)
        self.authenticate('mcp_ada', 'mcp_ada_sandi')
        page = self._open()
        self.assertEqual(page.headers['X-Frame-Options'], 'DENY')
        self.assertIn('ai.example', page.text)
        response = self.url_open('/mcp/oauth/authorize', data={**self._params(), 'decision': 'allow', 'area_sales': '1'}, allow_redirects=False)
        self.assertEqual(response.status_code, 400, 'tanpa csrf_token harus ditolak')

    def test_scope_must_be_chosen(self):
        response, back = self._decide(scope=())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(back)
        self.assertIn('Pilih minimal satu', response.text)

    def test_paused_connection_can_resume(self):
        """Menolak pembaruan saat dijeda tidak boleh menghanguskan token, kalau tidak “Lanjutkan” malah mencabut koneksi."""
        _response, back = self._decide()
        tokens = self._exchange(back['code']).json()
        connection = self.env['clickerp.mcp.connection'].search([('client_id', '=', self.client.id)])
        connection.action_pause()
        self.assertEqual(self._token(grant_type='refresh_token', refresh_token=tokens['refresh_token']).status_code, 400)
        connection.action_resume()
        self.assertEqual(self._token(grant_type='refresh_token', refresh_token=tokens['refresh_token']).status_code, 200)

    def test_unknown_apps_never_bounce_before_consent(self):
        self.client.kind = 'dynamic'
        self.authenticate('mcp_ada', 'mcp_ada_sandi')
        response = self._open(response_type='x')
        self.assertEqual(response.status_code, 400)
        self.assertNotIn('Location', response.headers)

    def test_revoke_endpoint(self):
        _response, back = self._decide()
        tokens = self._exchange(back['code']).json()
        self.assertEqual(self.url_open('/mcp/oauth/revoke', data={'token': tokens['refresh_token'], 'client_id': 'ngawur'}).status_code, 200)
        self.assertEqual(self.rpc('tools/list', key=tokens['access_token']).status_code, 200)
        self.url_open('/mcp/oauth/revoke', data={'token': tokens['refresh_token'], 'client_id': self.client.client_ref})
        self.assertEqual(self.rpc('tools/list', key=tokens['access_token']).status_code, 401)

    def test_identity_document(self):
        url = 'https://ai.example/client.json'
        document = {'client_name': 'AI <b>Dokumen</b>', 'redirect_uris': [REDIRECT]}
        self.authenticate('mcp_ada', 'mcp_ada_sandi')
        with patch.object(cimd, 'fetch_document', return_value=document) as fetch:
            page = self._open(client_id=url)
            self.assertEqual(page.status_code, 200, page.text[:300])
            self.assertIn('AI &lt;b&gt;Dokumen', page.text)
            self._open(client_id=url)
            self.assertEqual(fetch.call_count, 1, 'dokumen disimpan sementara')
        self.env['clickerp.mcp.client'].search([('client_ref', '=', url)]).active = False
        self.assertEqual(self._open(client_id=url).status_code, 400)
        self.icp.set_bool('clickerp_mcp.allow_documents', False)
        with patch.object(cimd, 'fetch_document', side_effect=AssertionError('jaringan')):
            self.assertEqual(self._open(client_id='https://baru.example/client.json').status_code, 400)

    def test_self_registration(self):
        def register(**data):
            return self.url_open('/mcp/oauth/register', json=data)
        self.assertEqual(register(redirect_uris=['https://a.example/cb']).status_code, 404)
        self.icp.set_bool('clickerp_mcp.allow_dynamic', True)
        response = register(client_name='Baru', redirect_uris=['http://localhost/cb'])
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('client_secret', response.json())
        for uris in (['javascript:alert(1)'], ['http://a.example/cb'], [], 'x', ['cursor://x/cb']):
            self.assertEqual(register(redirect_uris=uris).status_code, 400, uris)
        for _i in range(20):
            last = register(redirect_uris=['https://a.example/cb'])
        self.assertEqual(last.status_code, 429)
