"""Cakupan sebuah koneksi. Dipakai bersama oleh koneksi, wizard sambung, dan izin yang diberikan lewat peramban."""
from odoo import fields, models

AREAS = [
    ('sales', 'Penjualan & pelanggan'),
    ('stock', 'Stok & pembelian'),
    ('finance', 'Keuangan'),
    ('product', 'Produk'),
    ('service', 'Layanan pelanggan'),
]
AREA_FIELDS = ['area_%s' % code for code, _label in AREAS]
SWITCH_FIELDS = ['allow_propose', 'show_cost', 'free_search']
SCOPE_FIELDS = AREA_FIELDS + SWITCH_FIELDS


class McpScope(models.AbstractModel):
    _name = 'clickerp.mcp.scope'
    _description = 'Cakupan Sambungan AI'

    area_sales = fields.Boolean('Penjualan & pelanggan', default=True, help='Ringkasan pelanggan dan penjualan.')
    area_stock = fields.Boolean('Stok & pembelian', help='Stok tersedia dan perkiraan kehabisan barang.')
    area_finance = fields.Boolean('Keuangan', help='Piutang, arus kas, dan laporan keuangan. Laporan laba rugi memuat laba perusahaan secara keseluruhan.')
    area_product = fields.Boolean('Produk', help='Pencarian, perbandingan, dan ide konten produk.')
    area_service = fields.Boolean('Layanan pelanggan', help='Tiket pelanggan yang masih terbuka.')
    allow_propose = fields.Boolean('Boleh mengusulkan perubahan',
                                   help='AI boleh menyiapkan usulan, misalnya draf penawaran. Data baru berubah setelah Anda menyetujuinya di ClickERP.')
    show_cost = fields.Boolean('Tampilkan modal & margin per produk',
                               help='Hanya berlaku bila Anda memang berhak melihat harga beli dan margin. Angka ini akan terkirim ke penyedia aplikasi AI.')
    free_search = fields.Boolean('Pencarian data bebas (tingkat lanjut)',
                                 help='AI boleh mencari di kontak, produk, penjualan, faktur, stok, proyek, dan tiket yang boleh Anda buka, di luar bidang yang dipilih. Data karyawan dan gaji tetap tertutup.')

    def _scope_vals(self):
        self.ensure_one()
        return {f: self[f] for f in SCOPE_FIELDS}

    def _areas(self):
        self.ensure_one()
        return {code for code, _label in AREAS if self['area_%s' % code]}

    def _scope_label(self):
        """Ringkasan cakupan dalam bahasa awam, untuk daftar dan pemberitahuan."""
        self.ensure_one()
        parts = [label for code, label in AREAS if self['area_%s' % code]]
        if self.free_search:
            parts.append('pencarian bebas')
        if self.show_cost:
            parts.append('modal & margin')
        return ', '.join(parts) + (' · baca + usulkan' if self.allow_propose else ' · hanya baca')
