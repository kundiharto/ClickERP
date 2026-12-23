"""Pintu publik: webhook OmniCRM dan tautan aman (kelompok 9a)."""
import json
import re
import time
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase

from odoo.addons.clickerp_wa_hub.lib import guard

from .common import ENV, WaCase

HUMAN = 'Mozilla/5.0 (Linux; Android 15) Chrome/140'


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestPublic(WaCase, HttpCase):

    def setUp(self):
        super().setUp()
        self.opener.headers['User-Agent'] = HUMAN
        self.log_a = self._send(self.order_a, self.sales_a)
        payload = json.loads(self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', self.log_a.id)]).payload_json)
        self.link_path = re.search(r'/wa/l/\S+', payload['text']).group()
        self._work()
        self.env.flush_all()

    def _hook(self, event, secret=ENV['OMNICRM_WEBHOOK_SECRET'], at=None, raw=None):
        raw = raw or json.dumps(event).encode()
        return self.url_open('/clickerp_wa/webhook', data=raw, headers={'Content-Type': 'application/json',
                                                                       'X-OmniCRM-Signature': guard.webhook_signature(raw, secret, at or time.time())})

    def _event(self, kind, number=1, **data):
        return {'id': f'kabar-{kind}-{number}', 'event': kind, 'timestamp': '2099-01-01T00:00:00Z', 'data': data}

    def _status(self, status, number=1, **extra):
        stamps = {f'{status}_at': '2026-12-23T03:32:10.000Z'}
        message = {**self.omni.messages[self.log_a.omnicrm_message_id], 'status': 'read' if status == 'replied' else status}
        return self._event(f'message_status.{status}', number, **self.omni.item(message, **{**stamps, **extra}))

    def test_signature_and_replay(self):
        event = self._status('sent')
        with self.assertLogs('odoo.addons.clickerp_wa_hub.controllers.main', 'WARNING'):
            self.assertEqual(self._hook(event, secret='salah').status_code, 401)
            self.assertEqual(self._hook(event, at=time.time() - 301).status_code, 401)
            self.assertEqual(self.url_open('/clickerp_wa/webhook', data=json.dumps(event).encode(), headers={'Content-Type': 'application/json'}).status_code, 401)
        self.env.invalidate_all()
        self.assertEqual(self.log_a.state, 'accepted')
        self.assertEqual(self._hook(event).json()['status'], 'accepted')
        self.assertEqual(self._hook(event).json()['status'], 'duplicate')
        self.env.invalidate_all()
        self.assertEqual(self.log_a.state, 'sent')
        self.assertEqual(self.env['clickerp.wa.webhook.event'].search_count([('event_id', '=', event['id'])]), 1)
        self.assertEqual(self.order_a.state, 'sent')

    def test_missing_secret_and_bad_body(self):
        with patch.dict('os.environ', {'OMNICRM_WEBHOOK_SECRET': ''}), self.assertLogs('odoo.addons.clickerp_wa_hub.controllers.main', 'WARNING'):
            self.assertEqual(self._hook({'id': 'x'}).status_code, 503)
        self.assertEqual(self._hook(None, raw=b'bukan json').status_code, 400)
        self.assertEqual(self._hook({'id': 5, 'event': 'message_status.sent'}).status_code, 400)

    def test_late_status_never_goes_back(self):
        for status in ('read', 'delivered', 'failed'):
            self.assertEqual(self._hook(self._status(status)).status_code, 200)
        self.env.invalidate_all()
        self.assertEqual(self.log_a.state, 'read')

    def test_all_statuses(self):
        for status in ('sent', 'delivered', 'read'):
            self._hook(self._status(status))
            self.env.invalidate_all()
            self.assertEqual(self.log_a.state, status)

    def test_webhook_before_answer_is_saved(self):
        """Kabar yang tiba lebih dulu dicocokkan lewat kunci, termasuk kunci pengganti."""
        event = self._status('sent', idempotency_key=self.log_a.idempotency_key + '.r1')
        self.log_a._follow({'omnicrm_message_id': False})
        self.env.flush_all()
        self._hook(event)
        self.env.invalidate_all()
        self.assertEqual((self.log_a.state, self.log_a.omnicrm_message_id), ('sent', event['data']['message_id']))

    def test_foreign_message_is_ignored(self):
        self._hook(self._event('message_status.sent', message_id='asing', idempotency_key='lain', status='sent'))
        self.assertEqual(self.env['clickerp.wa.webhook.event'].search([('event_type', '=', 'message_status.sent')]).state, 'ignored')

    def test_reply_is_a_marker_with_one_sentence(self):
        self._hook(self._status('replied', reply_summary='Pelanggan membalas dengan teks. Kalimat kedua dibuang.', sent_at='2026-12-23T03:00:00Z'))
        self.env.invalidate_all()
        self.assertEqual((str(self.log_a.replied_at), self.log_a.reply_summary), ('2026-12-23 03:32:10', 'Pelanggan membalas dengan teks.'))
        self.assertEqual(self.log_a.omnicrm_conversation_url, 'https://omni.uji.test/inbox/percakapan-1')
        chatter = self.order_a.message_ids.filtered(lambda m: 'Pelanggan membalas WhatsApp' in (m.body or ''))
        self.assertEqual(len(chatter), 1)

    def test_chat_text_is_never_stored(self):
        """Walau admin OmniCRM keliru melanggan `message.*`, isi chat dan nama tidak masuk ClickERP (K6)."""
        self.log_a._apply_status('sent')
        self.env.flush_all()
        self._hook(self._event('message.received', message={'id': 'm9', 'conversation_id': 'percakapan-1', 'direction': 'in', 'text': 'Nomor rekening saya 1234567890'},
                               contact={'id': 'k', 'name': 'Pak Joko', 'phone_e164': '+6281234567890'}))
        self.env.invalidate_all()
        stored = self.env['clickerp.wa.webhook.event'].search([('event_type', '=', 'message.received')])
        self.assertEqual(len(stored), 1)
        everything = stored.payload_json + ' '.join(self.order_a.message_ids.mapped('body')) + (self.log_a.reply_summary or '')
        for leak in ('rekening', 'Joko'):
            self.assertNotIn(leak, everything)

    def test_handover_event(self):
        for number, active in enumerate((True, False)):
            self._hook(self._event('conversation.handover_changed', number, conversation_id='percakapan-1', contact_id='k1', active=active))
            self.env.invalidate_all()
            self.assertEqual(self.env['clickerp.wa.contact.preference']._get('+6281234567890').human_handover_active, active)

    def test_opt_out_event_two_levels(self):
        Preference = self.env['clickerp.wa.contact.preference']
        self._hook(self._event('contact.opt_out_changed', 1, phone_e164='+6281234567890', marketing_opt_out=True, transactional_opt_out=False, level='marketing'))
        self.env.invalidate_all()
        self.assertEqual(Preference._get('+6281234567890')._blocks('marketing'), 'marketing_opt_out')
        self.assertEqual(Preference._get('+6281234567890')._blocks('negotiation'), '')
        event = self._event('contact.opt_out_changed', 2, phone_e164='+6281234567890', marketing_opt_out=True, transactional_opt_out=True, level='all')
        self._hook({**event, 'timestamp': '2099-01-02T00:00:00Z'})
        self.env.invalidate_all()
        self.assertEqual(Preference._get('+6281234567890')._blocks('negotiation'), 'hard_dnc')

    def test_link_get_never_writes(self):
        link = self.log_a.link_ids
        for agent in (HUMAN, 'WhatsApp/2.23', 'facebookexternalhit/1.1'):
            res = self.url_open(self.link_path, headers={'User-Agent': agent})
            self.assertEqual(res.status_code, 200)
            self.assertEqual('submit()' in res.text, agent == HUMAN)
            self.assertNotIn(self.order_a.name, res.text)
        self.env.invalidate_all()
        self.assertFalse(link.event_ids)

    def test_link_post(self):
        page = self.url_open(self.link_path)
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
        self.assertEqual(self.url_open(self.link_path + '/open', data={'x': '1'}, allow_redirects=False).status_code, 400)
        res = self.url_open(self.link_path + '/open', data={'csrf_token': token}, headers={'User-Agent': 'WhatsApp/2.23'}, allow_redirects=False)
        self.assertEqual(res.status_code, 200)
        res = self.url_open(self.link_path + '/open', data={'csrf_token': token}, allow_redirects=False)
        self.assertEqual(res.status_code, 303)
        self.assertIn('/my/orders/', res.headers['Location'])
        self.env.invalidate_all()
        self.assertEqual(sorted(self.log_a.link_ids.event_ids.mapped('event_type')), ['human_open', 'preview_bot'])
        self.assertEqual(sum(self.log_a.link_ids.mapped('human_open_count')), 1)

    def test_link_expired_or_wrong(self):
        self.assertEqual(self.url_open('/wa/l/tokensalah').status_code, 404)
        self.assertEqual(self.url_open(self.link_path.replace('/wa/l/', '/wa/f/')).status_code, 404)
        self.env.cr.execute("UPDATE clickerp_wa_trackable_link SET expires_at = now() - interval '1 day' WHERE dispatch_id = %s", [self.log_a.id])
        self.env.invalidate_all()
        self.assertEqual(self.url_open(self.link_path).status_code, 404)

    def test_pdf_attachment(self):
        Composer = type(self.env['clickerp.wa.composer'])
        with patch.object(Composer, '_pdf_ready', lambda *a: True), patch.object(Composer, '_build_pdf', lambda *a: ('S1.pdf', b'%PDF-uji')):
            log = self._send(self.order_b, self.sales_b)
        self.assertEqual(json.loads(log.attachments_snapshot_json)[0]['sha256'], guard.sha256_hex(b'%PDF-uji'))
        self._work()
        media = self.omni.sends[-1]['body']['media']
        self.assertEqual((media['kind'], media['filename']), ('document', 'S1.pdf'))
        res = self.url_open(media['url'].removeprefix(ENV['PUBLIC_BASE_URL']))
        self.assertEqual((res.status_code, res.content), (200, b'%PDF-uji'))
