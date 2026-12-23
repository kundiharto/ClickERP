"""Pintu publik. Aturannya: GET tidak pernah menulis ke database (rutenya ditandai `readonly`); perubahan hanya lewat POST."""
import json
import logging
import time
from html import escape

from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

from odoo.addons.clickerp_brand.lib.preview_bot import is_preview_bot

from ..lib import guard

_logger = logging.getLogger(__name__)
MAX_WEBHOOK = 1024 * 1024
HEADERS = [('Content-Type', 'text/html; charset=utf-8'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
           ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')]
CSS = ('body{font-family:system-ui,sans-serif;max-width:480px;margin:15vh auto;padding:0 16px;color:#1f2937;text-align:center}'
       'button{padding:12px 24px;border:0;border-radius:8px;background:#4f46e5;color:#fff;font-size:1rem;cursor:pointer}.muted{color:#6b7280}')


def page(title, body, status=200):
    html = ('<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)}</title><style>{CSS}</style></head><body>{body}</body></html>')
    return request.make_response(html, HEADERS, status=status)


class WaController(http.Controller):

    # ------------------------------------------------------------------ webhook OmniCRM
    @http.route('/clickerp_wa/webhook', type='http', auth='public', methods=['POST'], csrf=False, save_session=False)
    def webhook(self, **_kw):
        if (request.httprequest.content_length or 0) > MAX_WEBHOOK:
            return self._answer('payload_too_large', 413)
        raw = request.httprequest.get_data()
        secret = request.env['clickerp.wa.config']._env('OMNICRM_WEBHOOK_SECRET')
        refusal = guard.verify_webhook(raw, request.httprequest.headers.get('X-OmniCRM-Signature'), secret, time.time())
        if refusal:
            _logger.warning('Kabar OmniCRM ditolak: %s', refusal)
            return self._answer(refusal, 503 if refusal == 'secret_missing' else 401)
        try:
            event = json.loads(raw)
        except ValueError:
            return self._answer('invalid_json', 400)
        if not isinstance(event, dict) or not isinstance(event.get('id'), str) or not isinstance(event.get('event'), str) or not 0 < len(event['id']) <= 200:
            return self._answer('invalid_event', 400)
        recorded = request.env['clickerp.wa.webhook.event'].sudo()._receive(event)
        return self._answer('accepted' if recorded else 'duplicate', 200)

    def _answer(self, code, status):
        return request.make_json_response({'status': code}, status=status)

    # ------------------------------------------------------------------ tautan aman pelanggan
    def _link(self, token, kind):
        link = request.env['clickerp.wa.trackable.link']._find(token, kind)
        if not link:
            raise NotFound()
        return link

    def _is_bot(self):
        return is_preview_bot(request.httprequest.headers.get('User-Agent'), request.httprequest.method)

    @http.route('/wa/l/<string:token>', type='http', auth='public', methods=['GET'], readonly=True, sitemap=False)
    def link_page(self, token, **_kw):
        """Halaman pengantar. Robot berhenti di sini; peramban orang lanjut sendiri lewat POST."""
        self._link(token, 'portal')
        form = (f'<form id="f" method="post" action="/wa/l/{escape(token)}/open"><input type="hidden" name="csrf_token" value="{request.csrf_token()}"/>'
                '<h2>Dokumen untuk Anda</h2><p class="muted">Dokumen sedang dibuka.</p><button type="submit">Buka Dokumen</button></form>')
        script = '' if self._is_bot() else '<script>document.getElementById("f").submit()</script>'
        return page('Dokumen untuk Anda', form + script)

    @http.route('/wa/l/<string:token>/open', type='http', auth='public', methods=['POST'], sitemap=False)
    def link_open(self, token, **_kw):
        link = self._link(token, 'portal')
        if self._is_bot():
            link._note('preview_bot')
            return page('Dokumen untuk Anda', '<h2>Dokumen untuk Anda</h2>')
        record = link._record()
        if not record or not hasattr(record, 'get_portal_url'):
            raise NotFound()
        link._note('human_open')
        return request.redirect(record.get_portal_url(), code=303)

    @http.route('/wa/f/<string:token>', type='http', auth='public', methods=['GET'], sitemap=False)
    def link_file(self, token, **_kw):
        """Berkas PDF yang diambil OmniCRM. Tidak mengubah apa pun, jadi boleh diambil ulang sampai masa berlakunya habis."""
        attachment = self._link(token, 'file').attachment_id
        if not attachment:
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(attachment).get_response(as_attachment=True)
