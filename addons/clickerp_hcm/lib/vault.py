"""Sandi data pribadi. Tidak mengenal ORM, supaya bisa diuji dan dipakai skrip pemulihan.

Bentuk simpan: hcm1:<versi kunci>:<base64(nonce + sandi)>. Versi kunci ikut disimpan, jadi kunci lama tetap bisa membaca selama rotasi.
Kunci: HCM_ENCRYPTION_KEY="v2:BASE64,v1:BASE64". Yang pertama dipakai menulis, sisanya hanya membaca. Setiap kunci 32 byte.
"""
import base64
import binascii
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENV = 'HCM_ENCRYPTION_KEY'
PREFIX = 'hcm1:'
TOKEN = re.compile(r'^hcm1:([A-Za-z0-9_-]{1,16}):([A-Za-z0-9+/=]{38,})$')
DOT = '•'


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
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,16}', version) or version in keys:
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


def load_keys():
    return parse_keys(os.environ.get(ENV))


def is_token(value):
    return isinstance(value, str) and value.startswith(PREFIX) and bool(TOKEN.match(value))


def key_version(token):
    match = TOKEN.match(token or '')
    return match and match.group(1)


def encrypt(plain, purpose, keys=None):
    keys = keys or load_keys()
    version = next(iter(keys))
    nonce = os.urandom(12)
    sealed = AESGCM(keys[version]).encrypt(nonce, plain.encode(), purpose.encode())
    return f'{PREFIX}{version}:{base64.b64encode(nonce + sealed).decode()}'


def decrypt(token, purpose, keys=None):
    match = TOKEN.match(token or '')
    if not match:
        raise VaultError('unreadable')
    keys = keys or load_keys()
    if match.group(1) not in keys:
        raise VaultError('unknown_key', match.group(1))
    try:
        blob = base64.b64decode(match.group(2), validate=True)
        return AESGCM(keys[match.group(1)]).decrypt(blob[:12], blob[12:], purpose.encode()).decode()
    except (InvalidTag, binascii.Error, ValueError):
        raise VaultError('unreadable') from None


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
