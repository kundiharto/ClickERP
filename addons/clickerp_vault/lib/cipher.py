"""Sandi data pribadi. Tidak mengenal ORM, supaya bisa diuji dan dipakai skrip pemulihan.

Setiap modul membuat `Cipher(nama variabel lingkungan, awalan)` sendiri, jadi kunci satu bidang tidak membuka data bidang lain.
Bentuk simpan teks: <awalan><versi kunci>:<base64(nonce + sandi)>. Versi kunci ikut disimpan, jadi kunci lama tetap bisa membaca selama rotasi.
Bentuk simpan berkas sama, tetapi tanpa base64: <awalan><versi kunci>:<nonce + sandi>.
Kunci: NAMA="v2:BASE64,v1:BASE64". Yang pertama dipakai menulis, sisanya hanya membaca. Setiap kunci 32 byte.
"""
import base64
import binascii
import hashlib
import hmac
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DOT = '•'
VERSION = r'[A-Za-z0-9_-]{1,16}'


class VaultError(Exception):
    """code: missing | malformed | unknown_key | unreadable"""

    def __init__(self, code, detail=''):
        super().__init__(f'{code} {detail}'.strip())
        self.code = code
        self.detail = detail


def parse_keys(text):
    keys = {}
    for part in filter(None, (p.strip() for p in (text or '').split(','))):
        version, sep, encoded = part.partition(':')
        if not sep:
            version, encoded = 'v1', part
        if not re.fullmatch(VERSION, version) or version in keys:
            raise VaultError('malformed', version[:16])
        try:
            key = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            raise VaultError('malformed', version) from None
        if len(key) != 32:
            raise VaultError('malformed', version)
        keys[version] = key
    if not keys:
        raise VaultError('missing')
    return keys


def mask(plain, kind='tail'):
    """Samaran yang cukup untuk mengenali, tidak cukup untuk menyalin."""
    if not plain:
        return plain
    if kind == 'email' and '@' in plain:
        return f"{DOT * 4}@{plain.rsplit('@', 1)[1]}"
    if kind == 'initial':
        return f'{plain[0]}{DOT * 4}'
    if kind == 'tail' and len(plain) >= 8:
        return f'{DOT * 4}{plain[-4:]}'
    return DOT * 4


class Cipher:

    def __init__(self, env, prefix):
        self.env, self.prefix = env, prefix
        self.token = re.compile(rf'^{re.escape(prefix)}({VERSION}):([A-Za-z0-9+/=]{{38,}})$')
        self.head = re.compile(rb'^' + re.escape(prefix).encode() + rb'(' + VERSION.encode() + rb'):', re.S)

    def load_keys(self):
        return parse_keys(os.environ.get(self.env))

    def ready(self):
        try:
            return bool(self.load_keys())
        except VaultError:
            return False

    def is_token(self, value):
        return isinstance(value, str) and value.startswith(self.prefix) and bool(self.token.match(value))

    def key_version(self, token):
        match = self.token.match(token or '')
        return match and match.group(1)

    def _open(self, version, blob, purpose, keys):
        keys = keys or self.load_keys()
        if version not in keys:
            raise VaultError('unknown_key', version)
        try:
            return AESGCM(keys[version]).decrypt(blob[:12], blob[12:], purpose.encode())
        except (InvalidTag, ValueError):
            raise VaultError('unreadable') from None

    def _seal(self, plain, purpose, keys):
        keys = keys or self.load_keys()
        version, nonce = next(iter(keys)), os.urandom(12)
        return version, nonce + AESGCM(keys[version]).encrypt(nonce, plain, purpose.encode())

    # ------------------------------------------------------------------ teks
    def encrypt(self, plain, purpose, keys=None):
        version, blob = self._seal(plain.encode(), purpose, keys)
        return f'{self.prefix}{version}:{base64.b64encode(blob).decode()}'

    def decrypt(self, token, purpose, keys=None):
        match = self.token.match(token or '')
        if not match:
            raise VaultError('unreadable')
        try:
            blob = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            raise VaultError('unreadable') from None
        try:
            return self._open(match.group(1), blob, purpose, keys).decode()
        except UnicodeDecodeError:
            raise VaultError('unreadable') from None

    # ------------------------------------------------------------------ berkas
    def encrypt_bytes(self, content, purpose, keys=None):
        version, blob = self._seal(content, purpose, keys)
        return f'{self.prefix}{version}:'.encode() + blob

    def decrypt_bytes(self, content, purpose, keys=None):
        match = self.head.match(content or b'')
        if not match:
            raise VaultError('unreadable')
        return self._open(match.group(1).decode(), content[match.end():], purpose, keys)

    # ------------------------------------------------------------------ sidik berkunci
    def fingerprint(self, text, purpose, keys=None):
        """Sidik yang hanya bisa dihitung pemegang kunci, untuk membandingkan nilai pendek (kode, nomor rekening) tanpa menyimpannya.
        Berbeda dari hash biasa, isinya tidak bisa ditebak dengan mencoba semua kemungkinan bila databasenya bocor."""
        keys = keys or self.load_keys()
        derived = hmac.new(next(iter(keys.values())), f'fingerprint:{purpose}'.encode(), hashlib.sha256).digest()
        return hmac.new(derived, text.encode(), hashlib.sha256).hexdigest()
