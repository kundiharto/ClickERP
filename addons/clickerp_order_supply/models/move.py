"""Dari mana tiap barang yang belum terkirim akan dipenuhi.

Sumbernya kaitan stok bawaan: jumlah yang disisihkan, penerimaan yang terkait, baris PO draf yang terkait, lalu perkiraan stok.
Satu penerimaan atau draf bisa melayani beberapa pesanan; pembagiannya mendahulukan jadwal kirim terdekat."""
from collections import defaultdict
from datetime import datetime

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError

DRAFT = ('draft', 'sent', 'to approve')
FIELDS = ('supply_open_qty', 'supply_stock_qty')


def plain(env, qty):
    """Jumlah ditulis penuh tanpa nol di belakang koma: 5, 2,5, atau 1234567."""
    point = env['res.lang']._get_data(code=env.lang).decimal_point or '.'
    return f'{round(qty, 2):.2f}'.rstrip('0').rstrip('.').replace('.', point)


class StockMove(models.Model):
    _inherit = 'stock.move'

    supply_open_qty = fields.Float('Belum Diproses', digits='Product Unit', readonly=True, copy=False, help='Jumlah yang belum punya stok, PO, maupun barang yang akan datang.')
    supply_stock_qty = fields.Float('Stok Sudah Ada', digits='Product Unit', readonly=True, copy=False, help='Masih menunggu PO, padahal stok lain sudah cukup untuk jumlah ini.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get(name) for vals in vals_list for name in FIELDS):
            raise AccessError(self.env._('Status pasokan dihitung sistem dari stok dan pembelian.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and any(name in vals for name in FIELDS):
            raise AccessError(self.env._('Status pasokan dihitung sistem dari stok dan pembelian.'))
        return super().write(vals)

    def _supply_waiting(self):
        """Pengiriman barang stok yang belum selesai. Tahap lanjutan dari pengambilan bertahap tidak dihitung dua kali."""
        moves = self.filtered(lambda m: m.state not in ('draft', 'done', 'cancel') and m.product_id.is_storable and m._is_consuming())
        return moves.filtered(lambda m: not (m.move_orig_ids & moves))

    def _supply_sorted(self):
        """Yang ditandai mendesak, lalu jadwal kirim terdekat."""
        return self.sorted(lambda m: (-int(m.priority or 0), m.date_deadline or m.date or datetime.max, m.date or datetime.max, m.id))

    def _supply_is_native(self):
        """Dibelikan oleh rute bawaan "beli per pesanan". Kaitannya diurus rute itu, bukan modul ini."""
        self.ensure_one()
        return self.procure_method == 'make_to_order' and bool(self.rule_id) and self.rule_id.procure_method != 'make_to_stock'

    def _prepare_move_split_vals(self, qty):
        """Kaitan ke PO draf ikut ke sisa kiriman. Bawaannya hanya membawa kaitan rute "beli per pesanan"."""
        vals = super()._prepare_move_split_vals(qty)
        drafts = self.sudo().created_purchase_line_ids.filtered(lambda l: l.order_id.state in DRAFT)
        if self.sale_line_id and drafts and 'created_purchase_line_ids' not in vals:
            vals['created_purchase_line_ids'] = [Command.link(line.id) for line in drafts]
        return vals

    def _supply_kind(self):
        """Dari pemasok: sudah berangkat, atau baru dipesan."""
        self.ensure_one()
        if not self.purchase_line_id:
            return 'incoming'
        return 'shipped' if self.picking_id.packing_list_id.list_stage in ('shipped', 'port', 'customs', 'released') else 'ordered'

    def _supply_left(self):
        """Yang belum disisihkan, dalam satuan produk."""
        self.ensure_one()
        return max(self.product_qty - self.uom_id._compute_quantity(self.quantity, self.product_id.uom_id, rounding_method='HALF-UP'), 0)

    def _supply_purchase_lines(self):
        """Baris PO yang sedang memenuhi pengiriman ini, draf maupun yang sudah dikonfirmasi."""
        return self.created_purchase_line_ids.filtered(lambda l: l.order_id.state in DRAFT) | self.move_orig_ids.filtered(lambda m: m.state not in ('done', 'cancel')).purchase_line_id

    def _supply_unpromised(self):
        """Sisa penerimaan ini yang belum dijanjikan ke pesanan mana pun."""
        self.ensure_one()
        links = self.move_dest_ids._supply_waiting()._supply_links()
        return self.product_qty - sum(part[1] for parts in links.values() for part in parts if part[3]._name == self._name and part[3] == self)

    def _supply_links(self):
        """{pengiriman: [(jenis, jumlah, tanggal, sumber)]} dari penerimaan, produksi, dan PO draf yang terkait."""
        out = defaultdict(list)
        open_ = lambda moves: moves.filtered(lambda m: m.state not in ('draft', 'done', 'cancel'))
        sources, lines = open_(self.move_orig_ids), self.created_purchase_line_ids.filtered(lambda l: l.order_id.state in DRAFT)
        dests = self | open_(sources.move_dest_ids | lines.move_dest_ids)
        sources |= open_(dests.move_orig_ids)
        lines |= dests.created_purchase_line_ids.filtered(lambda l: l.order_id.state in DRAFT)
        left = {move: move._supply_left() for move in dests}

        def share(source, targets, qty, kind, date):
            for move in targets._supply_sorted():
                part = min(qty, left.get(move, 0))
                if move.product_id.uom_id.compare(part, 0) > 0:
                    left[move] -= part
                    qty -= part
                    out[move].append((kind, part, date, source))

        for source in sources.sorted(lambda m: (m._supply_kind() != 'shipped', m.date, m.id)):      # yang sudah berangkat lebih pasti daripada jadwal PO
            kind, date = ('making', source.production_id.date_finished) if source.production_id else (source._supply_kind(), source.date)
            share(source, source.move_dest_ids & dests, source.product_qty, kind, date)
        for line in lines.sorted('id'):
            share(line, line.move_dest_ids & dests, line.uom_id._compute_quantity(line.product_qty, line.product_id.uom_id, rounding_method='HALF-UP'), 'preparing', False)
        return out

    def _supply_needs(self):
        """{pengiriman: jumlah yang masih boleh dikaitkan}. Stok bebas yang sudah cukup tidak perlu PO."""
        waiting, out = self._supply_waiting(), {}
        links = waiting._supply_links()
        for move in waiting:
            uom, left = move.product_id.uom_id, move._supply_left() - sum(part[1] for part in links.get(move, []))
            covered = not move.forecast_expected_date and uom.compare(move.forecast_availability, move.product_qty) >= 0
            if uom.compare(left, 0) > 0 and not covered:
                out[move] = left
        return out

    def _action_assign(self, force_qty=False):
        """Barang yang datang sebagian dibagikan ke pesanan dengan jadwal kirim terdekat lebih dulu."""
        if len(self) > 1 and any(move.sale_line_id and move.move_orig_ids for move in self):
            self = self._supply_sorted()  # noqa: PLW0642
        return super()._action_assign(force_qty=force_qty)

    def _supply_parts(self):
        """{pengiriman: [(jenis, jumlah, tanggal)]}, jumlahnya selalu sama dengan permintaannya."""
        links, out = self._supply_links(), {}
        for move in self:
            uom, left = move.product_id.uom_id, move._supply_left()
            parts = [('ready', move.product_qty - left, False)] + [part[:3] for part in links.get(move, [])]
            left -= sum(part[1] for part in parts[1:])
            if uom.compare(left, 0) > 0:
                if move.forecast_expected_date:
                    parts.append(('incoming', left, move.forecast_expected_date))
                elif move.forecast_availability >= 0 and uom.compare(move.forecast_availability, move.product_qty) >= 0:
                    parts.append(('ready', left, False))
                else:
                    # perkiraan stok tidak menghitung PO draf, jadi yang sudah disiapkan dikurangkan dari kekurangannya
                    prepared = sum(part[1] for part in parts if part[0] == 'preparing')
                    short = max(min(left, -move.forecast_availability - prepared), 0) if move.forecast_availability < 0 else left
                    parts += [('open', short, False), ('incoming', left - short, False)]
            out[move] = [part for part in parts if uom.compare(part[1], 0) > 0]
        return out
