from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_wa_hub.tests.common import FakeOmni, Response, WaCase

TALK = 'aaaaaaaa-0000-4000-8000-00000000000%s'


class ChatOmni(FakeOmni):
    """OmniCRM tiruan dengan percakapan. Bentuknya mengikuti /api/v1/conversations di dokumentasi OmniCRM."""

    def __init__(self):
        super().__init__()
        self.talks, self.chat = [], {}

    def request(self, method, url, params=None, headers=None, **kw):
        path = url.split('/api/v1', 1)[-1]
        if not path.startswith('/conversations') or self.fail:
            return super().request(method, url, params=params, headers=headers, **kw)
        self.calls.append({'method': method, 'path': path, 'params': params, 'headers': headers})
        parts = path.strip('/').split('/')
        if len(parts) == 1:
            return Response(200, {'data': self.talks, 'meta': {}})
        talk = next((t for t in self.talks if t['id'] == parts[1]), None)
        if not talk:
            return Response(404, {'error': {'code': 'not_found', 'message': 'Tidak ada'}})
        return Response(200, {'data': self.chat.get(parts[1], [])[::-1] if len(parts) == 3 else talk})


@tagged('post_install', '-at_install')
class TestInquiryChat(WaCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.ref('clickerp_pi_core.group_pi_sales').implied_ids += cls.env.ref('clickerp_inquiry_chat.group_inquiry_chat')
        (cls.sales_a | cls.sales_b).write({'group_ids': [(4, cls.env.ref('clickerp_pi_core.group_pi_sales').id)]})
        cls.Chat = cls.env['clickerp.inquiry.chat'].with_user(cls.sales_a)

    def setUp(self):
        super().setUp()
        type(self).omni = omni = ChatOmni()
        omni.talks = [self.talk(1, self.inbox_a, 'Toko Sinar', '+6281234567890'), self.talk(2, self.inbox_a, 'Ibu Laras', '+6281299988877'),
                      self.talk(3, self.inbox_b, 'Milik Budi', '+6281211112222'), self.talk(4, self.inbox_finance, 'Tagihan', '+6281211113333'),
                      self.talk(5, self.inbox_a, 'Grup Proyek', None, is_group=True)]
        for number in (1, 2):
            omni.chat[TALK % number] = [
                self.message('m1', 'Selamat pagi, saya mau tanya'), self.message('m2', 'Anemometer digital 2 unit\nKabel sensor 10 pcs'),
                self.message('m3', 'Baik Bu, saya cek dulu', direction='out'), self.message('m4', 'Rahasia keluarga jangan disimpan'), self.message('m5', 'Tripod 1 unit'),
                self.message('m6', None, attachments=[{'kind': 'image'}])]

    def talk(self, number, inbox, name, phone, **extra):
        return {'id': TALK % number, 'channel_id': inbox.omni_inbox_id, 'contact': {'id': f'k{number}', 'name': name, 'phone_e164': phone}, 'last_message_preview': 'Halo',
                'last_message_at': '2026-12-27T03:00:00.000Z', 'unread_count': 1, 'is_group': False, **extra}

    def message(self, key, text, direction='in', **extra):
        return {'id': key, 'text': text, 'direction': direction, 'attachments': [], 'created_at': '2026-12-27T03:00:00.000Z', **extra}

    def test_only_my_conversations(self):
        self.assertEqual([r['name'] for r in self.Chat.conversations()], ['Toko Sinar', 'Ibu Laras'], 'nomor rekan, nomor Keuangan, dan grup tidak tampil')
        self.assertTrue(self.omni.calls[-1]['headers']['X-Omni-User-Assertion'])
        for number in (3, 4):
            with self.assertRaisesRegex(UserError, 'bukan untuk Anda'):
                self.Chat.messages(TALK % number)
        self._delegate(self.sales_a, self.inbox_b)
        self.assertIn('Milik Budi', [r['name'] for r in self.Chat.conversations()])

    def test_three_messages_become_one_inquiry(self):
        opened = self.Chat.messages(f'https://omni.uji.test/inbox/{TALK % 1}')
        self.assertEqual([m['id'] for m in opened['messages']], ['m1', 'm2', 'm3', 'm4', 'm5', 'm6'])
        self.assertEqual([(r['name'], r['qty']) for r in self.Chat.preview(['Anemometer digital 2 unit\nKabel sensor 10 pcs', 'Tripod 1 unit'])],
                         [('Anemometer digital', 2), ('Kabel sensor', 10), ('Tripod', 1)])
        inquiry = self.env['pi.inquiry'].browse(self.Chat.create_inquiry(TALK % 1, ['m1', 'm2', 'm5'])['id'])
        self.assertEqual((inquiry.partner_id, inquiry.owner_id, inquiry.channel_id.code, inquiry.chat_conversation_id),
                         (self.partner, self.sales_a, 'whatsapp', TALK % 1))
        self.assertIn(TALK % 1, inquiry.channel_ref)
        self.assertTrue({('Anemometer digital', 2), ('Kabel sensor', 10), ('Tripod', 1)} <= {(l.name, l.qty) for l in inquiry.line_ids})
        stored = ' '.join(inquiry.message_ids.mapped('body')) + ' '.join(str(v) for v in inquiry.line_ids.mapped('notes'))
        self.assertIn('Tripod', stored)
        self.assertNotIn('Rahasia keluarga', stored, 'pesan yang tidak dipilih tidak tersimpan')
        self.assertNotIn('saya cek dulu', stored)

    def test_second_time_warns(self):
        first = self.Chat.create_inquiry(TALK % 1, ['m2'])['id']
        self.assertEqual(self.Chat.create_inquiry(TALK % 1, ['m2'])['exists']['id'], first)
        self.assertEqual(self.Chat.conversations()[0]['inquiry']['id'], first)
        self.assertEqual(self.env['pi.inquiry'].search_count([('chat_conversation_id', '=', TALK % 1)]), 1)
        self.assertNotEqual(self.Chat.create_inquiry(TALK % 1, ['m5'], True)['id'], first)

    def test_new_customer_is_not_guessed(self):
        inquiry = self.env['pi.inquiry'].browse(self.Chat.create_inquiry(TALK % 2, ['m5'])['id'])
        self.assertFalse(inquiry.partner_id)
        self.assertEqual((inquiry.customer_name, inquiry.phone), ('Ibu Laras', '+6281299988877'))

    def test_our_replies_and_unknown_messages_are_refused(self):
        for ids in ([], ['m3'], ['m6'], ['m2', 'tidak-ada']):
            with self.subTest(ids=ids), self.assertRaisesRegex(UserError, 'Pilih dulu'):
                self.Chat.create_inquiry(TALK % 1, ids)

    def test_switch_and_mapping(self):
        with self.assertRaises(AccessError):
            self.env['clickerp.inquiry.chat'].with_user(self.finance).conversations()
        self.env['clickerp.wa.user.mapping'].search([('user_id', '=', self.sales_a.id)]).is_active = False
        with self.assertRaisesRegex(UserError, 'dipasangkan'):
            self.Chat.conversations()
        self.env.ref('clickerp_pi_core.group_pi_sales').implied_ids -= self.env.ref('clickerp_inquiry_chat.group_inquiry_chat')
        with self.assertRaises(AccessError):
            self.Chat.conversations()

    def test_omnicrm_down_says_what_to_do(self):
        self.omni.fail = [Response(503, {})]
        with self.assertRaisesRegex(UserError, 'tetap bisa menempel'):
            self.Chat.conversations()

    def test_link_field_is_system_only(self):
        inquiry = self.env['pi.inquiry'].browse(self.Chat.create_inquiry(TALK % 1, ['m2'])['id'])
        with self.assertRaises(UserError):
            inquiry.with_user(self.sales_a).chat_conversation_id = 'lain'
        self.assertIn(TALK % 1, inquiry.with_user(self.sales_a).action_open_chat()['url'])
