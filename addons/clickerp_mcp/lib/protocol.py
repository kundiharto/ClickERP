"""Pembacaan pesan MCP (JSON-RPC di atas HTTP), tanpa ketergantungan ke ERP agar mudah diuji.
Mendukung revisi 2026-07-28 (tanpa sesi) dan revisi lama yang diawali `initialize`."""
import base64
import binascii
import json

MODERN = '2026-07-28'
LEGACY = ('2025-11-25', '2025-06-18', '2025-03-26')
SUPPORTED = (MODERN, *LEGACY)
META = 'io.modelcontextprotocol/'

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
HEADER_MISMATCH, UNSUPPORTED_VERSION, RATE_LIMITED = -32020, -32022, -32000
NAMED_METHODS = {'tools/call': 'name', 'prompts/get': 'name', 'resources/read': 'uri'}


class McpError(Exception):
    def __init__(self, status, code, message, data=None, request_id=None):
        super().__init__(message)
        self.status, self.code, self.message, self.data, self.request_id = status, code, message, data, request_id

    def body(self):
        error = {'code': self.code, 'message': self.message}
        if self.data is not None:
            error['data'] = self.data
        return {'jsonrpc': '2.0', 'id': self.request_id, 'error': error}


class Message:
    """Satu permintaan atau pemberitahuan yang bentuknya sudah sah."""
    __slots__ = ('client', 'id', 'is_notification', 'method', 'modern', 'params')

    def __init__(self, request_id, method, params, is_notification, modern, client):
        self.id, self.method, self.params, self.is_notification, self.modern, self.client = request_id, method, params, is_notification, modern, client


def _header_value(value):
    """Nilai header non-ASCII dikirim sebagai =?base64?...?=."""
    value = (value or '').strip()
    if value.startswith('=?base64?') and value.endswith('?='):
        try:
            return base64.b64decode(value[9:-2], validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            return None
    return value


def _reject_constant(name):
    raise ValueError(name)


def parse(raw, headers):
    """bytes + header (objek dengan .get) → Message, atau melempar McpError."""
    try:
        data = json.loads(raw.decode('utf-8'), parse_constant=_reject_constant)
    except (ValueError, RecursionError) as exc:
        raise McpError(400, PARSE_ERROR, 'Isi permintaan bukan JSON yang sah.') from exc
    if not isinstance(data, dict):
        raise McpError(400, INVALID_REQUEST, 'Kirim satu pesan JSON-RPC per permintaan.')
    has_id, request_id = 'id' in data, data.get('id')
    if has_id and (isinstance(request_id, bool) or not isinstance(request_id, (str, int))):
        raise McpError(400, INVALID_REQUEST, 'id harus berupa teks atau bilangan bulat.')
    method, params = data.get('method'), data.get('params')
    if data.get('jsonrpc') != '2.0' or not isinstance(method, str) or not method:
        raise McpError(400, INVALID_REQUEST, 'Pesan JSON-RPC 2.0 tidak sah.', request_id=request_id)
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise McpError(400, INVALID_PARAMS, 'params harus berupa objek.', request_id=request_id)
    meta = params.get('_meta')
    meta = meta if isinstance(meta, dict) else {}
    header_version = (headers.get('MCP-Protocol-Version') or '').strip()
    meta_version = meta.get(META + 'protocolVersion')
    client = meta.get(META + 'clientInfo')
    client = client if isinstance(client, dict) else {}

    def fail(code, message, extra=None):
        raise McpError(400, code, message, extra, request_id)

    if method == 'initialize':
        return Message(request_id, method, params, not has_id, False, params.get('clientInfo') if isinstance(params.get('clientInfo'), dict) else {})
    version = meta_version if meta_version is not None else header_version
    if version and version not in SUPPORTED:
        fail(UNSUPPORTED_VERSION, 'Unsupported protocol version', {'supported': list(SUPPORTED), 'requested': str(version)[:40]})
    if version != MODERN:
        return Message(request_id, method, params, not has_id, False, client)
    # ---- revisi tanpa sesi: header harus cocok dengan isi
    if header_version != MODERN:
        fail(HEADER_MISMATCH, 'Header mismatch: MCP-Protocol-Version tidak cocok dengan isi permintaan.')
    if _header_value(headers.get('Mcp-Method')) != method:
        fail(HEADER_MISMATCH, 'Header mismatch: Mcp-Method tidak cocok dengan isi permintaan.')
    if method in NAMED_METHODS and _header_value(headers.get('Mcp-Name')) != params.get(NAMED_METHODS[method]):
        fail(HEADER_MISMATCH, 'Header mismatch: Mcp-Name tidak cocok dengan isi permintaan.')
    if has_id and (meta_version is None or not isinstance(meta.get(META + 'clientCapabilities'), dict)):
        fail(INVALID_PARAMS, '_meta wajib memuat protocolVersion dan clientCapabilities.')
    return Message(request_id, method, params, not has_id, True, client)


def negotiate(requested):
    """Versi untuk jawaban `initialize` (hanya revisi lama yang memakai jabat tangan)."""
    return requested if requested in LEGACY else LEGACY[0]
