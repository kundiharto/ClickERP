"""Data uji dan OmniCRM tiruan. Tidak ada permintaan jaringan yang keluar dari tes ini."""
import json
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests.common import TransactionCase, new_test_user

ENV = {'OMNICRM_BASE_URL': 'https://omni.uji.test', 'OMNICRM_API_KEY': 'kunci-uji', 'OMNICRM_ASSERTION_SECRET': 'rahasia-identitas-uji-0123456789abcdef',
       'OMNICRM_CLIENT_ID': 'klien-uji', 'OMNICRM_WEBHOOK_SECRET': 'rahasia-webhook-uji', 'OMNICRM_ALLOW_PRIVATE_HOSTS': 'omni.uji.test', 'OMNICRM_APP_URL': 'https://omni.uji.test',
       'PUBLIC_BASE_URL': 'https://erp.uji.test', 'CLICKERP_PUBLIC_URL': '', 'ANTHROPIC_API_KEY': '', 'OMNICRM_PATH_MESSAGES': '', 'OMNICRM_PATH_LOOKUP': '',
       'OMNICRM_PATH_INBOXES': '', 'OMNICRM_PATH_USERS': '', 'OMNICRM_PATH_STATUS': ''}


class Response:
    def __init__(self, status, content, headers=None):
        self.status_code, self._content, self.headers = status, content, headers or {}
        self.content = json.dumps(content).encode()

    def json(self):
        return self._content


class FakeOmni:
    """Meniru kontrak /api/v1 OmniCRM (docs/clickerp_integration_contract.md di repo OmniCRM) seperlunya, termasuk idempotensi."""

    def __init__(self):
        self.calls, self.messages, self.by_key, self.contacts, self.fail = [], {}, {}, [], []
        self.users, self.channels = [], []

    def request(self, method, url, params=None, data=None, headers=None, timeout=None, allow_redirects=True):
        path = url.removeprefix(ENV['OMNICRM_BASE_URL'])
        body = json.loads(data) if data else None
        self.calls.append({'method': method, 'path': path, 'params': params, 'body': body, 'headers': headers})
        if self.fail:
            failure = self.fail.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return failure
        if method == 'POST' and path == '/api/v1/messages':
            key = headers['Idempotency-Key']
            if key not in self.by_key:
                message_id = f'pesan-{len(self.messages) + 1}'
                self.by_key[key] = self.messages[message_id] = {'id': message_id, 'key': key, 'conversation_id': 'percakapan-1', 'status': 'pending', 'awaiting_approval': False}
            return Response(201, {'data': self.by_key[key]})
        if path == '/api/v1/messages/status':
            found = [self.item(m) for m in self.messages.values() if m['id'] in body.get('message_ids', []) or m['key'] in body.get('idempotency_keys', [])]
            return Response(200, {'data': {'items': found, 'not_found': {}, 'next_cursor': None}})
        if path == '/api/v1/contacts/lookup':
            rows = [c for c in self.contacts if c['phone_e164'] == body['phone_e164']]
            return Response(200, {'data': {'match_count': len(rows), 'ambiguous': len(rows) > 1, 'contact_id': rows[0]['id'] if len(rows) == 1 else None,
                                           'candidates': [{k: c.get(k) for k in ('id', 'name', 'updated_at')} for c in rows]}})
        rows = {'/api/v1/users': self.users, '/api/v1/inboxes': self.channels}.get(path)
        if rows is None:
            return Response(404, {'error': {'code': 'not_found', 'message': 'Tidak ada'}})
        start = (params['page'] - 1) * 2
        return Response(200, {'data': rows[start:start + 2], 'meta': {'pagination': {'has_more': start + 2 < len(rows)}}})

    @staticmethod
    def item(message, **extra):
        """Butir status; bentuknya sama di pencocokan dan webhook."""
        return {'message_id': message['id'], 'idempotency_key': message['key'], 'conversation_id': message['conversation_id'], 'status': message['status'],
                'conversation_url': f"https://omni.uji.test/inbox/{message['conversation_id']}", 'awaiting_approval': False, 'error_code': None, 'sent_at': None,
                'delivered_at': None, 'read_at': None, 'failed_at': None, 'replied_at': None, **message.get('stamps', {}), **extra}

    @property
    def sends(self):
        return [c for c in self.calls if c['method'] == 'POST' and c['path'] == '/api/v1/messages']


class WaCase(TransactionCase):
    SALES = 'sales_team.group_sale_salesman'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.omni = FakeOmni()
        cls.startClassPatcher(patch.dict('os.environ', ENV))
        cls.startClassPatcher(patch('odoo.addons.clickerp_wa_hub.models.client.requests.request', lambda *a, **k: cls.omni.request(*a, **k)))
        cls.setup_wa()

    def setUp(self):
        super().setUp()
        type(self).omni = FakeOmni()

    @classmethod
    def setup_wa(cls):
        env = cls.env
        cls.sales_a = new_test_user(env, 'wa_sales_a', cls.SALES, name='Rina Sales', tz='Asia/Jakarta')
        cls.sales_b = new_test_user(env, 'wa_sales_b', cls.SALES, name='Budi Sales', tz='Asia/Jakarta')
        cls.finance = new_test_user(env, 'wa_finance', 'account.group_account_invoice,sales_team.group_sale_salesman_all_leads', name='Fina Keuangan')
        cls.manager = new_test_user(env, 'wa_manager', 'sales_team.group_sale_manager', name='Maya Manajer')
        cls.wa_admin = new_test_user(env, 'wa_admin', 'clickerp_wa_hub.group_wa_manager', name='Adi Pengelola')
        cls.Inbox, cls.Permission = env['clickerp.wa.inbox'], env['clickerp.wa.inbox.permission']
        cls.inbox_a = cls._inbox('WA Rina', 'sales_user', owner_user_id=cls.sales_a.id)
        cls.inbox_b = cls._inbox('WA Budi', 'sales_user', owner_user_id=cls.sales_b.id)
        cls.inbox_cs = cls._inbox('CS Utama', 'cs_shared')
        cls.inbox_finance = cls._inbox('Keuangan', 'finance')
        for user, inbox in ((cls.sales_a, cls.inbox_a), (cls.sales_b, cls.inbox_b), (cls.finance, cls.inbox_finance)):
            cls._map(user)
            cls._allow(user, inbox, is_default_for_user=True)
        cls.bind_sale, cls.bind_invoice = env.ref('clickerp_wa_hub.binding_sale'), env.ref('clickerp_wa_hub.binding_invoice')
        env['clickerp.wa.model.binding'].search([]).write({'dispatch_mode': 'manual_only'})
        env['clickerp.wa.template'].search([]).write({'respect_business_hours': False})
        cls.partner = env['res.partner'].create({'name': 'Toko Sinar', 'phone': '081234567890', 'customer_rank': 1})
        cls.product = env['product.product'].create({'name': 'Mesin Kopi', 'type': 'consu', 'list_price': 1000, 'standard_price': 700, 'taxes_id': [(5, 0, 0)]})
        cls.order_a, cls.order_b = cls._order(cls.sales_a), cls._order(cls.sales_b)

    @classmethod
    def _inbox(cls, name, kind, **vals):
        return cls.Inbox.create({'name': name, 'omni_inbox_id': f'inbox-{name}', 'inbox_type': kind, 'is_active': True, 'phone_e164': '+6281100000000', **vals})

    @classmethod
    def _map(cls, user):
        return cls.env['clickerp.wa.user.mapping'].create({'user_id': user.id, 'omni_user_id': f'omni-{user.login}', 'omni_name': user.name, 'sync_status': 'verified',
                                                           'is_active': True})

    @classmethod
    def _allow(cls, user, inbox, **vals):
        return cls.Permission.create({'user_id': user.id, 'inbox_id': inbox.id, **vals})

    @classmethod
    def _delegate(cls, user, inbox, days=3, **vals):
        now = fields.Datetime.now()
        return cls._allow(user, inbox, can_act_as_backup=True, valid_from=now - timedelta(hours=1), valid_until=now + timedelta(days=days), **vals)

    @classmethod
    def _order(cls, user, **vals):
        return cls.env['sale.order'].create({'partner_id': cls.partner.id, 'user_id': user.id,
                                             'order_line': [(0, 0, {'product_id': cls.product.id, 'product_uom_qty': 2})], **vals})

    @classmethod
    def _invoice(cls, user, due_in=3, post=True):
        today = cls.env.company._clickerp_local_day()
        move = cls.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': cls.partner.id, 'invoice_user_id': user.id, 'invoice_date': today - timedelta(days=30),
            'invoice_date_due': today + timedelta(days=due_in), 'invoice_payment_term_id': False,
            'invoice_line_ids': [(0, 0, {'product_id': cls.product.id, 'quantity': 1, 'price_unit': 500, 'tax_ids': [(5, 0, 0)]})]})
        if post:
            move.action_post()
        return move

    def _evaluate(self, user, record, inbox, category='negotiation', **kw):
        return self.env['clickerp.wa.access']._evaluate(user, record, inbox, category, **kw)

    def _codes(self, result):
        return {(r['axis'], r['code']) for r in result['reasons']}

    def _composer(self, record, user):
        action = self.env['clickerp.wa.composer'].with_user(user).action_open(record._name, record.id)
        return self.env['clickerp.wa.composer'].with_user(user).browse(action['res_id'])

    def _send(self, record, user):
        wizard = self._composer(record, user)
        wizard.action_send()
        return self._logs(record)[:1]

    def _logs(self, record):
        return self.env['clickerp.wa.dispatch.log'].search([('res_model', '=', record._name), ('res_id', '=', record.id)])

    def _work(self):
        self.env['clickerp.wa.outbox.event']._cron_process()

    @contextmanager
    def later(self, **delta):
        moment = fields.Datetime.now() + timedelta(**delta)
        with patch.object(fields.Datetime, 'now', staticmethod(lambda *a: moment)):
            yield moment
