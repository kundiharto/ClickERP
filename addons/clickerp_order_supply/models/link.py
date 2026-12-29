"""Satu-satunya tempat yang mengaitkan pengiriman pesanan ke PO dan melepasnya.

PO draf dikaitkan lewat `purchase.order.line.move_dest_ids` tanpa mengubah cara pemenuhan pengirimannya, jadi barang lain yang
datang lebih dulu tetap boleh dipakai. Setelah PO dikonfirmasi, kaitannya dipindahkan ke gerakan penerimaan lewat alokasi bawaan.
Semuanya berjalan sebagai sistem; pemanggilnya yang memeriksa peran."""
from odoo import Command, api, models

from .move import DRAFT


class SupplyLink(models.AbstractModel):
    _name = 'clickerp.supply.link'
    _description = 'Kaitan Pesanan ke Pembelian'

    # ------------------------------------------------------------------ mencari
    @api.model
    def _waiting_moves(self, products, company, orders=None):
        """Pengiriman pesanan yang belum tertutup stok, PO draf, atau penerimaan yang terkait. Yang jadwalnya terdekat lebih dulu.

        Barisnya dikunci: dua pembeli yang memproses kebutuhan yang sama bergantian, dan yang kedua membaca hasil yang pertama."""
        domain = [('sale_line_id', '!=', False), ('state', 'in', ('waiting', 'confirmed', 'partially_available')), ('product_id', 'in', products.ids), ('company_id', '=', company.id)]
        if orders is not None:
            domain.append(('sale_line_id.order_id', 'in', orders.ids))
        moves = self.env['stock.move'].sudo().search(domain)
        self._lock(moves)
        needs = moves._supply_needs()
        return moves.filtered(needs.get)._supply_sorted()

    @api.model
    def _lock(self, moves):
        """Menulis barisnya, bukan hanya membacanya, supaya transaksi yang menunggu diulang dengan data terbaru."""
        if moves:
            self.env.flush_all()
            self.env.cr.execute('UPDATE stock_move SET supply_open_qty = supply_open_qty WHERE id IN %s', [tuple(moves.ids)])

    @api.model
    def _releasable_moves(self, company):
        """Pengiriman yang masih menunggu PO, padahal stok lain sudah cukup untuk seluruh kekurangannya."""
        moves = self.env['stock.move'].sudo().search([('sale_line_id', '!=', False), ('state', 'in', ('waiting', 'confirmed', 'partially_available')), ('company_id', '=', company.id),
                                                      '|', ('move_orig_ids', '!=', False), ('created_purchase_line_ids', '!=', False)])._supply_waiting()
        links, free, out = moves._supply_links(), {}, self.env['stock.move'].sudo()
        for move in moves.filtered(lambda m: links.get(m) and not m._supply_is_native())._supply_sorted():
            key = (move.product_id, move.location_id)
            if key not in free:
                free[key] = self.env['stock.quant'].sudo().with_context(sale_ready_only=True)._get_available_quantity(*key)
            left = move._supply_left()
            if move.product_id.uom_id.compare(left, 0) > 0 and move.product_id.uom_id.compare(free[key], left) >= 0:
                free[key] -= left
                out |= move
        return out

    @api.model
    def _sync_releasable(self, company):
        """Isi daftar "Stok Sudah Ada". Yang ditulis hanya yang berubah."""
        ready = self._releasable_moves(company)
        for move in ready | self.env['stock.move'].sudo().search([('supply_stock_qty', '!=', 0), ('company_id', '=', company.id)]):
            qty = move._supply_left() if move in ready else 0
            if move.product_id.uom_id.compare(move.supply_stock_qty, qty):
                move.supply_stock_qty = qty

    # ------------------------------------------------------------------ mengaitkan
    @api.model
    def _link(self, purchase_lines, moves):
        """Kaitkan sebanyak yang dibutuhkan dan yang tersedia. Kembalikan {id pengiriman: jumlah}, dalam satuan produk."""
        out = {}
        for line in purchase_lines.sudo().filtered(lambda l: l.product_id.is_storable):
            targets = moves.sudo().exists().filtered(line._supply_serves)._supply_waiting()._supply_sorted()
            needs = targets._supply_needs()
            targets = targets.filtered(needs.get)
            if not targets:
                continue
            if line.order_id.state in DRAFT:
                self._link_draft(line, targets, needs, out)
            elif line.order_id.state == 'purchase':
                self._link_receipt(line, targets, needs, out)
        return out

    def _link_draft(self, line, targets, needs, out):
        free, chosen = line._supply_free_qty(), self.env['stock.move']
        for move in targets:
            part = min(free, needs[move])
            if line.product_id.uom_id.compare(part, 0) <= 0:
                break
            free -= part
            chosen |= move
            out[move.id] = out.get(move.id, 0) + part
        if chosen:
            line.write({'propagate_cancel': False, 'move_dest_ids': [Command.link(move.id) for move in chosen]})

    def _link_receipt(self, line, targets, needs, out):
        for move in targets:
            need = needs[move]
            for source in line._supply_receipts().sorted(lambda m: (m.date, m.id)):
                part = min(need, source._supply_unpromised(), line._supply_free_qty())
                if not move.exists() or line.product_id.uom_id.compare(part, 0) <= 0:
                    continue
                self._allocate(source, move, part)
                need -= part
                out[move.id] = out.get(move.id, 0) + part

    def _allocate(self, source, move, qty):
        """Alokasi bawaan, untuk satu penerimaan. Bila penerimaannya dianggap penuh padahal masih ada sisa, kaitannya ditulis langsung.

        Bawaannya menghitung seluruh jumlah tiap pesanan ke setiap penerimaannya, jadi PO yang datang dalam dua kiriman terbaca penuh."""
        Report = self.env['stock.allocation.report'].sudo()
        result = Report.action_assign(source.ids, move.ids, qty)
        pieces = self.env['stock.move'].sudo().browse([row['id'] for row in result['out_moves']]).exists()
        if source not in pieces.move_orig_ids:
            piece = pieces.filtered(lambda m: m.product_id.uom_id.compare(m.product_qty, qty) == 0)[:1] or pieces[:1]
            Report._allocate_moves(source, piece)
            piece._recompute_state()

    @api.model
    def _unlink(self, moves, purchase_lines=None):
        """Lepaskan kaitan ke PO, semua atau hanya ke baris yang disebut. Pengirimannya kembali memakai stok biasa.

        Tidak memakai pelepasan bawaan: setelah barangnya datang sebagian, jumlah kiriman pelanggan ikut berubah."""
        freed = self.env['stock.move'].sudo()
        chosen = lambda line: purchase_lines is None or line in purchase_lines
        for move in moves.sudo().filtered(lambda m: m.state not in ('done', 'cancel') and not m._supply_is_native()):
            drafts = move.created_purchase_line_ids.filtered(lambda l: l.order_id.state in DRAFT and chosen(l))
            if drafts:
                move.created_purchase_line_ids = [Command.unlink(line.id) for line in drafts]
            received = move.move_orig_ids.filtered(lambda m: m.purchase_line_id and m.state == 'done')
            sources = move.move_orig_ids.filtered(lambda m: m.purchase_line_id and m.state not in ('done', 'cancel') and chosen(m.purchase_line_id))
            if not sources and not (received and purchase_lines is None):
                continue
            rest = move.move_orig_ids.filtered(lambda m: m.state not in ('done', 'cancel')) - sources
            gone = sources if rest else sources | received
            move.write({'move_orig_ids': [Command.unlink(source.id) for source in gone], **({} if rest else {'procure_method': 'make_to_stock'})})
            self._forget(sources, move)
            freed |= move
        freed._recompute_state()
        freed.filtered(lambda m: not m.move_orig_ids)._merge_moves()

    def _forget(self, sources, move):
        """Penerimaannya kembali ke lokasi biasa, dan PO-nya tidak lagi menyebut pesanan yang tidak dilayaninya."""
        for source in sources:
            if source.picking_type_id.allocated_location_id and not source.move_dest_ids:
                source.location_dest_id = source.picking_id.location_dest_id or source.picking_type_id.default_location_dest_id
        for purchase in sources.purchase_line_id.order_id:
            if move.sale_line_id.order_id not in purchase.order_line.move_ids.move_dest_ids.sale_line_id.order_id:
                purchase._remove_reference(move.sale_line_id.order_id.stock_reference_ids)

    @api.model
    def _take_from_stock(self, moves):
        """Pakai stok yang sudah ada, dan biarkan barang dari PO menjadi stok biasa."""
        lines = moves.sudo().sale_line_id
        self._unlink(moves)
        lines.move_ids._supply_waiting()._action_assign()
        lines.order_id._sync_ready_date()
        for company in lines.company_id:
            self._sync_releasable(company)
