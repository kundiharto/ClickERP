"""OmniCrmClientAdapter: satu-satunya pintu ke OmniCRM.

Setiap permintaan atas nama pengguna membawa pernyataan bertanda tangan berumur 60 detik yang menyebut akun OmniCRM pengguna itu.
Pengiriman tanpa pemetaan pengguna ditolak di sini; tidak ada jalur "pakai akun admin saja"."""
import time
import uuid

import requests

from odoo import api, models

from ..lib import guard

TIMEOUT = (5, 20)
ASSERTION_TTL = 60
AUDIENCE = 'omnicrm-api-v1'


class OmniError(Exception):
    def __init__(self, code, message='', retry=False, retry_after=0, details=None, status=0):
        super().__init__(message or code)
        self.code, self.message, self.retry, self.retry_after = code, message or code, retry, retry_after
        self.details, self.status = details if isinstance(details, dict) else {}, status


class WaClient(models.AbstractModel):
    _name = 'clickerp.wa.client'
    _description = 'Penghubung OmniCRM'

    @api.model
    def _assertion(self, mapping):
        config, now = self.env['clickerp.wa.config'], int(time.time())
        return guard.sign_assertion({'iss': config._env('OMNICRM_CLIENT_ID'), 'aud': AUDIENCE, 'sub': mapping.omni_user_id, 'iat': now, 'exp': now + ASSERTION_TTL,
                                     'jti': str(uuid.uuid4())}, config._env('OMNICRM_ASSERTION_SECRET'))

    @api.model
    def _request(self, method, path, mapping=None, body=None, params=None, key=None):
        """→ isi JSON. Galat jaringan, 429, dan 5xx boleh dicoba lagi; penolakan 4xx tidak."""
        config = self.env['clickerp.wa.config']
        problems = config._problems()
        if problems:
            raise OmniError('not_configured', problems[0], retry=True)
        reason = guard.check_base_url(config._base_url(), config._private_hosts())
        if reason:
            raise OmniError('address_refused', reason)
        data = requests.models.complexjson.dumps(body, ensure_ascii=False).encode() if body is not None else b''
        headers = {'Authorization': 'Bearer ' + config._env('OMNICRM_API_KEY'), 'Accept': 'application/json', 'Content-Type': 'application/json'}
        if mapping is not None:
            if not mapping:
                raise OmniError('user_unmapped', self.env._('Pengirim belum dipasangkan dengan akun OmniCRM.'))
            headers['X-Omni-User-Assertion'] = self._assertion(mapping)
        if key:
            headers['Idempotency-Key'] = key
        try:
            res = requests.request(method, config._base_url() + path, params=params, data=data or None, headers=headers, timeout=TIMEOUT, allow_redirects=False)
        except requests.RequestException as exc:
            raise OmniError('network', self.env._('OmniCRM tidak dapat dihubungi.'), retry=True) from exc
        try:
            content = res.json() if res.content else {}
        except ValueError:
            content = {}
        if 200 <= res.status_code < 300 and isinstance(content, dict):
            return content
        error = content.get('error') if isinstance(content, dict) else None
        error = error if isinstance(error, dict) else {}
        code = str(error.get('code') or f'http_{res.status_code}')[:60]
        retry_after = res.headers.get('Retry-After', '')
        retry_after = int(retry_after) if retry_after.isdigit() else 0
        # Kunci yang sudah dipakai bukan penolakan akhir: percobaan berikutnya memeriksa status pesan itu lebih dulu.
        busy = code == 'idempotency_conflict'
        raise OmniError(code, str(error.get('message') or self.env._('OmniCRM menolak permintaan (%s).', res.status_code))[:200],
                        retry=busy or res.status_code in (408, 425, 429) or res.status_code >= 500, retry_after=retry_after,
                        details=error.get('details'), status=res.status_code)

    # ------------------------------------------------------------------ operasi
    @api.model
    def _list(self, code):
        out = []
        for page in range(1, 51):
            content = self._request('GET', self.env['clickerp.wa.config']._path(code), params={'limit': 100, 'page': page})
            out += [i for i in content.get('data') or [] if isinstance(i, dict)]
            if not ((content.get('meta') or {}).get('pagination') or {}).get('has_more'):
                break
        return out

    @api.model
    def _candidates(self, rows):
        return [{'id': str(r['id']), 'name': r.get('name') or '', 'updated_at': r.get('updated_at') or ''} for r in rows or [] if isinstance(r, dict) and r.get('id')]

    @api.model
    def _lookup_contact(self, mapping, phone):
        """→ {contact_id, ambiguous, candidates}. Lebih dari satu kontak tidak pernah ditebak; pengguna yang memilih."""
        data = self._request('POST', self.env['clickerp.wa.config']._path('lookup'), mapping=mapping, body={'phone_e164': phone}).get('data') or {}
        candidates = self._candidates(data.get('candidates'))
        ambiguous = bool(data.get('ambiguous')) or len(candidates) > 1 or int(data.get('match_count') or 0) > 1
        return {'ambiguous': ambiguous, 'candidates': candidates, 'contact_id': str(data['contact_id']) if data.get('contact_id') and not ambiguous else False}

    @api.model
    def _send_message(self, mapping, log, payload, key, contact_id=False):
        body = {'channel_id': log.sent_via_inbox_id.omni_inbox_id, 'category': 'marketing' if log.message_category == 'marketing' else 'transactional'}
        if contact_id:
            body['contact_id'] = contact_id
        else:
            body['phone_e164'] = log.recipient_phone_e164
            if log.partner_id.name:
                body['contact_name'] = log.partner_id.name[:120]
        if payload.get('mode') == 'official':
            body['template'] = payload['template']
        else:
            body['text'] = payload['text']
        if payload.get('media'):
            body['media'] = payload['media']
        if payload.get('allow_during_handover'):
            body['allow_during_handover'] = True
        message = self._request('POST', self.env['clickerp.wa.config']._path('messages'), mapping=mapping, body=body, key=key).get('data') or {}
        if not message.get('id'):
            raise OmniError('invalid_response', self.env._('Jawaban OmniCRM tidak memuat ID pesan.'), retry=True)
        return message

    @api.model
    def _message_statuses(self, message_ids=(), keys=()):
        """Status pesan milik integrasi ini, tanpa isi chat. Tidak perlu bukti pengguna karena tidak mengirim apa pun."""
        body = {name: list(values) for name, values in (('message_ids', message_ids), ('idempotency_keys', keys)) if values}
        data = self._request('POST', self.env['clickerp.wa.config']._path('status'), body=body).get('data') or {}
        return [i for i in data.get('items') or [] if isinstance(i, dict) and i.get('message_id')]

    @api.model
    def _thread_url(self, conversation_id):
        base = self.env['clickerp.wa.config']._env('OMNICRM_APP_URL').rstrip('/')
        return f'{base}/inbox/{conversation_id}' if base and conversation_id else ''

    @api.model
    def action_sync(self):
        """Antrekan sinkronisasi pengguna dan nomor."""
        self.env['clickerp.wa.inbox'].check_access('write')
        problems = self.env['clickerp.wa.config']._problems()
        if problems:
            kind, message = 'warning', '\n'.join(problems)
        else:
            Outbox = self.env['clickerp.wa.outbox.event']
            if not Outbox.sudo().search_count([('event_type', '=', 'sync_directory'), ('state', 'in', ('pending', 'sending', 'retry'))]):
                Outbox._enqueue('sync_directory', f'sync-{uuid.uuid4()}', {})
            kind, message = 'success', self.env._('Sinkronisasi dimulai. Muat ulang daftar ini sekitar satu menit lagi.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': kind, 'message': message, 'sticky': kind == 'warning'}}
