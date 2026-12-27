from odoo import api, fields, models
from odoo.exceptions import ValidationError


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
    clickerp_barcode_contact_id = fields.Many2one(
        'res.users', 'Penerima Kode Tak Dikenal', domain=[('share', '=', False)],
        help='Mendapat tugas saat petugas gudang meminta kode didaftarkan. Bila kosong, tugasnya ke pengguna pertama yang boleh mengubah produk.')

    @api.constrains('clickerp_barcode_contact_id')
    def _check_clickerp_barcode_contact(self):
        for company in self:
            user = company.clickerp_barcode_contact_id
            if user and not user.has_group('product.group_product_manager'):
                raise ValidationError(self.env._('%s belum boleh mengubah produk, jadi tidak bisa mendaftarkan barcode. Pilih pengguna lain.', user.name))
