from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider


@tagged('post_install', '-at_install', 'clickerp_address', 'zf3')
class TestAiAddressParser(TransactionCase):
    """Alamat yang tidak terbaca aturan bisa dirapikan AI, hanya bila admin mengaktifkannya (ZF-044)."""

    def test_off_by_default_even_with_ai(self):
        with patch.object(AiConversation, '_get_provider', return_value=ScriptedProvider([])):
            self.assertFalse(self.env['clickerp.address.service'].external_parser_enabled())

    def test_result_is_marked_as_ai(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_address.external_parser_enabled', True)
        svc = self.env['clickerp.address.service']
        with patch.object(AiConversation, '_get_provider', return_value=None):
            self.assertFalse(svc.external_parser_enabled())
        answer = '{"street": "Jl. Melati No. 4", "rt": "2", "rw": "7", "zip": "40123", "country_code": "ID"}'
        provider = ScriptedProvider([{'content': [{'type': 'text', 'text': answer}], 'stop_reason': 'end_turn'}])
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            self.assertTrue(svc.external_parser_enabled())
            res = svc.external_parse('melati empat rt dua rw tujuh')['result']
        self.assertEqual((res['values']['street'], res['values']['rt'], res['values']['zip']), ('Jl. Melati No. 4', '2', '40123'))
        self.assertEqual(res['values']['raw_input'], 'melati empat rt dua rw tujuh')
        self.assertEqual({f['source'] for f in res['fields'].values()}, {'ai'})
        self.assertNotIn('high', {f['confidence'] for f in res['fields'].values()})
