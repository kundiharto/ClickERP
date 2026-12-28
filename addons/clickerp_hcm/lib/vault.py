"""Sandi data pribadi karyawan. Mesinnya di `clickerp_vault`; di sini hanya nama kunci dan awalannya.

Bentuk simpan: hcm1:<versi kunci>:<base64(nonce + sandi)>.
Kunci: HCM_ENCRYPTION_KEY="v2:BASE64,v1:BASE64". Yang pertama dipakai menulis, sisanya hanya membaca. Setiap kunci 32 byte.
"""
from odoo.addons.clickerp_vault.lib.cipher import DOT, Cipher, VaultError, mask, parse_keys  # noqa: F401  dipakai lewat modul ini

ENV = 'HCM_ENCRYPTION_KEY'
PREFIX = 'hcm1:'
_cipher = Cipher(ENV, PREFIX)

load_keys, is_token, key_version, encrypt, decrypt = _cipher.load_keys, _cipher.is_token, _cipher.key_version, _cipher.encrypt, _cipher.decrypt
