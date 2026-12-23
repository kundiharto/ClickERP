import json

from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.clickerp_mcp.lib.protocol import META, MODERN

BASE = 'https://erp.contoh.test'


class McpData:
    """Data uji bersama: pengguna boleh, pengguna tanpa grup, dan pembuat koneksi."""

    @classmethod
    def _setup_mcp(cls):
        icp = cls.env['ir.config_parameter'].sudo()
        icp.set_bool('clickerp_mcp.enabled', True)
        icp.set_str('clickerp_mcp.public_url', BASE)
        cls.group_mcp = cls.env.ref('clickerp_mcp.group_mcp_user')
        cls.user = cls._user('ada', [cls.group_mcp.id])
        cls.other = cls._user('budi', [cls.group_mcp.id])
        cls.outsider = cls._user('tanpa_grup', [])

    @classmethod
    def _user(cls, login, groups, *xmlids):
        ids = [cls.env.ref('base.group_user').id, *groups, *[cls.env.ref(x).id for x in xmlids]]
        return cls.env['res.users'].create({'name': login.title(), 'login': 'mcp_' + login, 'password': 'mcp_' + login + '_sandi', 'group_ids': [(6, 0, ids)]})

    def connect(self, user=None, **scope):
        user = user or self.user
        connection = self.env['clickerp.mcp.connection']._open_connection(user, 'Uji', {'area_sales': True, **scope})
        return connection, self.env['clickerp.mcp.token']._issue(connection, 'key')

    def tool(self, connection, name, **args):
        """Panggil alat lewat lapisan koneksi (tanpa HTTP). → (data atau teks, galat?)"""
        env = connection._user_env('10.0.0.1')
        if not connection._tool_open(env, name):
            return 'tertutup', True
        result, _rejected = connection._call_tool(env, name, args)
        return result.get('structuredContent', result['content'][0]['text']), result['isError']

    def tool_names(self, connection):
        return {t['name'] for t in connection._list_tools(connection._user_env())}


class McpCase(McpData, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_mcp()


class McpHttpCase(McpData, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_mcp()

    def rpc(self, method, params=None, key=None, modern=True, request_id=1, headers=None, raw=None, drop=()):
        params = dict(params or {})
        send = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if key:
            send['Authorization'] = 'Bearer ' + key
        if modern:
            params['_meta'] = {META + 'protocolVersion': MODERN, META + 'clientCapabilities': {}, META + 'clientInfo': {'name': 'uji', 'version': '1'}}
            send.update({'MCP-Protocol-Version': MODERN, 'Mcp-Method': method})
            if method == 'tools/call':
                send['Mcp-Name'] = params.get('name', '')
        send.update(headers or {})
        for name in drop:
            send.pop(name, None)
        body = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if request_id is not None:
            body['id'] = request_id
        return self.url_open('/mcp', data=raw if raw is not None else json.dumps(body), headers=send, allow_redirects=False)
