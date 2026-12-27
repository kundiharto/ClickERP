"""Hitungan stok diterapkan manajer gudang (Administrator Inventaris), di layar mana pun hitungannya diisi.

Aturan ini sama dengan tombol Terapkan di layar Barcode. Staf tetap bebas mengisi dan memperbaiki hitungan."""
from odoo import api, models
from odoo.exceptions import UserError

SYSTEM = object()   # hanya bisa dipegang kode; konteks dari luar berupa JSON


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def action_count_waiting(self):
        """Keterangan di baris yang sudah dihitung, untuk staf yang tidak melihat tombol Terapkan."""
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info', 'title': self.env._('Hitungan tersimpan'),
            'message': self.env._('Jumlah stok berubah setelah hitungan ini diterapkan manajer gudang. Sampai saat itu Anda masih bisa memperbaikinya.')}}

    def _check_count_apply(self):
        if self.env.su or self.env.context.get('count_apply') is SYSTEM or self.env.user.has_group('stock.group_stock_manager'):
            return
        raise UserError(self.env._('Jumlah stok hanya berubah setelah hitungannya diterapkan manajer gudang. '
                                   'Isi hitungan Anda di kolom Dihitung pada Inventaris Fisik atau di Barcode, lalu kabari manajer.'))

    def action_apply_inventory(self, date=None):
        self._check_count_apply()
        return super().action_apply_inventory(date)

    def _apply_inventory(self, date=None):
        # Formulir produk ikut mengirim stoknya walau tidak diubah; tanpa selisih tidak ada yang diterapkan.
        if not self.env.context.get('from_inverse_qty') or any(not q.uom_id.is_zero(q.inventory_diff_quantity) for q in self):
            self._check_count_apply()
        return super()._apply_inventory(date)

    @api.model
    def _get_quants_action(self, extend=False):
        # Di laporan stok, angka yang diketik langsung diterapkan. Yang tidak berhak melihatnya sebagai daftar baca saja.
        if not self.env.user.has_group('stock.group_stock_manager'):
            self = self.with_context(inventory_mode=False)
        return super()._get_quants_action(extend=extend)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _reset_inventory(self):
        """Menyalakan pelacakan stok menyamakan catatan dengan riwayatnya; itu bukan hasil hitungan."""
        return super(ProductTemplate, self.with_context(count_apply=SYSTEM))._reset_inventory()
