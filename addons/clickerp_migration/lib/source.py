"""Pembaca sistem lama lewat XML-RPC. Tidak mengenal ORM, dan tidak punya jalan untuk menulis."""
import http.client
import ipaddress
import socket
import time
import xmlrpc.client
from urllib.parse import urlsplit

READ_ONLY = frozenset({'search_read', 'search_count', 'read_group', 'fields_get', 'read'})
ACTIVE = {'active_test': False}


class SourceError(Exception):
    """code: address | insecure | unreachable | login | version | refused | missing"""

    def __init__(self, code, detail=''):
        super().__init__(f'{code} {detail}'.strip())
        self.code, self.detail = code, detail


def _private(host):
    """Benar hanya bila semua alamatnya berada di jaringan sendiri."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return bool(found) and all(ipaddress.ip_address(address.split('%')[0]).is_private for address in found)


def clean_url(text):
    """Alamat dasarnya saja, mis. https://erp.contoh.id. Kunci tidak boleh melintas di internet tanpa sandi."""
    text = (text or '').strip()
    parts = urlsplit(text if '://' in text else f'https://{text}')
    try:
        host, port = parts.hostname, parts.port
    except ValueError:
        raise SourceError('address') from None
    if parts.scheme not in ('http', 'https') or not host or parts.username or parts.password:
        raise SourceError('address')
    if parts.scheme == 'http' and not _private(host):
        raise SourceError('insecure')
    return f"{parts.scheme}://{f'[{host}]' if ':' in host else host}{f':{port}' if port else ''}"


class _Patience:
    timeout = 60

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


class _Http(_Patience, xmlrpc.client.Transport):
    pass


class _Https(_Patience, xmlrpc.client.SafeTransport):
    pass


class OdooSource:
    """Hanya perintah di READ_ONLY yang dikirim. `pause` memberi napas ke server yang sedang dipakai orang."""

    def __init__(self, url, database, login, key, pause=.05):
        self.url, self.database, self.login, self._key, self.pause = clean_url(url), database, login, key, pause
        self.uid, self.version, self._fields = None, '', {}

    def _proxy(self, service):
        transport = (_Https if self.url.startswith('https') else _Http)()
        return xmlrpc.client.ServerProxy(f'{self.url}/xmlrpc/2/{service}', transport=transport, allow_none=True)

    def _send(self, service, method, *args):
        try:
            with self._proxy(service) as proxy:
                return getattr(proxy, method)(*args)
        except xmlrpc.client.Fault as fault:
            lines = (fault.faultString or '').strip().splitlines()
            raise SourceError('refused', lines[-1][:200] if lines else '') from None
        except (OSError, http.client.HTTPException, xmlrpc.client.ProtocolError, xmlrpc.client.ResponseError, SyntaxError, ValueError):
            raise SourceError('unreachable') from None      # tanpa rinciannya: alamat lengkap bisa ikut tercatat

    def connect(self):
        self.version = str((self._send('common', 'version') or {}).get('server_version') or '')
        if not self.version.startswith('15.'):
            raise SourceError('version', self.version[:20])
        try:
            self.uid = self._send('common', 'authenticate', self.database, self.login, self._key, {})
        except SourceError as error:
            raise SourceError('login' if error.code == 'refused' else error.code) from None
        if not self.uid:
            raise SourceError('login')
        return self

    def call(self, model, method, *args, **kwargs):
        if method not in READ_ONLY:
            raise SourceError('refused', method)
        if not self.uid:
            self.connect()
        if self.pause:
            time.sleep(self.pause)
        return self._send('object', 'execute_kw', self.database, self.uid, self._key, model, method, list(args), kwargs)

    # ------------------------------------------------------------------ jalan pintas
    def names(self, model):
        """Isian yang ada di sana. Model yang tidak terpasang: himpunan kosong."""
        if model not in self._fields:
            try:
                found = self.call(model, 'fields_get', [], attributes=['type'])
            except SourceError as error:
                if error.code != 'refused':
                    raise
                found = {}
            self._fields[model] = set(found)
        return self._fields[model]

    def rows(self, model, domain, fields, **kwargs):
        known = self.names(model)
        return self.call(model, 'search_read', list(domain), fields=[name for name in fields if name in known], context=ACTIVE, **kwargs) if known else []

    def count(self, model, domain=()):
        return self.call(model, 'search_count', list(domain), context=ACTIVE) if self.names(model) else 0

    def tally(self, model, domain, field):
        """{id: jumlah} menurut satu isian."""
        if field not in self.names(model):
            return {}
        rows = self.call(model, 'read_group', list(domain), [field], [field], lazy=False, context=ACTIVE)
        return {(row[field][0] if isinstance(row[field], (list, tuple)) else row[field]): row['__count'] for row in rows if row[field]}
