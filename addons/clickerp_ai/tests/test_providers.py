import json
import os
from unittest.mock import MagicMock, patch

import requests

from odoo.tests import tagged
from odoo.tests.common import BaseCase, TransactionCase

from odoo.addons.clickerp_ai.models import ai_provider as P
from odoo.addons.clickerp_ai.models.ai_core import AiConversation


def _resp(status=200, payload=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = payload if payload is not None else {}
    return r


def _chat(message, finish='stop'):
    return _resp(200, {'choices': [{'message': message, 'finish_reason': finish}]})


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestProviderCatalog(BaseCase):

    def test_catalog_is_complete_and_consistent(self):
        self.assertGreaterEqual(len(P.PROVIDERS), 15)
        for code in ('anthropic', 'openai', 'gemini', 'mistral', 'groq', 'deepseek', 'xai', 'openrouter', 'azure_openai', 'ollama', 'custom'):
            self.assertIn(code, P.PROVIDERS)
        for code, spec in P.PROVIDERS.items():
            self.assertIn(spec['protocol'], ('anthropic', 'openai'), code)
            self.assertTrue(spec['label'])
            if spec.get('base_url'):
                self.assertTrue(spec['base_url'].startswith(('http://', 'https://')), code)
        self.assertEqual([c for c, _l in P.PROVIDER_SELECTION], list(P.PROVIDERS))

    def test_build_provider_requires_key_model_and_url(self):
        self.assertIsNone(P.build_provider('openai', '', ''))
        self.assertIsInstance(P.build_provider('openai', 'k', ''), P.OpenAICompatProvider)
        self.assertEqual(P.build_provider('openai', 'k', '').model, 'gpt-4.1')
        self.assertIsInstance(P.build_provider('anthropic', 'k', ''), P.AnthropicProvider)
        self.assertIsNotNone(P.build_provider('ollama', '', 'llama3.1'))     # lokal: tanpa kunci
        with self.assertRaises(P.AiProviderError):
            P.build_provider('custom', 'k', 'm', None)                     # URL wajib
        with self.assertRaises(P.AiProviderError):
            P.build_provider('custom', 'k', '', 'https://x.example/v1')    # model wajib
        with self.assertRaises(P.AiProviderError):
            P.build_provider('custom', 'k', 'm', 'ftp://x')               # skema ditolak
        with self.assertRaises(P.AiProviderError):
            P.build_provider('tidak_ada', 'k', 'm')


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestOpenAIAdapter(BaseCase):

    def _provider(self, code='openai', **kw):
        return P.build_provider(code, kw.pop('key', 'sk-uji'), kw.pop('model', ''), kw.pop('base_url', None), kw.pop('api_version', None))

    def test_message_translation_roundtrip_with_tools(self):
        msgs = [
            {'role': 'user', 'content': [{'type': 'text', 'text': 'Halo'}]},
            {'role': 'assistant', 'content': [{'type': 'text', 'text': 'Saya cek'},
                                              {'type': 'tool_use', 'id': 'c1', 'name': 'search_records', 'input': {'model': 'sale.order'}}]},
            {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': 'c1', 'content': '[1,2]'}]},
        ]
        out = P._to_openai_messages('SISTEM', msgs, {'vision': True, 'pdf': True})
        self.assertEqual(out[0], {'role': 'system', 'content': 'SISTEM'})
        self.assertEqual(out[1], {'role': 'user', 'content': 'Halo'})
        self.assertEqual(out[2]['tool_calls'][0]['function']['name'], 'search_records')
        self.assertEqual(json.loads(out[2]['tool_calls'][0]['function']['arguments']), {'model': 'sale.order'})
        self.assertEqual(out[3], {'role': 'tool', 'tool_call_id': 'c1', 'content': '[1,2]'})

    def test_images_and_pdf_follow_capabilities(self):
        img = {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': 'AAA'}}
        pdf = {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': 'BBB'}}
        ok = P._to_openai_messages('', [{'role': 'user', 'content': [{'type': 'text', 'text': 'x'}, img]}], {'vision': True})
        self.assertEqual(ok[0]['content'][1]['image_url']['url'], 'data:image/png;base64,AAA')
        with self.assertRaises(P.AiProviderError):
            P._to_openai_messages('', [{'role': 'user', 'content': [img]}], {'vision': False})
        with self.assertRaises(P.AiProviderError):
            P._to_openai_messages('', [{'role': 'user', 'content': [pdf]}], {'vision': True, 'pdf': False})
        withpdf = P._to_openai_messages('', [{'role': 'user', 'content': [pdf]}], {'pdf': True})
        self.assertEqual(withpdf[0]['content'][0]['file']['file_data'], 'data:application/pdf;base64,BBB')

    def test_request_shape_per_provider(self):
        tools = [{'name': 't', 'description': 'd', 'input_schema': {'type': 'object', 'properties': {}}}]
        msgs = [{'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}]}]
        cases = {'openai': ('https://api.openai.com/v1/chat/completions', 'max_completion_tokens'),
                 'groq': ('https://api.groq.com/openai/v1/chat/completions', 'max_tokens'),
                 'gemini': ('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', 'max_tokens')}
        for code, (url, token_param) in cases.items():
            with patch.object(P.requests, 'post', return_value=_chat({'content': 'ok'})) as post:
                self._provider(code).complete('s', msgs, tools, max_tokens=77)
            args, kwargs = post.call_args
            self.assertEqual(args[0], url, code)
            self.assertEqual(kwargs['headers']['authorization'], 'Bearer sk-uji')
            self.assertEqual(kwargs['json'][token_param], 77, code)
            self.assertEqual(kwargs['json']['tools'][0]['function']['name'], 't')

    def test_azure_ollama_openrouter_specifics(self):
        msgs = [{'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}]}]
        az = self._provider('azure_openai', model='gpt-uji', base_url='https://res.openai.azure.com/openai/deployments/gpt-uji', api_version='2024-10-21')
        with patch.object(P.requests, 'post', return_value=_chat({'content': 'ok'})) as post:
            az.complete('', msgs, [])
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs['headers']['api-key'], 'sk-uji')
        self.assertNotIn('authorization', kwargs['headers'])
        self.assertEqual(kwargs['params'], {'api-version': '2024-10-21'})
        self.assertNotIn('tools', kwargs['json'])
        ol = self._provider('ollama', key='')
        with patch.object(P.requests, 'post', return_value=_chat({'content': 'ok'})) as post:
            ol.complete('', msgs, [])
        self.assertNotIn('authorization', post.call_args.kwargs['headers'])
        orr = self._provider('openrouter')
        with patch.object(P.requests, 'post', return_value=_chat({'content': 'ok'})) as post:
            orr.complete('', msgs, [])
        self.assertEqual(post.call_args.kwargs['headers']['X-Title'], 'ClickERP')

    def test_response_parsing(self):
        p = self._provider()
        with patch.object(P.requests, 'post', return_value=_chat({'content': None, 'tool_calls': [
                {'id': 'a', 'type': 'function', 'function': {'name': 'aggregate', 'arguments': '{"model": "sale.order"}'}},
                {'id': 'b', 'type': 'function', 'function': {'name': 'get_record', 'arguments': 'bukan json'}}]}, 'tool_calls')):
            res = p.complete('', [{'role': 'user', 'content': 'x'}], [])
        self.assertEqual(res['stop_reason'], 'tool_use')
        self.assertEqual(res['content'][0], {'type': 'tool_use', 'id': 'a', 'name': 'aggregate', 'input': {'model': 'sale.order'}})
        self.assertEqual(res['content'][1]['input'], {})
        with patch.object(P.requests, 'post', return_value=_chat({'content': 'Halo'}, 'length')):
            res = p.complete('', [{'role': 'user', 'content': 'x'}], [])
        self.assertEqual(res, {'content': [{'type': 'text', 'text': 'Halo'}], 'stop_reason': 'max_tokens'})

    def test_errors_are_friendly_and_never_leak_key(self):
        p = self._provider('mistral', key='RAHASIA-123')
        msgs = [{'role': 'user', 'content': 'x'}]
        for status, word in ((401, 'Kunci API ditolak'), (429, 'kuota'), (404, 'tidak ditemukan'), (503, 'Gangguan')):
            with patch.object(P.requests, 'post', return_value=_resp(status)):
                with self.assertRaises(P.AiProviderError) as cm:
                    p.complete('', msgs, [])
            self.assertIn(word, str(cm.exception))
            self.assertNotIn('RAHASIA', str(cm.exception))
        with patch.object(P.requests, 'post', side_effect=requests.ConnectionError('RAHASIA-123')):
            with self.assertRaises(P.AiProviderError) as cm:
                p.complete('', msgs, [])
        self.assertNotIn('RAHASIA', str(cm.exception))
        r = _resp(200)
        r.json.side_effect = ValueError
        with patch.object(P.requests, 'post', return_value=r):
            with self.assertRaises(P.AiProviderError):
                p.complete('', msgs, [])


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestProviderConfig(TransactionCase):

    def setUp(self):
        super().setUp()
        self.icp = self.env['ir.config_parameter'].sudo()
        self.env_patch = patch.dict(os.environ, {}, clear=False)
        self.env_patch.start()
        for var in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY'):
            os.environ.pop(var, None)
        self.addCleanup(self.env_patch.stop)

    def test_default_is_anthropic_with_legacy_key(self):
        self.icp.set_str('clickerp_ai.provider', '')
        self.icp.set_str('clickerp_ai.api_key', 'legacy-key')
        self.icp.set_str('clickerp_ai.model', 'claude-lama')
        prov = P.provider_from_config(self.icp)
        self.assertEqual((prov.code, prov.model, prov._api_key), ('anthropic', 'claude-lama', 'legacy-key'))

    def test_switching_provider_uses_its_own_key_and_model(self):
        self.icp.set_str('clickerp_ai.api_key.openai', 'sk-openai')
        self.icp.set_str('clickerp_ai.model.openai', 'gpt-uji')
        self.icp.set_str('clickerp_ai.provider', 'openai')
        prov = P.provider_from_config(self.icp)
        self.assertEqual((prov.code, prov.model, prov._api_key), ('openai', 'gpt-uji', 'sk-openai'))
        self.icp.set_str('clickerp_ai.provider', 'gemini')      # belum ada kunci
        self.assertIsNone(P.provider_from_config(self.icp))

    def test_environment_key_wins_and_disabled_returns_none(self):
        self.icp.set_str('clickerp_ai.provider', 'openai')
        self.icp.set_str('clickerp_ai.api_key.openai', 'dari-db')
        os.environ['OPENAI_API_KEY'] = 'dari-env'
        self.assertEqual(P.provider_from_config(self.icp)._api_key, 'dari-env')
        self.icp.set_bool('clickerp_ai.enabled', False)
        self.assertIsNone(P.provider_from_config(self.icp))

    def test_conversation_get_provider_swallows_config_errors(self):
        self.icp.set_str('clickerp_ai.provider', 'custom')
        self.icp.set_str('clickerp_ai.api_key.custom', 'k')      # tanpa URL/model → galat konfigurasi
        self.assertIsNone(self.env['clickerp.ai.conversation']._get_provider())

    def test_settings_roundtrip_per_provider(self):
        Settings = self.env['res.config.settings']
        Settings.create({'clickerp_ai_provider': 'openai', 'clickerp_ai_model': 'gpt-x', 'clickerp_ai_api_key': 'sk-1'}).execute()
        Settings.create({'clickerp_ai_provider': 'groq', 'clickerp_ai_model': 'llama-x', 'clickerp_ai_api_key': 'gsk-2'}).execute()
        self.assertEqual(self.icp.get_str('clickerp_ai.provider'), 'groq')
        self.assertEqual(self.icp.get_str('clickerp_ai.api_key.openai'), 'sk-1')       # tidak tertimpa
        values = Settings.get_values()
        self.assertEqual((values['clickerp_ai_provider'], values['clickerp_ai_api_key'], values['clickerp_ai_model']), ('groq', 'gsk-2', 'llama-x'))
        form = Settings.new({'clickerp_ai_provider': 'openai'})
        form._onchange_clickerp_ai_provider()
        self.assertEqual((form.clickerp_ai_api_key, form.clickerp_ai_model), ('sk-1', 'gpt-x'))

    def test_settings_keep_legacy_params_for_anthropic(self):
        self.env['res.config.settings'].create({'clickerp_ai_provider': 'anthropic', 'clickerp_ai_model': 'claude-baru', 'clickerp_ai_api_key': 'ant-1'}).execute()
        self.assertEqual((self.icp.get_str('clickerp_ai.api_key'), self.icp.get_str('clickerp_ai.model')), ('ant-1', 'claude-baru'))

    def test_hint_shows_status(self):
        form = self.env['res.config.settings'].new({'clickerp_ai_provider': 'ollama'})
        self.assertTrue(form.clickerp_ai_no_key)
        self.assertIn('host.docker.internal', form.clickerp_ai_hint)
        form = self.env['res.config.settings'].new({'clickerp_ai_provider': 'azure_openai'})
        self.assertTrue(form.clickerp_ai_is_azure and form.clickerp_ai_needs_base_url)

    def test_connection_test_success_and_failure_are_logged_without_key(self):
        form = self.env['res.config.settings'].create({'clickerp_ai_provider': 'openai', 'clickerp_ai_api_key': 'sk-RAHASIA'})
        with patch.object(P.requests, 'post', return_value=_chat({'content': 'OK'})):
            res = form.action_clickerp_ai_test()
        self.assertEqual(res['params']['type'], 'success')
        with patch.object(P.requests, 'post', return_value=_resp(401)):
            res = form.action_clickerp_ai_test()
        self.assertEqual(res['params']['type'], 'danger')
        self.assertIn('Kunci API ditolak', res['params']['message'])
        logs = self.env['clickerp.ai.log'].sudo().search([('tool', '=', 'ai.test_connection')])
        self.assertTrue(logs)
        self.assertFalse(any('RAHASIA' in (l.args or '') + (l.result or '') for l in logs))
        self.icp.set_str('clickerp_ai.api_key.mistral', '')   # hermetik: tidak bergantung pada kunci yang tersimpan di database
        os.environ.pop('MISTRAL_API_KEY', None)
        empty = self.env['res.config.settings'].create({'clickerp_ai_provider': 'mistral', 'clickerp_ai_api_key': False, 'clickerp_ai_model': False,
                                                         'clickerp_ai_base_url': False})   # default_get memuat nilai penyedia aktif; kosongkan eksplisit
        self.assertEqual(empty.action_clickerp_ai_test()['params']['type'], 'warning')
        bad = self.env['res.config.settings'].create({'clickerp_ai_provider': 'custom', 'clickerp_ai_api_key': 'k'})
        self.assertEqual(bad.action_clickerp_ai_test()['params']['type'], 'danger')

    def test_full_agent_loop_works_through_openai_adapter(self):
        """Percakapan asisten berjalan utuh (tool call → hasil alat → jawaban akhir) lewat adaptor OpenAI."""
        self.icp.set_str('clickerp_ai.provider', 'openai')
        self.icp.set_str('clickerp_ai.api_key.openai', 'sk-uji')
        conv = self.env['clickerp.ai.conversation'].create({})
        calls = [_chat({'content': None, 'tool_calls': [{'id': 'x1', 'type': 'function', 'function': {
                     'name': 'list_models', 'arguments': '{"query": "sale.order"}'}}]}, 'tool_calls'),
                 _chat({'content': 'Ada model penjualan.'})]
        with patch.object(P.requests, 'post', side_effect=calls) as post:
            payload = conv.send_message('Model apa yang ada?')
        self.assertEqual(post.call_count, 2)
        second = post.call_args_list[1].kwargs['json']['messages']
        self.assertEqual([m['role'] for m in second][-2:], ['assistant', 'tool'])
        self.assertEqual(payload['messages'][-1]['text'], 'Ada model penjualan.')
        log = self.env['clickerp.ai.log'].sudo().search([('kind', '=', 'llm_call'), ('conversation_id', '=', conv.id)], limit=1)
        self.assertIn('openai', log.args)


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestServiceLogInProduction(TransactionCase):

    def test_log_uses_separate_cursor_outside_test_mode(self):
        """Regresi: jalur produksi (config['test_enable'] False) pernah gagal dengan AttributeError."""
        import contextlib
        from odoo.addons.clickerp_ai.models import ai_service
        cr = self.env.cr

        @contextlib.contextmanager
        def fake_cursor():
            yield cr

        with patch.object(ai_service, 'config', {'test_enable': False}), patch.object(type(self.env.registry), 'cursor', lambda s: fake_cursor()):
            self.env['clickerp.ai.service']._log('llm_call', 'uji.produksi', {'a': 1}, 'ok')
        self.assertTrue(self.env['clickerp.ai.log'].sudo().search([('tool', '=', 'uji.produksi')]))
