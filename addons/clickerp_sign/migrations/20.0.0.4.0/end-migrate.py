from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Hasil tanda tangan lama di Kotak Masuk terbaca semua akun internal. Kini ikut izin data asalnya, kecuali foldernya dulu dipilih pengirim.
    Dijalankan paling akhir karena folder kontrak kerja ditentukan modul lain."""
    if version:
        api.Environment(cr, SUPERUSER_ID, {})['clickerp.sign.request']._close_open_results()
