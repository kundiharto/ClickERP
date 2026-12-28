"""Retur sebagian tanpa baris nol.

Retur bawaan memuat semua barang dokumen asalnya dengan jumlah nol, dan petugas mengisi yang kembali saja. Baris yang dibiarkan nol dibuang sendiri saat returnya
dikonfirmasi. Tanpa itu muncul jendela "Hapus baris / Simpan baris", dan pilihan yang keliru membuat penggantinya tidak bisa divalidasi."""
from odoo import models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _return_drop_empty(self):
        """Buang baris nol di draf retur. Retur yang semua barisnya nol tidak disentuh, karena belum ada yang diputuskan."""
        for picking in self.filtered(lambda p: p.return_id and p.state == 'draft'):
            empty = picking.move_ids.filtered(lambda m: m.state == 'draft' and m.uom_id.is_zero(m.product_uom_qty) and m.uom_id.is_zero(m.quantity))
            if empty and empty != picking.move_ids:
                picking._return_unlink(empty)
            elif empty and not self.env.context.get('skip_zero_demand_check'):
                raise UserError(self.env._('Belum ada barang yang kembali di retur ini. Isi jumlahnya di kolom Permintaan, atau klik “Kembalikan Semua” bila semuanya kembali.'))

    def _return_unlink(self, moves):
        # sudo: Staf Gudang boleh mengubah transfer, tetapi tidak boleh menghapus barisnya. Yang dihapus hanya baris draf berjumlah nol.
        self.check_access('write')
        moves.sudo().unlink()

    def action_confirm(self):
        self._return_drop_empty()
        return super().action_confirm()

    def button_validate(self):
        # Sebelum pemeriksaan mutu dibuat, supaya barang yang tidak kembali tidak ikut diperiksa.
        self._return_drop_empty()
        return super().button_validate()

    def _create_return(self):
        picking = super()._create_return()
        if not self.show_return:     # dari sebuah retur: penggantinya hanya memuat barang yang benar-benar kembali
            empty = picking.move_ids.filtered(lambda m: m.uom_id.is_zero(m.product_uom_qty))
            if empty and empty != picking.move_ids:
                picking._return_unlink(empty)
        return picking

    def action_exchange(self):
        self.ensure_one()
        if self.return_id and all(move.uom_id.is_zero(move.quantity) for move in self.move_ids if move.state != 'cancel'):
            raise UserError(self.env._('Belum ada barang yang kembali di %s, jadi belum ada yang perlu diganti. Isi jumlahnya dulu.', self.name))
        action = super().action_exchange()
        if action:
            action['name'] = self.env._('Pengganti')
        return action
