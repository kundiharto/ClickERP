"""Hitungan stok diterapkan manajer gudang (Administrator Inventaris), di layar mana pun hitungannya diisi.

Aturan ini sama dengan tombol Terapkan di layar Barcode. Staf tetap bebas mengisi dan memperbaiki hitungan."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

SYSTEM = object()   # hanya bisa dipegang kode; konteks dari luar berupa JSON
COUNTER = ('counted_by_id', 'counted_at')


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    counted_by_id = fields.Many2one('res.users', 'Dihitung Oleh', readonly=True, copy=False, index='btree_not_null', ondelete='set null')
    counted_at = fields.Datetime('Dihitung Pada', readonly=True, copy=False)

    def _note_counter(self):
        """Catat siapa yang menghitung. Dipanggil dari layar pindai dan saat kolom Dihitung diisi."""
        super(StockQuant, self.sudo()).write({'counted_by_id': self.env.uid, 'counted_at': fields.Datetime.now()})

    @api.model_create_multi
    def create(self, vals_list):
        quants = super().create([{k: v for k, v in vals.items() if k not in COUNTER} for vals in vals_list])
        counted = quants.filtered('inventory_quantity_set')
        if counted and self._is_inventory_mode():
            counted._note_counter()
        return quants

    def write(self, vals):
        vals = {k: v for k, v in vals.items() if k not in COUNTER}      # hanya dicatat sistem
        # Saat diterapkan, tandanya ditulis ulang walau sudah menyala; itu bukan hitungan baru.
        counted = self if 'inventory_quantity' in vals else self.filtered(lambda q: not q.inventory_quantity_set) if vals.get('inventory_quantity_set') else self.browse()
        result = super().write(vals)
        if vals.get('inventory_quantity_set') is False:
            super(StockQuant, self.sudo()).write(dict.fromkeys(COUNTER, False))
        elif counted and self._is_inventory_mode():
            counted.filtered('inventory_quantity_set')._note_counter()
        return result

    def _get_inventory_move_values(self, qty, location_id, location_dest_id, package_id=False, package_dest_id=False):
        values = super()._get_inventory_move_values(qty, location_id, location_dest_id, package_id, package_dest_id)
        return {**values, 'counted_by_id': self.counted_by_id.id}

    def _not_mine(self):
        """Hitungan rekan. Manajer gudang boleh membuang semuanya."""
        if self.env.su or any(self.env.user.has_group(g) for g in ('stock.group_stock_manager', 'clickerp_barcode.group_barcode_manager')):
            return self.browse()
        return self.filtered(lambda q: q.inventory_quantity_set and q.counted_by_id and q.counted_by_id != self.env.user)

    def action_clear_inventory_quantity(self):
        others = self._not_mine()
        if others and self.env.context.get('count_apply') is not SYSTEM:
            raise UserError(self.env._('Hitungan ini diisi %s, jadi hanya bisa dihapus olehnya atau manajer gudang.', ', '.join(others.counted_by_id.mapped('name'))))
        return super().action_clear_inventory_quantity()

    def action_count_waiting(self):
        """Keterangan di baris yang sudah dihitung, untuk staf yang tidak melihat tombol Terapkan."""
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info', 'title': self.env._('Hitungan tersimpan'),
            'message': self.env._('Jumlah stok berubah setelah hitungan ini diterapkan manajer gudang. Sampai saat itu Anda masih bisa memperbaikinya.')}}

    def _check_count_apply(self):
        if self.env.su or self.env.context.get('count_apply') is SYSTEM or self.env.user.has_group('stock.group_stock_manager'):
            return
        raise guide_error(self.env, self.env._('Jumlah stok hanya berubah setelah hitungannya diterapkan manajer gudang. '
                                   'Isi hitungan Anda di kolom Dihitung pada Inventaris ▸ Operasi ▸ Inventaris Fisik, atau di Barcode, lalu kabari manajer.'),
                          'stock.action_view_inventory_tree', self.env._('Buka Inventaris Fisik'), operation='read')

    def action_apply_inventory(self, date=None):
        self._check_count_apply()
        return super().action_apply_inventory(date)

    def _apply_inventory(self, date=None):
        # Formulir produk ikut mengirim stoknya walau tidak diubah; tanpa selisih tidak ada yang diterapkan.
        if not self.env.context.get('from_inverse_qty') or any(not q.uom_id.is_zero(q.inventory_diff_quantity) for q in self):
            self._check_count_apply()
        return super(StockQuant, self.with_context(count_apply=SYSTEM))._apply_inventory(date)      # hitungannya dikosongkan setelah diterapkan

    @api.model
    def _get_quants_action(self, extend=False):
        # Di laporan stok, angka yang diketik langsung diterapkan. Yang tidak berhak melihatnya sebagai daftar baca saja.
        if not self.env.user.has_group('stock.group_stock_manager'):
            self = self.with_context(inventory_mode=False)
        return super()._get_quants_action(extend=extend)


class StockMove(models.Model):
    _inherit = 'stock.move'

    counted_by_id = fields.Many2one('res.users', 'Dihitung Oleh', readonly=True, copy=False, ondelete='set null',
                                    help='Petugas yang mengisi hitungannya. Yang menerapkan tercatat sebagai pembuat pergerakan ini.')


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    counted_by_id = fields.Many2one(related='move_id.counted_by_id', string='Dihitung Oleh')


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _reset_inventory(self):
        """Menyalakan pelacakan stok menyamakan catatan dengan riwayatnya; itu bukan hasil hitungan."""
        return super(ProductTemplate, self.with_context(count_apply=SYSTEM))._reset_inventory()
