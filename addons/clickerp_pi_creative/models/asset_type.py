"""Jenis aset kreatif sebagai data (Admin Produk/Tata Kelola menambah sendiri)."""
from odoo import fields, models


class AssetType(models.Model):
    _name = 'pi.asset.type'
    _description = 'Jenis Aset Kreatif'
    _order = 'sequence, name'

    name = fields.Char('Nama Jenis', required=True)
    code = fields.Char('Kode', help='Mis. photo, brochure. Dipakai untuk pengelompokan; tidak tampil ke pelanggan.')
    sequence = fields.Integer('Urutan', default=10)
    spec_sensitive = fields.Boolean(
        'Memuat Informasi Teknis', default=True,
        help='Centang bila isi aset menyebut spesifikasi (brosur, video penjelasan, copy). Aset jenis ini ditandai "kedaluwarsa" '
             'ketika spesifikasi produknya direvisi. Foto polos tidak perlu.')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)

