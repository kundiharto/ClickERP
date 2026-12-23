"""Mengambil dokumen identitas aplikasi (client_id berupa alamat https). Alamatnya berasal dari luar, jadi server tidak boleh bisa
disuruh membuka jaringan internal: hanya HTTPS port 443, alamat IP publik, tanpa pengalihan, sambungan dipatok ke IP yang sudah diperiksa."""
import http.client
import ipaddress
import json
import socket
import ssl
import threading
from urllib.parse import urlsplit

MAX_BYTES = 10_000
TIMEOUT = 5


def is_public_address(text):
    try:
        address = ipaddress.ip_address(text.split('%')[0])
    except ValueError:
        return False
    if address.version == 6:
        inner = address.ipv4_mapped or address.sixtofour
        if inner:
            return is_public_address(str(inner))
        if address.teredo or address in ipaddress.ip_network('64:ff9b::/96') or address in ipaddress.ip_network('64:ff9b:1::/48'):
            return False
    return address.is_global and not (address.is_multicast or address.is_reserved or address.is_unspecified)


def is_document_url(url):
    """True bila client_id berbentuk alamat dokumen identitas yang sah."""
    if not isinstance(url, str) or len(url) > 500 or any(c.isspace() or ord(c) < 33 for c in url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return bool(parts.scheme == 'https' and parts.hostname and port in (None, 443) and parts.path not in ('', '/') and not parts.fragment
                and not parts.username and not parts.password and not {'.', '..'} & set(parts.path.split('/')))


class _PinnedConnection(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host, 443, timeout=TIMEOUT)
        self._address = address
        self.raw = None

    def abort(self):
        """Putuskan dari luar bila waktu total habis: batas per operasi saja bisa diakali dengan mengirim satu bita tiap beberapa detik."""
        for sock in (self.sock, self.raw):
            try:
                sock and sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def connect(self):
        sock = self.raw = socket.create_connection((self._address, 443), TIMEOUT)
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host, do_handshake_on_connect=False)
        self.sock.do_handshake()


def _read(url):
    parts = urlsplit(url)
    addresses = [info[4][0] for info in socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)]
    if not addresses or not all(is_public_address(a) for a in addresses):
        raise ValueError('Alamat aplikasi mengarah ke jaringan internal.')
    connection = _PinnedConnection(parts.hostname, addresses[0])
    timer = threading.Timer(2 * TIMEOUT, connection.abort)
    timer.daemon = True
    timer.start()
    try:
        connection.request('GET', parts.path + ('?' + parts.query if parts.query else ''), headers={'Accept': 'application/json', 'User-Agent': 'ClickERP-MCP/1.0'})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Dokumen identitas aplikasi tidak dapat dibuka.')
        body = b''
        while chunk := response.read1(4096):
            body += chunk
            if len(body) > MAX_BYTES:
                raise ValueError('Dokumen identitas aplikasi terlalu besar.')
        return body
    finally:
        timer.cancel()
        connection.close()


def fetch_document(url):
    """→ {'client_name', 'redirect_uris'} yang sudah diperiksa. Melempar ValueError dengan pesan awam."""
    if not is_document_url(url):
        raise ValueError('Alamat identitas aplikasi tidak sah.')
    try:
        data = json.loads(_read(url))
    except (OSError, http.client.HTTPException, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('Dokumen identitas aplikasi tidak dapat dibaca.') from exc
    uris = data.get('redirect_uris') if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get('client_id') != url or not isinstance(data.get('client_name'), str) or not data['client_name'].strip()
            or not isinstance(uris, list) or not 1 <= len(uris) <= 20 or not all(isinstance(u, str) for u in uris)):
        raise ValueError('Dokumen identitas aplikasi tidak lengkap atau tidak cocok dengan alamatnya.')
    if data.get('token_endpoint_auth_method', 'none') != 'none':
        raise ValueError('Aplikasi ini meminta cara masuk yang tidak didukung.')
    return {'client_name': data['client_name'].strip()[:80], 'redirect_uris': uris}
