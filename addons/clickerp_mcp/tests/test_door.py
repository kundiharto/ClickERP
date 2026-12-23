import json

from odoo.tests import tagged

from odoo.addons.clickerp_mcp.controllers.main import MAX_BODY
from odoo.addons.clickerp_mcp.models.connection import MAX_REJECTS

from .common import BASE, McpHttpCase


@tagged('post_install', '-at_install', 'clickerp_mcp')
class TestDoor(McpHttpCase):

    def test_modern_flow(self):
        connection, key = self.connect(free_search=True)
        discover = self.rpc('server/discover', key=key)
        self.assertEqual(discover.status_code, 200)
        result = discover.json()['result']
        self.assertEqual(result['resultType'], 'complete')
        self.assertIn('2026-07-28', result['supportedVersions'])
        self.assertEqual(result['cacheScope'], 'private')
        self.assertEqual(result['_meta']['io.modelcontextprotocol/serverInfo']['name'], 'ClickERP')
        tools = self.rpc('tools/list', key=key).json()['result']
        names = [t['name'] for t in tools['tools']]
        self.assertEqual(names, sorted(names))
        self.assertIn('search_records', names)
        self.assertGreater(tools['ttlMs'], 0)
        for tool in tools['tools']:
            self.assertEqual(tool['inputSchema']['type'], 'object')
        call = self.rpc('tools/call', {'name': 'search_records', 'arguments': {'model': 'res.country', 'domain': [['code', '=', 'ID']], 'fields': ['name']}}, key=key)
        result = call.json()['result']
        self.assertFalse(result['isError'])
        self.assertEqual(result['structuredContent']['total_cocok'], 1)
        self.assertEqual(json.loads(result['content'][0]['text']), result['structuredContent'])
        log = self.env['clickerp.ai.log'].sudo().search([('connection_id', '=', connection.id)], limit=1)
        self.assertEqual((log.user_id, log.kind, log.tool), (self.user, 'tool_read', 'search_records'))
        self.assertTrue(log.ip)
        self.assertTrue(connection.last_used_at)

    def test_legacy_flow(self):
        _connection, key = self.connect()
        started = self.rpc('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'lama', 'version': '1'}}, key=key, modern=False).json()['result']
        self.assertEqual(started['protocolVersion'], '2025-06-18')
        self.assertEqual(started['serverInfo']['name'], 'ClickERP')
        ready = self.rpc('notifications/initialized', key=key, modern=False, request_id=None)
        self.assertEqual((ready.status_code, ready.content), (202, b''))
        self.assertEqual(self.rpc('ping', key=key, modern=False).json()['result'], {})
        result = self.rpc('tools/list', key=key, modern=False, headers={'MCP-Protocol-Version': '2025-06-18'}).json()['result']
        self.assertTrue(result['tools'])
        self.assertNotIn('resultType', result)

    def test_protocol_errors(self):
        _connection, key = self.connect()
        for response, status, code in (
                (self.rpc('resources/list', key=key), 404, -32601), (self.rpc('ping', key=key), 404, -32601), (self.rpc('tools/list', key=key, headers={'Mcp-Method': 'lain'}), 400, -32020),
                (self.rpc('tools/list', key=key, raw='{rusak'), 400, -32700), (self.rpc('tools/call', {'name': 'unlink'}, key=key), 400, -32602),
                (self.rpc('tools/call', {'name': 'search_records', 'arguments': []}, key=key), 400, -32602), (self.rpc('tools/list', key=key, headers={'Content-Type': 'text/plain'}), 415, -32600),
                (self.rpc('resources/list', key=key, modern=False), 200, -32601)):
            self.assertEqual((response.status_code, response.json()['error']['code']), (status, code), response.text)

    def test_key_only_through_the_header(self):
        _connection, key = self.connect()
        self.assertEqual(self.rpc('tools/list').status_code, 401)
        self.assertEqual(self.rpc('tools/list', key='cmcp_salah').status_code, 401)
        self.assertEqual(self.url_open('/mcp?access_token=' + key, data='{}', headers={'Content-Type': 'application/json'}).status_code, 401)
        self.authenticate(self.user.login, 'mcp_ada_sandi')
        self.assertEqual(self.rpc('tools/list').status_code, 401, 'cookie login tidak boleh membuka pintu ini')

    def test_login_cookie_never_changes_identity(self):
        """Peramban yang sedang login sebagai orang lain tidak mengubah siapa yang bekerja: pemilik kunci yang menentukan."""
        connection, key = self.connect(free_search=True)
        self.authenticate('admin', 'admin')
        self.rpc('tools/call', {'name': 'search_records', 'arguments': {'model': 'res.country'}}, key=key)
        self.assertEqual(self.env['clickerp.ai.log'].sudo().search([('connection_id', '=', connection.id)], limit=1).user_id, self.user)

    def test_browser_origin(self):
        _connection, key = self.connect()
        for origin in ('https://jahat.example', 'null', BASE + '.jahat.example', 'http://erp.contoh.test'):
            response = self.rpc('tools/list', key=key, headers={'Origin': origin})
            self.assertEqual(response.status_code, 403, origin)
            self.assertNotIn('Access-Control-Allow-Origin', response.headers)
        self.assertEqual(self.rpc('tools/list', key=key, headers={'Origin': BASE}).status_code, 200)
        self.env['ir.config_parameter'].sudo().set_str('clickerp_mcp.allowed_origins', 'https://satu.example, https://dua.example/')
        response = self.rpc('tools/list', key=key, headers={'Origin': 'https://dua.example'})
        self.assertEqual((response.status_code, response.headers['Access-Control-Allow-Origin']), (200, 'https://dua.example'))

    def test_other_methods_and_size(self):
        _connection, key = self.connect()
        self.assertEqual(self.url_open('/mcp').status_code, 405)
        response = self.rpc('tools/list', key=key, raw=json.dumps({'x': 'a' * (MAX_BODY + 10)}))
        self.assertEqual(response.status_code, 413)

    def test_switch_off_stops_everything(self):
        _connection, key = self.connect()
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_mcp.enabled', False)
        self.assertEqual(self.rpc('tools/list', key=key).status_code, 404)

    def test_rate_limit(self):
        _connection, key = self.connect()
        self.env['ir.config_parameter'].sudo().set_int('clickerp_mcp.per_minute', 2)
        codes = [self.rpc('tools/list', key=key).status_code for _i in range(3)]
        self.assertEqual(codes, [200, 200, 429])

    def test_paused_after_repeated_probing(self):
        connection, key = self.connect()
        for _i in range(MAX_REJECTS):
            self.rpc('tools/call', {'name': 'search_records', 'arguments': {'model': 'res.users'}}, key=key)
        self.env.invalidate_all()
        self.assertEqual(connection.state, 'paused')
        self.assertEqual(self.rpc('tools/list', key=key).status_code, 401)

    def test_no_cookie_and_no_cache(self):
        _connection, key = self.connect()
        response = self.rpc('tools/list', key=key)
        self.assertNotIn('Set-Cookie', response.headers)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
