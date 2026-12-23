"""Masuk lewat peramban (OAuth 2.1): metadata, layar izin, penukaran kode, pembaruan, dan pencabutan token.
Semua aplikasi publik (tanpa rahasia), PKCE S256 wajib, kode sekali pakai 2 menit, token pembaruan berputar."""
import base64
import hashlib
import hmac
import json
import re
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from markupsafe import Markup

from odoo import SUPERUSER_ID, fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

from ..models.client import valid_redirect
from ..models.scope import AREAS, SCOPE_FIELDS
from ..models.token import digest
from .main import json_response

PKCE_CHALLENGE = re.compile(r'[A-Za-z0-9_-]{43}')
PKCE_VERIFIER = re.compile(r'[A-Za-z0-9._~-]{43,128}')
ANTI_FRAME = [('X-Frame-Options', 'DENY'), ('Content-Security-Policy', "frame-ancestors 'none'"), ('Referrer-Policy', 'no-referrer'), ('Cache-Control', 'no-store')]
OAUTH_PARAMS = ('client_id', 'redirect_uri', 'state', 'code_challenge', 'code_challenge_method', 'response_type', 'resource', 'scope')


def oauth_error(code, description, status=400):
    return json_response({'error': code, 'error_description': description}, status, [('Pragma', 'no-cache')])


class McpOauth(http.Controller):

    def _connection(self):
        return request.env['clickerp.mcp.connection'].with_user(SUPERUSER_ID)

    def _client(self):
        return request.env['clickerp.mcp.client'].with_user(SUPERUSER_ID)

    def _on(self):
        return self._connection()._is_enabled() and self._client()._setting('oauth_enabled')

    # ------------------------------------------------------------------ metadata
    @http.route(['/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/mcp'], type='http', auth='none', methods=['GET'],
                csrf=False, save_session=False, sitemap=False, cors='*')
    def protected_resource(self, **_kw):
        if not self._on():
            return request.not_found()
        Connection = self._connection()
        return request.make_json_response({
            'resource': Connection._endpoint(), 'authorization_servers': [Connection._base_url()], 'bearer_methods_supported': ['header'],
            'scopes_supported': ['mcp:read', 'mcp:propose'], 'resource_name': 'ClickERP'})

    @http.route('/.well-known/oauth-authorization-server', type='http', auth='none', methods=['GET'], csrf=False, save_session=False, sitemap=False, cors='*')
    def authorization_server(self, **_kw):
        if not self._on():
            return request.not_found()
        base, setting = self._connection()._base_url(), self._client()._setting
        data = {
            'issuer': base, 'authorization_endpoint': base + '/mcp/oauth/authorize', 'token_endpoint': base + '/mcp/oauth/token',
            'revocation_endpoint': base + '/mcp/oauth/revoke', 'response_types_supported': ['code'], 'response_modes_supported': ['query'],
            'grant_types_supported': ['authorization_code', 'refresh_token'], 'code_challenge_methods_supported': ['S256'],
            'token_endpoint_auth_methods_supported': ['none'], 'revocation_endpoint_auth_methods_supported': ['none'],
            'scopes_supported': ['mcp:read', 'mcp:propose'], 'authorization_response_iss_parameter_supported': True,
            'client_id_metadata_document_supported': setting('allow_documents')}
        if setting('allow_dynamic'):
            data['registration_endpoint'] = base + '/mcp/oauth/register'
        return request.make_json_response(data)

    # ------------------------------------------------------------------ layar izin
    def _page(self, status=200, **values):
        values.setdefault('error', '')
        html = request.env['ir.ui.view'].sudo()._render_template('clickerp_mcp.consent_page', {**values, 'csrf': request.csrf_token()})
        response = request.make_response(Markup('<!DOCTYPE html>') + html, headers=[('Content-Type', 'text/html; charset=utf-8')])
        response.status_code = status
        for key, value in ANTI_FRAME:
            response.headers[key] = value
        return response

    def _back(self, redirect_uri, **params):
        """Kembali ke aplikasi dengan `iss`, agar aplikasi tahu jawaban ini berasal dari server mana."""
        parts = urlsplit(redirect_uri)
        query = parse_qsl(parts.query, keep_blank_values=True) + [(k, v) for k, v in params.items() if v] + [('iss', self._connection()._base_url())]
        response = request.redirect(urlunsplit(parts._replace(query=urlencode(query))), code=303, local=False)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    def _check_request(self, params):
        """→ (aplikasi, jawaban_galat). Selama aplikasi dan alamat kembalinya belum terbukti sah, pengguna TIDAK dialihkan ke mana pun."""
        try:
            client = self._client()._resolve(params.get('client_id'))
        except ValueError as exc:
            return None, self._page(400, error=str(exc))
        if not client._allows_redirect(params.get('redirect_uri')):
            return None, self._page(400, error='Alamat kembali aplikasi ini tidak cocok dengan yang terdaftar. Jangan lanjutkan; hubungi Administrator.')

        def fail(code, text):
            if client.kind != 'manual':
                # Siapa pun bisa membuat dokumen identitas; pengguna tidak dilempar ke situs asing sebelum ia menyetujui apa pun.
                return None, self._page(400, error=f'Permintaan dari aplikasi ini tidak lengkap ({text}). Ulangi dari aplikasi AI Anda.')
            return client, self._back(params['redirect_uri'], error=code, error_description=text, state=params.get('state'))
        if params.get('response_type') != 'code':
            return fail('unsupported_response_type', 'response_type harus code')
        if params.get('code_challenge_method') != 'S256' or not PKCE_CHALLENGE.fullmatch(params.get('code_challenge') or ''):
            return fail('invalid_request', 'PKCE S256 wajib')
        if params.get('resource') and params['resource'].rstrip('/') != self._connection()._endpoint():
            return fail('invalid_target', 'resource bukan server ini')
        return client, None

    @http.route('/mcp/oauth/authorize', type='http', auth='user', methods=['GET', 'POST'], sitemap=False, readonly=False)
    def authorize(self, decision=None, **post):
        if not self._on():
            return request.not_found()
        user = request.env.user
        params = {k: post.get(k) or '' for k in OAUTH_PARAMS}
        try:
            self._connection()._check_may_connect(user)
        except (AccessError, UserError) as exc:
            return self._page(403, error=str(exc))
        client, response = self._check_request(params)
        if response:
            return response
        chosen = {'area_sales': True}
        error = ''
        if request.httprequest.method == 'POST':
            if decision != 'allow':
                return self._back(params['redirect_uri'], error='access_denied', state=params['state'])
            chosen = {f: post.get(f) == '1' for f in SCOPE_FIELDS}
            if any(chosen[f] for f in SCOPE_FIELDS if f.startswith('area_')) or chosen['free_search']:
                code = request.env['clickerp.mcp.code']._issue(user, client, params['redirect_uri'], params['code_challenge'], chosen)
                return self._back(params['redirect_uri'], code=code, state=params['state'])
            error = 'Pilih minimal satu bidang data.'
        fields_info = self._connection()._fields
        target = urlsplit(params['redirect_uri'])
        return self._page(
            client=client, params=params, chosen=chosen, form_error=error, user=user, areas=[('area_%s' % c, label, fields_info['area_%s' % c].help) for c, label in AREAS],
            options=[(f, fields_info[f].string, fields_info[f].help) for f in ('allow_propose', 'show_cost', 'free_search')],
            client_host=urlsplit(client.client_ref).hostname if client.kind == 'document' else '',
            target='aplikasi di komputer ini' if target.scheme == 'http' else (target.hostname or target.scheme))

    # ------------------------------------------------------------------ token
    @http.route('/mcp/oauth/token', type='http', auth='none', methods=['POST'], csrf=False, save_session=False, sitemap=False, max_content_length=16 * 1024, readonly=False)
    def token(self, grant_type=None, client_id=None, resource=None, **post):
        if not self._on():
            return request.not_found()
        client = self._client()._lookup(client_id)
        if not client:
            return oauth_error('invalid_client', 'Aplikasi tidak dikenal.', 401)
        if resource and resource.rstrip('/') != self._connection()._endpoint():
            return oauth_error('invalid_target', 'resource bukan server ini.')
        if grant_type == 'authorization_code':
            tokens = self._exchange(client, post)
        elif grant_type == 'refresh_token':
            tokens = request.env['clickerp.mcp.token'].with_user(SUPERUSER_ID)._refresh(post.get('refresh_token'), client)
        else:
            return oauth_error('unsupported_grant_type', 'Jenis permintaan tidak didukung.')
        if not tokens:
            return oauth_error('invalid_grant', 'Kode atau token tidak berlaku lagi. Sambungkan ulang aplikasi.')
        return json_response(tokens, headers=[('Pragma', 'no-cache')])

    def _exchange(self, client, post):
        Token = request.env['clickerp.mcp.token'].with_user(SUPERUSER_ID)
        code = request.env['clickerp.mcp.code'].with_user(SUPERUSER_ID).search([('fingerprint', '=', digest(post.get('code')))], limit=1)
        if not code or code.client_id != client:
            return None
        if not Token._claim('clickerp_mcp_code', code.id):
            # Kode dipakai dua kali: salah satunya pencuri, jadi koneksi yang lahir dari kode ini ikut dicabut.
            if code.connection_id.state != 'revoked':
                code.connection_id._revoke('Kode izin dipakai dua kali, tanda kodenya bocor. Sambungkan ulang aplikasi ini.')
            return None
        verifier = post.get('code_verifier') or ''
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        if (code.expires_at <= fields.Datetime.now() or post.get('redirect_uri') != code.redirect_uri or not PKCE_VERIFIER.fullmatch(verifier)
                or not hmac.compare_digest(challenge, code.challenge)):
            return None
        try:
            connection = self._connection()._open_connection(code.user_id, client.name, code._scope_vals(), method='oauth', client=client)
        except (AccessError, UserError):
            return None
        code.connection_id = connection
        return Token._issue_pair(connection)

    @http.route('/mcp/oauth/revoke', type='http', auth='none', methods=['POST'], csrf=False, save_session=False, sitemap=False, max_content_length=16 * 1024, readonly=False)
    def revoke(self, token=None, client_id=None, **_post):
        if not self._on():
            return request.not_found()
        client = self._client()._lookup(client_id)
        found = request.env['clickerp.mcp.token'].with_user(SUPERUSER_ID).search([('fingerprint', '=', digest(token)), ('kind', '!=', 'key')], limit=1)
        if client and found.connection_id.client_id == client:
            found.connection_id._revoke('Dicabut dari aplikasi AI-nya.')
        return json_response({})   # selalu 200: tidak memberi tahu apakah tokennya ada

    # ------------------------------------------------------------------ pendaftaran mandiri (mati secara bawaan)
    @http.route('/mcp/oauth/register', type='http', auth='none', methods=['POST'], csrf=False, save_session=False, sitemap=False, max_content_length=16 * 1024, readonly=False)
    def register(self, **_kw):
        Client = self._client()
        if not self._on() or not Client._setting('allow_dynamic'):
            return request.not_found()
        try:
            data = json.loads(request.httprequest.get_data())
        except ValueError:
            data = None
        uris = data.get('redirect_uris') if isinstance(data, dict) else None
        if not isinstance(uris, list) or not 1 <= len(uris) <= 10 or not all(valid_redirect(u) for u in uris):
            return oauth_error('invalid_redirect_uri', 'redirect_uris tidak sah.')
        if data.get('token_endpoint_auth_method', 'none') != 'none':
            return oauth_error('invalid_client_metadata', 'Hanya token_endpoint_auth_method none yang didukung.')
        # Pendaftaran terbuka untuk siapa pun, jadi jumlahnya dibatasi agar tidak bisa dipakai memenuhi database.
        recent = Client.with_context(active_test=False).search_count([('kind', '=', 'dynamic'), ('create_date', '>=', fields.Datetime.now() - timedelta(hours=1))])
        if recent >= 20:
            return oauth_error('temporarily_unavailable', 'Terlalu banyak pendaftaran. Coba lagi nanti.', 429)
        try:
            client = Client.create({'name': str(data.get('client_name') or 'Aplikasi AI').strip()[:80] or 'Aplikasi AI', 'redirect_uris': '\n'.join(uris), 'kind': 'dynamic'})
        except ValidationError:
            return oauth_error('invalid_redirect_uri', 'redirect_uris tidak sah.')
        return json_response({'client_id': client.client_ref, 'client_name': client.name, 'redirect_uris': uris, 'token_endpoint_auth_method': 'none',
                              'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code']}, 201)
