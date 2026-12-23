import base64
import hashlib
import hmac
import json
import time

import requests

from odoo.tests import tagged
from odoo.tests.common import BaseCase, new_test_user

from odoo.addons.clickerp_brand.lib.preview_bot import is_preview_bot
from odoo.addons.clickerp_wa_hub.lib import guard

from .common import ENV, Response, WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestGuards(BaseCase):

    def test_webhook_signature(self):
        raw, now = b'{"id":"1"}', 1_800_000_000
        good = guard.webhook_signature(raw, 's', now)
        self.assertEqual(guard.verify_webhook(raw, good, 's', now + 299), '')
        self.assertEqual(guard.verify_webhook(raw, good, 's', now + 301), 'timestamp_expired')
        self.assertEqual(guard.verify_webhook(raw + b' ', good, 's', now), 'signature_invalid')
        self.assertEqual(guard.verify_webhook(raw, good, 'lain', now), 'signature_invalid')
        self.assertEqual(guard.verify_webhook(raw, '', 's', now), 'signature_malformed')
        self.assertEqual(guard.verify_webhook(raw, good, '', now), 'secret_missing')

    def test_ssrf_guard(self):
        for url in ('http://omni.example.com', 'https://127.0.0.1', 'https://169.254.169.254', 'https://10.0.0.5', 'ftp://x', 'https://u:p@omni.example.com', ''):
            self.assertTrue(guard.check_base_url(url), url)
        self.assertEqual(guard.check_base_url('http://omni:3001', ['omni']), '')

    def test_preview_bot(self):
        for agent in ('WhatsApp/2.23.20', 'facebookexternalhit/1.1', 'TelegramBot (like TwitterBot)', 'Slackbot-LinkExpanding 1.0', '', None):
            self.assertTrue(is_preview_bot(agent), agent)
        for agent in ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0) Safari/604.1', 'Mozilla/5.0 (Linux; Android 15) Chrome/140 Telegram-Android/11.0'):
            self.assertFalse(is_preview_bot(agent), agent)


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestClient(WaCase):

    def _claims(self, call):
        head, body, mac = call['headers']['X-Omni-User-Assertion'].split('.')
        want = hmac.new(ENV['OMNICRM_ASSERTION_SECRET'].encode(), f'{head}.{body}'.encode(), hashlib.sha256).digest()
        self.assertEqual(base64.urlsafe_b64decode(mac + '=='), want)
        return json.loads(base64.urlsafe_b64decode(body + '=='))

    def test_send_acts_as_the_sender(self):
        self._send(self.order_a, self.sales_a)
        self.assertFalse(self.omni.calls, 'tidak ada jaringan di dalam transaksi pengguna')
        self._work()
        call = self.omni.sends[0]
        claims = self._claims(call)
        self.assertEqual((claims['sub'], claims['iss'], claims['aud']), ('omni-wa_sales_a', 'klien-uji', 'omnicrm-api-v1'))
        self.assertTrue(isinstance(claims['iat'], int) and isinstance(claims['exp'], int))
        self.assertLessEqual(claims['exp'] - time.time(), 61)
        self.assertEqual(call['body']['channel_id'], self.inbox_a.omni_inbox_id)
        self.assertIn('https://erp.uji.test/wa/l/', call['body']['text'])

    def test_retry_uses_same_key(self):
        self.omni.contacts = [{'id': 'k1', 'phone_e164': '+6281234567890'}]
        log = self._send(self.order_a, self.sales_a)
        event = self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', log.id)])
        self.omni.fail = [requests.ConnectionError('putus')]
        self._work()
        self.assertEqual((event.state, event.attempts, log.state), ('retry', 1, 'queued'))
        first_wait = event.next_attempt_at
        self._work()
        self.assertEqual(event.attempts, 1, 'belum waktunya dicoba lagi')
        with self.later(minutes=5):
            self.omni.fail = [Response(200, {'data': {'items': []}}), Response(503, {})]
            self._work()
            self.assertGreater(event.next_attempt_at, first_wait)
        with self.later(minutes=30):
            self._work()
        self.assertEqual(log.state, 'accepted')
        self.assertEqual({c['headers']['Idempotency-Key'] for c in self.omni.sends}, {log.idempotency_key})

    def test_dead_letter(self):
        log = self._send(self.order_a, self.sales_a)
        event = self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', log.id)])
        self.omni.fail = [Response(403, {'error': {'code': 'inbox_forbidden', 'message': 'Tidak berhak'}})]
        self._work()
        self.assertEqual((event.state, log.state, log.error_code), ('dead_letter', 'failed', 'inbox_forbidden'))
        event.with_user(self.wa_admin).action_retry()
        self._work()
        self.assertEqual(log.state, 'accepted')

    def test_missing_config_holds_queue(self):
        log = self._send(self.order_a, self.sales_a)
        from unittest.mock import patch  # noqa: PLC0415
        with patch.dict('os.environ', {'OMNICRM_API_KEY': ''}), self.assertLogs('odoo.addons.clickerp_wa_hub.models.outbox', 'WARNING'):
            self._work()
        self.assertEqual(log.state, 'queued')
        self.assertFalse(self.omni.calls)

    def test_sync_suggests_but_never_activates(self):
        person = new_test_user(self.env, 'baru@uji.test', self.SALES)
        self.omni.users = [{'id': 'u1', 'name': 'Baru', 'email': 'BARU@uji.test'}, {'id': 'u2', 'name': 'Asing', 'email': 'asing@uji.test'},
                           {'id': 'omni-wa_sales_a', 'name': 'Rina'}]
        self.omni.channels = [{'id': 'c1', 'name': 'Nomor Baru', 'channel_type': 'wa_baileys', 'is_active': True}, {'id': 'c2', 'name': 'IG', 'channel_type': 'instagram'},
                              {'id': 'c3', 'name': 'Resmi', 'channel_type': 'wa_cloud'}, {'id': self.inbox_a.omni_inbox_id, 'channel_type': 'wa_baileys', 'is_active': False}]
        self.env['clickerp.wa.client'].with_user(self.wa_admin).action_sync()
        self.assertFalse(self.omni.calls)
        self._work()
        Mapping = self.env['clickerp.wa.user.mapping']
        new = Mapping.search([('omni_user_id', '=', 'u1')])
        self.assertEqual((new.user_id, new.sync_status, new.is_active), (person, 'suggested', False))
        self.assertFalse(Mapping.search([('omni_user_id', '=', 'u2')]).user_id)
        self.assertTrue(Mapping._for_user(self.sales_a))
        self.assertFalse(Mapping._for_user(self.sales_b), 'akun yang hilang di OmniCRM langsung dimatikan')
        inboxes = self.Inbox.search([('omni_inbox_id', 'in', ('c1', 'c2', 'c3'))])
        self.assertEqual(sorted(inboxes.mapped('omni_inbox_id')), ['c1', 'c3'])
        self.assertFalse(any(inboxes.mapped('is_active')))
        self.assertFalse(self.inbox_a.is_active, 'nomor yang dimatikan di OmniCRM ikut mati')
        self.assertNotIn('X-Omni-User-Assertion', self.omni.calls[0]['headers'], 'tugas layanan tidak meminjam identitas siapa pun')

    def _queued(self):
        log = self._send(self.order_a, self.sales_a)
        return log, self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', log.id)])

    def test_server_error_checks_before_resending(self):
        """Galat 500: periksa dulu. Bila belum tersimpan, kirim dengan kunci baru; bila sudah, jangan kirim lagi."""
        self.omni.contacts = [{'id': 'k1', 'phone_e164': '+6281234567890'}]
        log, event = self._queued()
        self.env['clickerp.wa.contact.preference']._get(log.recipient_phone_e164, create=True).omni_contact_id = 'k1'
        self.omni.fail = [Response(500, {'error': {'code': 'internal_error'}})]
        self._work()
        self.assertTrue(event.unsure)
        with self.later(minutes=5):
            self._work()
        self.assertEqual([c['headers']['Idempotency-Key'] for c in self.omni.sends], [log.idempotency_key, log.idempotency_key + '.r1'])
        self.assertEqual(log.state, 'accepted')

    def test_lost_answer_is_adopted(self):
        log, _event = self._queued()
        self.omni.by_key[log.idempotency_key] = self.omni.messages['p9'] = {'id': 'p9', 'key': log.idempotency_key, 'conversation_id': 'c9', 'status': 'sent',
                                                                            'stamps': {'sent_at': '2026-12-23T03:32:10.000Z'}}
        self.omni.fail = [requests.Timeout('lama')]
        self._work()
        with self.later(minutes=5):
            self._work()
        self.assertFalse(self.omni.sends, 'pesan yang sudah tersimpan tidak dikirim dua kali')
        self.assertEqual((log.state, log.omnicrm_message_id, log.omnicrm_conversation_url), ('sent', 'p9', 'https://omni.uji.test/inbox/c9'))

    def test_blockers_teach_clickerp(self):
        """Penolakan OmniCRM disimpan, sehingga layar berikutnya sudah tahu."""
        def blocked(code):
            return Response(409, {'error': {'code': 'send_blocked', 'message': 'x', 'details': {'blockers': [{'code': code, 'message': f'Sebab {code}'}]}}})
        lookup = Response(200, {'data': {'match_count': 0, 'candidates': []}})
        log, _event = self._queued()
        self.omni.fail = [lookup, blocked('human_handover_active')]
        self._work()
        self.assertEqual((log.state, log.error_code, log.error_message), ('failed', 'human_handover_active', 'Sebab human_handover_active'))
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertTrue(wizard.handover_active)
        self.assertFalse(wizard.can_send)
        wizard.allow_during_handover = True
        self.assertTrue(wizard.can_send, wizard.lint)
        wizard.action_send()
        self.omni.fail = [lookup, blocked('hard_dnc')]
        self._work()
        self.assertTrue(self.omni.sends[-1]['body']['allow_during_handover'])
        self.assertIn('Semua pesan diblokir', self._composer(self.order_a, self.sales_a).lint)

    def test_inactive_omni_user_is_switched_off(self):
        self._queued()
        self.omni.fail = [Response(403, {'error': {'code': 'acting_user_inactive', 'message': 'Nonaktif'}})]
        self._work()
        self.assertFalse(self.env['clickerp.wa.user.mapping']._for_user(self.sales_a))
