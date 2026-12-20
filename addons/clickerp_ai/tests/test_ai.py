import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import NOT_CONFIGURED, AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
from odoo.addons.clickerp_ai.models.ai_tools import run_tool


def tool_use(name, args, uid='tu_1'):
    return {'content': [{'type': 'tool_use', 'id': uid, 'name': name, 'input': args}], 'stop_reason': 'tool_use'}


def text(t):
    return {'content': [{'type': 'text', 'text': t}], 'stop_reason': 'end_turn'}


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestClickerpAi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Internal + "Pembuatan Kontak" (bisa membuat res.partner), tanpa hak apa pun atas akuntansi/negara.
        groups = [cls.env.ref('base.group_user').id, cls.env.ref('base.group_partner_manager').id]
        cls.plain = cls.env['res.users'].create({
            'name': 'Pengguna Biasa', 'login': 'plain_ai', 'group_ids': [(6, 0, groups)]})
        cls.other = cls.env['res.users'].create({
            'name': 'Pengguna Lain', 'login': 'other_ai', 'group_ids': [(6, 0, groups)]})

    def _conv(self, user):
        return self.env['clickerp.ai.conversation'].with_user(user).create({})

    def _run(self, user, name, args, uid='tu_1'):
        conv = self._conv(user)
        return run_tool(self.env(user=user), conv, name, args, uid), conv

    # ---- baca
    def test_read_respects_acl(self):
        (text_, err), _ = self._run(self.plain, 'search_records', {'model': 'res.country', 'fields': ['name']})
        self.assertFalse(err)  # negara boleh dibaca semua pengguna internal
        (text_, err), _ = self._run(self.plain, 'search_records', {'model': 'account.move'})
        self.assertTrue(err)
        self.assertIn('izin', text_)

    def test_blocked_models(self):
        for m in ('res.users', 'ir.config_parameter', 'res.groups', 'clickerp.ai.log'):
            (text_, err), _ = self._run(self.env.ref('base.user_admin'), 'search_records', {'model': m})
            self.assertTrue(err, m)
            self.assertIn('tidak boleh', text_)

    def test_secret_fields_never_listed(self):
        (text_, err), _ = self._run(self.env.ref('base.user_admin'), 'describe_model', {'model': 'res.partner'})
        self.assertFalse(err)
        names = {f['nama'] for f in json.loads(text_)['kolom']}
        self.assertNotIn('password', names)

    def test_bad_domain_rejected(self):
        (text_, err), _ = self._run(self.env.ref('base.user_admin'), 'search_records',
                                    {'model': 'res.partner', 'domain': [['name', 'DROP', 'x']]})
        self.assertTrue(err)

    def test_limit_capped(self):
        admin = self.env.ref('base.user_admin')
        (text_, err), _ = self._run(admin, 'search_records', {'model': 'res.country', 'fields': ['name'], 'limit': 99999})
        self.assertFalse(err)
        self.assertLessEqual(json.loads(text_)['ditampilkan'], 50)

    def test_aggregate(self):
        admin = self.env.ref('base.user_admin')
        (text_, err), _ = self._run(admin, 'aggregate', {'model': 'res.partner', 'groupby': ['company_id']})
        self.assertFalse(err, text_)
        (text_, err), _ = self._run(admin, 'aggregate', {'model': 'res.partner', 'groupby': ['nama_ngawur']})
        self.assertTrue(err)

    # ---- tulis: usul -> setuju
    def test_proposal_does_not_execute_until_approved(self):
        before = self.env['res.partner'].search_count([('name', '=', 'PT Usulan AI')])
        (text_, err), conv = self._run(self.plain, 'propose_create',
                                       {'model': 'res.partner', 'values': {'name': 'PT Usulan AI'}, 'reason': 'tes'})
        self.assertFalse(err, text_)
        self.assertEqual(self.env['res.partner'].search_count([('name', '=', 'PT Usulan AI')]), before)
        action = conv.action_ids
        self.assertEqual(action.state, 'pending')
        action.with_user(self.plain).action_approve()
        self.assertEqual(action.state, 'done')
        self.assertEqual(self.env['res.partner'].search_count([('name', '=', 'PT Usulan AI')]), before + 1)
        kinds = self.env['clickerp.ai.log'].sudo().search([('conversation_id', '=', conv.id)]).mapped('kind')
        self.assertIn('action_proposed', kinds)
        self.assertIn('action_approved', kinds)

    def test_only_owner_can_approve_and_only_once(self):
        _res, conv = self._run(self.plain, 'propose_create',
                               {'model': 'res.partner', 'values': {'name': 'PT Curang'}, 'reason': 'tes'})
        action = conv.action_ids
        with self.assertRaises(AccessError):
            action.with_user(self.other).action_approve()
        action.with_user(self.plain).action_approve()
        with self.assertRaises(UserError):
            action.with_user(self.plain).action_approve()

    def test_reject(self):
        _res, conv = self._run(self.plain, 'propose_create',
                               {'model': 'res.partner', 'values': {'name': 'PT Tolak'}, 'reason': 'tes'})
        conv.action_ids.with_user(self.plain).action_reject()
        self.assertEqual(conv.action_ids.state, 'rejected')
        self.assertFalse(self.env['res.partner'].search([('name', '=', 'PT Tolak')]))

    def test_no_privilege_escalation_on_proposal(self):
        (text_, err), conv = self._run(self.plain, 'propose_create',
                                       {'model': 'res.country', 'values': {'name': 'Negara Palsu', 'code': 'ZZ'}, 'reason': 'x'})
        self.assertTrue(err)
        self.assertFalse(conv.action_ids)

    def test_unlisted_method_rejected(self):
        partner = self.env['res.partner'].create({'name': 'X'})
        (text_, err), conv = self._run(self.env.ref('base.user_admin'), 'propose_action',
                                       {'model': 'res.partner', 'ids': [partner.id], 'method': 'unlink', 'reason': 'x'})
        self.assertTrue(err)
        self.assertTrue(partner.exists())

    def test_failed_execution_rolls_back(self):
        _res, conv = self._run(self.plain, 'propose_create',
                               {'model': 'res.partner', 'values': {'name': 'PT Gagal', 'parent_id': 999999}, 'reason': 'x'})
        action = conv.action_ids
        action.with_user(self.plain).action_approve()
        self.assertEqual(action.state, 'failed')
        self.assertFalse(self.env['res.partner'].search([('name', '=', 'PT Gagal')]))

    def test_users_cannot_tamper_logs_or_actions(self):
        _res, conv = self._run(self.plain, 'propose_create',
                               {'model': 'res.partner', 'values': {'name': 'PT Log'}, 'reason': 'x'})
        log = self.env['clickerp.ai.log'].with_user(self.plain).search([], limit=1)
        self.assertTrue(log)
        with self.assertRaises(AccessError):
            log.write({'result': 'dihapus'})
        with self.assertRaises(AccessError):
            log.unlink()
        with self.assertRaises(AccessError):
            conv.action_ids.with_user(self.plain).write({'state': 'done'})
        # log pengguna lain tak terlihat
        self.assertFalse(self.env['clickerp.ai.log'].with_user(self.other).search([('user_id', '=', self.plain.id)]))

    # ---- agen
    def test_agent_loop_with_tool(self):
        provider = ScriptedProvider([
            tool_use('search_records', {'model': 'res.country', 'fields': ['name'], 'limit': 2}),
            text('Ada dua negara contoh.'),
        ])
        conv = self._conv(self.plain)
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            payload = conv.send_message('Tampilkan negara')
        roles = [m['role'] for m in payload['messages']]
        self.assertEqual(roles, ['user', 'assistant', 'assistant'])
        self.assertEqual(payload['messages'][-1]['text'], 'Ada dua negara contoh.')
        # panggilan kedua ke penyedia memuat tool_result dari pengguna yang sama
        second = provider.calls[1]['messages']
        self.assertEqual(second[-1]['content'][0]['type'], 'tool_result')
        self.assertIn('Bahasa Indonesia', provider.calls[0]['system'])

    def test_agent_proposal_flow_surfaces_action(self):
        provider = ScriptedProvider([
            tool_use('propose_create', {'model': 'res.partner', 'values': {'name': 'PT Via Agen'}, 'reason': 'diminta'}, 'tu_9'),
            text('Usulan sudah dibuat, mohon setujui.'),
        ])
        conv = self._conv(self.plain)
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            payload = conv.send_message('Buat pelanggan PT Via Agen')
        acts = [a for m in payload['messages'] for a in m.get('actions', [])]
        self.assertEqual(len(acts), 1)
        self.assertEqual(acts[0]['state'], 'pending')
        self.assertFalse(self.env['res.partner'].search([('name', '=', 'PT Via Agen')]))

    def test_unconfigured_gives_instructions(self):
        conv = self._conv(self.plain)
        with patch.object(AiConversation, '_get_provider', return_value=None):
            payload = conv.send_message('halo')
        self.assertEqual(payload['messages'][-1]['text'], NOT_CONFIGURED)

    def test_step_limit_stops_runaway_loop(self):
        provider = ScriptedProvider([tool_use('list_models', {}, f'tu_{i}') for i in range(20)])
        conv = self._conv(self.plain)
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            payload = conv.send_message('loop')
        self.assertIn('batas langkah', payload['messages'][-1]['text'])
        self.assertLessEqual(len(provider.calls), 8)

    def test_cannot_use_other_users_conversation(self):
        conv = self._conv(self.plain)
        with self.assertRaises(AccessError):
            conv.with_user(self.other).send_message('intip')


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestAiService(TransactionCase):

    def _provider(self, n=1, stop='end_turn'):
        return ScriptedProvider([text('{"ok": 1}') for _ in range(n)])

    def test_01_logs_call_without_content(self):
        provider = self._provider()
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            out = self.env['clickerp.ai.service'].ask_json('uji.log', 'sistem', 'rahasia pelanggan')
        self.assertEqual(out, {'ok': 1})
        log = self.env['clickerp.ai.log'].sudo().search([('tool', '=', 'uji.log')])
        self.assertEqual(log.kind, 'llm_call')
        self.assertNotIn('rahasia', (log.args or '') + (log.result or ''))
        self.assertIn('chars', log.args)

    def test_02_redaction(self):
        from odoo.addons.clickerp_ai.models.ai_service import redact_text
        clean, n = redact_text('Hubungi budi@example.com atau 0812-3456-7890, NPWP 01.234.567.8-901.000, NIK 3201234567890001, bayar Rp 1500000')
        self.assertNotIn('budi@example.com', clean)
        self.assertNotIn('3201234567890001', clean)
        self.assertNotIn('0812', clean)
        self.assertNotIn('01.234.567.8', clean)
        self.assertIn('1500000', clean, 'nominal biasa tidak boleh disamarkan')
        self.assertGreaterEqual(n, 4)
        provider = self._provider()
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            self.env['clickerp.ai.service'].ask_text('uji.redact', 's', 'email budi@example.com')
        sent = provider.calls[0]['messages'][0]['content'][0]['text']
        self.assertEqual(sent, 'email [EMAIL]')
        log = self.env['clickerp.ai.log'].sudo().search([('tool', '=', 'uji.redact')])
        self.assertIn('"redacted": 1', log.args)
        # dapat dimatikan
        provider = self._provider()
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            self.env['clickerp.ai.service'].ask_text('uji.redact', 's', 'email budi@example.com', redact=False)
        self.assertIn('budi@example.com', provider.calls[0]['messages'][0]['content'][0]['text'])

    def test_03_images_are_not_touched(self):
        provider = self._provider()
        block = {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': 'A' * 40}}
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            self.env['clickerp.ai.service'].complete('uji.img', 's', [{'role': 'user', 'content': [block, {'type': 'text', 'text': 'x@y.com'}]}])
        content = provider.calls[0]['messages'][0]['content']
        self.assertEqual(content[0], block)
        self.assertEqual(content[1]['text'], '[EMAIL]')

    def test_04_errors_and_quota(self):
        service = self.env['clickerp.ai.service']
        with patch.object(AiConversation, '_get_provider', return_value=None):
            with self.assertRaises(UserError):
                service.ask_text('uji', 's', 'x')
        from odoo.addons.clickerp_ai.models.ai_provider import AiProviderError

        class Boom:
            def complete(self, *a, **k):
                raise AiProviderError('gagal jaringan')
        with patch.object(AiConversation, '_get_provider', return_value=Boom()):
            try:
                service.ask_text('uji.err', 's', 'x')
                self.fail('UserError seharusnya muncul')
            except UserError:
                pass
        entry = self.env['clickerp.ai.log'].sudo().search([('tool', '=', 'uji.err')])
        self.assertEqual(entry.kind, 'llm_error')
        self.assertEqual(entry.user_id, self.env.user)
        with patch.object(AiConversation, '_get_provider', return_value=ScriptedProvider([text('bukan json')])):
            with self.assertRaises(UserError):
                service.ask_json('uji', 's', 'x')
        # kuota: pengguna biasa dibatasi, superuser tidak
        user = self.env['res.users'].create({'name': 'Kuota', 'login': 'kuota_ai', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.env['ir.config_parameter'].sudo().set_int('clickerp_ai.max_calls_per_hour', 2)
        svc = service.with_user(user)
        with patch.object(AiConversation, '_get_provider', return_value=self._provider(5)):
            svc.ask_text('uji.q', 's', 'a')
            svc.ask_text('uji.q', 's', 'b')
            with self.assertRaises(UserError):
                svc.ask_text('uji.q', 's', 'c')
            service.ask_text('uji.q', 's', 'd')  # superuser/sudo lolos
