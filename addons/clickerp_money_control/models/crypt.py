"""Kunci untuk nomor rekening, berkas identitas, dan kode verifikasi. Berbeda dari kunci data karyawan, dan tidak pernah disimpan di database."""
from odoo.addons.clickerp_vault.lib.cipher import Cipher

box = Cipher('MONEY_ENCRYPTION_KEY', 'uang1:')


def prints(text, purpose):
    """Sidik `text` menurut semua kunci yang masih terpasang, supaya perbandingan tetap jalan setelah kuncinya diganti."""
    return [box.fingerprint(text, purpose, {version: key}) for version, key in box.load_keys().items()]
