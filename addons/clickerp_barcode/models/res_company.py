from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_barcode_gs1 = fields.Boolean(
        'Urai GS1-128 saat memindai', default=False,
        help='Bila aktif, kode yang mengandung pengenal aplikasi GS1 (01 GTIN, 10 lot, 17 kedaluwarsa, 21 serial, 37 jumlah, 310x berat) '
             'diuraikan menjadi produk + lot/serial + jumlah.')
    clickerp_barcode_sound = fields.Boolean('Bunyi umpan balik', default=True)
    clickerp_barcode_manual = fields.Boolean(
        'Izinkan masukan manual', default=True,
        help='Bila nonaktif, antarmuka hanya menerima hasil pindaian (kolom ketik manual disembunyikan).')
    clickerp_barcode_overscan = fields.Boolean(
        'Izinkan pindai melebihi permintaan', default=True,
        help='Bila nonaktif, memindai melebihi jumlah permintaan ditolak.')
