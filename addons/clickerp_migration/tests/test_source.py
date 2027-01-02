import threading
from socketserver import ThreadingMixIn
from unittest.mock import patch
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

from odoo.tests import BaseCase, tagged

from odoo.addons.clickerp_migration.lib import source as S


class Server(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True


class Handler(SimpleXMLRPCRequestHandler):
    rpc_paths = ('/xmlrpc/2/common', '/xmlrpc/2/object')


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestSource(BaseCase):

    def setUp(self):
        super().setUp()
        self.version, self.seen = '15.0', []
        server = Server(('127.0.0.1', 0), requestHandler=Handler, allow_none=True, logRequests=False)
        server.register_function(lambda: {'server_version': self.version}, 'version')
        server.register_function(lambda db, login, key, env: 5 if key == 'benar' else False, 'authenticate')

        def execute(db, uid, key, model, method, args, kwargs):
            self.seen.append(method)
            if model == 'tak.ada':
                raise ValueError(model)
            return {'nama': {'type': 'char'}} if method == 'fields_get' else 3
        server.register_function(execute, 'execute_kw')
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f'http://127.0.0.1:{server.server_address[1]}'

    def open(self, key='benar'):
        return S.OdooSource(self.url, 'db', 'saya', key, pause=0)

    def code(self, job):
        with self.assertRaises(S.SourceError) as caught:
            job()
        return caught.exception.code

    def test_reads_but_can_never_write(self):
        source = self.open().connect()
        self.assertEqual(source.count('res.partner'), 3)
        for method in ('write', 'create', 'unlink', 'action_confirm', 'message_post'):
            self.assertEqual(self.code(lambda method=method: source.call('res.partner', method, [1])), 'refused')
        self.assertEqual(set(self.seen), {'fields_get', 'search_count'})

    def test_problems_are_told_apart(self):
        self.assertEqual(self.code(lambda: self.open('salah').connect()), 'login')
        self.version = '17.0'
        self.assertEqual(self.code(lambda: self.open().connect()), 'version')
        self.assertEqual(self.code(lambda: S.OdooSource('http://127.0.0.1:1', 'db', 'saya', 'x').connect()), 'unreachable')

    def test_a_missing_module_is_simply_empty(self):
        source = self.open().connect()
        self.assertEqual((source.rows('tak.ada', [], ['nama']), source.count('tak.ada'), source.tally('tak.ada', [], 'nama')), ([], 0, {}))

    def test_address(self):
        self.assertEqual(S.clean_url('erp.example.com/web#home'), 'https://erp.example.com')
        self.assertEqual(S.clean_url(' https://erp.example.com:8443/ '), 'https://erp.example.com:8443')
        for text in ('', 'ftp://x', 'https://', 'https://a:b@erp.example.com'):
            self.assertEqual(self.code(lambda text=text: S.clean_url(text)), 'address', text)
        with patch.object(S, '_private', lambda host: False):
            self.assertEqual(self.code(lambda: S.clean_url('http://erp.example.com')), 'insecure')
