"""Keamanan murni Python (tanpa ORM): sentinel tulis internal, tanda tangan, dan penjaga alamat."""
import base64
import hashlib
import hmac
import ipaddress
import json
import re
import socket
from urllib.parse import urlsplit

# Objek unik di memori: konteks dari RPC/AI berupa JSON sehingga tidak dapat memalsukannya.
INTERNAL = object()
REPLAY_WINDOW = 300   # detik
_SIGNATURE = re.compile(r'^t=(\d{9,12}),v1=([0-9a-f]{64})$')


def internal(records):
    return records.with_context(wa_internal=INTERNAL)


def is_internal(env):
    return env.context.get('wa_internal') is INTERNAL


def sha256_hex(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


# ------------------------------------------------------------------ pernyataan identitas (ClickERP → OmniCRM)
def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def sign_assertion(claims, secret):
    """Token ringkas HS256 (bentuk JWT). Berisi siapa yang bertindak; OmniCRM memeriksa tanda tangannya."""
    head = _b64(json.dumps({'alg': 'HS256', 'typ': 'JWT'}, separators=(',', ':')).encode())
    body = _b64(json.dumps(claims, separators=(',', ':'), sort_keys=True).encode())
    mac = hmac.new(secret.encode(), f'{head}.{body}'.encode(), hashlib.sha256).digest()
    return f'{head}.{body}.{_b64(mac)}'


# ------------------------------------------------------------------ webhook (OmniCRM → ClickERP)
def webhook_signature(raw_body, secret, timestamp):
    mac = hmac.new(secret.encode(), str(int(timestamp)).encode() + b'.' + raw_body, hashlib.sha256).hexdigest()
    return f't={int(timestamp)},v1={mac}'


def verify_webhook(raw_body, header, secret, now):
    """→ '' bila sah, atau kode penolakan. Badan mentah yang diperiksa, bukan JSON yang sudah diurai."""
    if not secret:
        return 'secret_missing'
    match = _SIGNATURE.match((header or '').strip())
    if not match:
        return 'signature_malformed'
    timestamp = int(match.group(1))
    if not hmac.compare_digest(webhook_signature(raw_body, secret, timestamp), header.strip()):
        return 'signature_invalid'
    if abs(now - timestamp) > REPLAY_WINDOW:
        return 'timestamp_expired'
    return ''


# ------------------------------------------------------------------ penjaga SSRF
def check_base_url(url, private_hosts=(), resolve=True):
    """→ '' bila alamat boleh dipanggil, atau alasan penolakannya.

    Bawaan hanya HTTPS ke alamat publik. Host internal (dan HTTP) hanya untuk nama yang disebut eksplisit di `private_hosts`."""
    parts = urlsplit(url or '')
    host = (parts.hostname or '').lower()
    if not host or parts.scheme not in ('http', 'https'):
        return 'Alamat harus lengkap, diawali https://.'
    if parts.username or parts.password or parts.query or parts.fragment:
        return 'Alamat tidak boleh memuat nama pengguna, kata sandi, atau parameter.'
    if host in {h.strip().lower() for h in private_hosts if h.strip()}:
        return ''
    if parts.scheme != 'https':
        return 'Alamat harus memakai HTTPS.'
    if not resolve:
        return ''
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, parts.port or 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        return 'Nama host tidak ditemukan.'
    if any(not ipaddress.ip_address(a.split('%')[0]).is_global for a in addresses):
        return 'Alamat mengarah ke jaringan internal.'
    return ''
