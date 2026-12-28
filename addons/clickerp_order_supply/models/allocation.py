"""Layar Alokasi bawaan: diatur Pembelian, dilihat Gudang dan Direktur, tertutup bagi sales.

Perannya diperiksa dulu, lalu kaitannya ditulis sebagai sistem. Tidak ada peran yang mendapat hak ubah tambahan atas PO, pesanan, atau stok."""
from odoo import api, models
from odoo.exceptions import AccessError

BUYER, STOCK = 'purchase.group_purchase_user', 'stock.group_stock_user'


class StockAllocationReport(models.AbstractModel):
    _inherit = 'stock.allocation.report'

    def _supply_check(self, moves, sources, write=False):
        """Kembalikan laporan ini sebagai sistem bila pengguna berhak. Barang yang bukan dari PO tetap mengikuti hak bawaannya."""
        if self.env.su or not sources.sudo().purchase_line_id:
            return self
        user, companies = self.env.user, moves.sudo().company_id
        if write:
            allowed = user.has_group(BUYER) or user.has_group(STOCK) and all(companies.mapped('supply_stock_allocates'))
        else:
            allowed = any(user.has_group(group) for group in (BUYER, STOCK, 'clickerp_roles.role_director'))
        if not allowed:
            raise AccessError(self.env._('Alokasi barang ke pesanan diatur oleh Pembelian.'))
        if companies - self.env.companies:
            raise AccessError(self.env._('Barang ini milik perusahaan lain. Pilih perusahaannya dulu di kanan atas.'))
        return self.sudo()

    @api.model
    def get_report_data(self, data):
        context = data.get('context') or {}
        model, ids = context.get('active_model'), context.get('active_ids') or []
        moves = self.env[model].sudo().browse(ids).exists().move_ids if model in ('stock.picking', 'stock.picking.batch') else self.env['stock.move']
        return super(StockAllocationReport, self._supply_check(moves, moves)).get_report_data(data)

    @api.model
    def action_assign(self, src_move_ids, out_move_ids, quantity):
        sources, moves = self.env['stock.move'].browse(src_move_ids), self.env['stock.move'].browse(out_move_ids)
        out = super(StockAllocationReport, self._supply_check(sources | moves, sources, write=True)).action_assign(src_move_ids, out_move_ids, quantity)
        self._supply_changed(moves.sudo().exists().sale_line_id.order_id)
        return out

    @api.model
    def action_unassign(self, src_move_ids, out_move_ids, quantity):
        sources, moves = self.env['stock.move'].browse(src_move_ids), self.env['stock.move'].browse(out_move_ids)
        report, orders = self._supply_check(sources | moves, sources, write=True), moves.sudo().sale_line_id.order_id
        ours = orders and all(source.purchase_line_id and source.state != 'done' for source in sources.sudo())
        if not ours:
            out = super(StockAllocationReport, report).action_unassign(src_move_ids, out_move_ids, quantity)
        else:        # pelepasan bawaan mengubah jumlah kiriman bila barangnya sudah datang sebagian
            links, lines = moves.sudo()._supply_links(), moves.sudo().sale_line_id
            freed = sum(part[1] for move in moves.sudo() for part in links.get(move, []) if part[3]._name == 'stock.move' and part[3] in sources)
            pickings = moves.sudo().picking_id
            self.env['clickerp.supply.link']._unlink(moves, sources.sudo().purchase_line_id)
            left = lines.move_ids.filtered(lambda m: m.picking_id in pickings and m.product_id == sources.sudo().product_id and m.state not in ('done', 'cancel') and not m.move_orig_ids)
            out = {'freed_quantity': freed, 'in_moves': sources.ids, 'out_moves': [report._get_out_move_values(move) for move in left]}
        self._supply_changed(orders)
        return out

    def _supply_changed(self, orders):
        """Dari layar Alokasi, sales langsung melihat hasilnya. Layanan kaitan menyinkronkannya sendiri di akhir."""
        if not self.env.su:
            orders._sync_ready_date()

    def _allocate_moves(self, in_move, out_move):
        """Membatalkan PO atau penerimaannya tidak boleh ikut membatalkan pengiriman ke pelanggan, dan nomor PO tidak dibagikan ke pesanannya."""
        order = out_move.sale_line_id.order_id
        ours = in_move.purchase_line_id and order
        own = order.stock_reference_ids
        out = super()._allocate_moves(in_move, out_move)
        if ours:
            order._remove_reference(order.stock_reference_ids - own)
        in_move.propagate_cancel = False
        in_move.purchase_line_id.propagate_cancel = False
        return out
