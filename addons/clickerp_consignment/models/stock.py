from odoo import Command, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import clean_context


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _consigned(self):
        return any(line._is_consigned_valued_line() for line in self)


class StockMove(models.Model):
    _inherit = 'stock.move'

    consign_line_id = fields.Many2one('clickerp.consign.note.line', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _prepare_merge_moves_distinct_fields(self):
        return [*super()._prepare_merge_moves_distinct_fields(), 'consign_line_id']      # tiap baris punya nomor serinya sendiri

    def _prepare_move_split_vals(self, qty):
        return {**super()._prepare_move_split_vals(qty), 'consign_line_id': self.consign_line_id.id}

    def _consign_reserve(self, place, lots):
        """Sisihkan nomor seri atau lot yang memang disebut. Yang tidak disebut diambil seperti biasa."""
        self.ensure_one()
        named, left, unit = {lot: qty for lot, qty in lots.items() if lot}, self.product_qty, self.product_id.uom_id
        if named:
            self._do_unreserve()
            for lot, qty in named.items():
                take = min(qty, left)
                if unit.compare(take, 0) > 0:
                    left -= self._update_reserved_quantity(take, place, lot_id=lot, strict=False)
            self._recompute_state()
        if unit.compare(left, 0) > 0:
            self._action_assign()

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        moves.sudo().picking_id.consign_note_id._settle()
        moves.sudo()._consign_correct_cogs()
        return moves

    # ------------------------------------------------------------------ pokok penjualan
    def _consigned(self):
        return self.move_line_ids._consigned()

    def _consign_correct_cogs(self):
        """Faktur yang mendahului pengirimannya sudah mencatat pokok seharga produk. Untuk barang milik pemasok, bawaannya tidak kembali mengoreksinya."""
        lines = self.filtered(lambda m: m.state == 'done' and m.sale_line_id and m._consigned()).sale_line_id.invoice_lines
        booked = self.env['account.move.line'].search([('cogs_origin_id', 'in', lines.ids), ('parent_state', '=', 'posted')]) if lines else lines
        for company, rows in booked.grouped('company_id').items():
            late = rows.with_company(company)._set_cogs()       # yang periodenya sudah ditutup dibukukan sebagai koreksi hari ini
            if late:
                self.env['account.move'].with_context(clean_context(self.env.context)).with_company(company).create({
                    'journal_id': company.account_stock_journal_id.id, 'date': fields.Date.context_today(self), 'ref': self.env._('Koreksi pokok barang titipan: %s', ', '.join(set(self.mapped('reference')))),
                    'line_ids': [Command.create({name: value for name, value in vals.items() if name != 'move_id'}) for vals in late]})._post()

    def _get_price_unit(self, product=None, include_consigned=False, include_consumable=False):
        """Bila barang sendiri dan barang titipan keluar lewat pengiriman yang berbeda, bawaannya mengurangkan jumlahnya, bukan menjumlahkannya."""
        if include_consigned and not include_consumable and len(self.product_id) == 1 and (not product or product == self.product_id) and any(m._consigned() and not m.is_valued for m in self):
            total = sum(m.uom_id._compute_quantity(m.quantity, m.product_id.uom_id) * (-1 if m.location_dest_id.usage in ('customer', 'transit') else 1) for m in self)
            return sum(self.mapped('value')) / total if total else 0
        return super()._get_price_unit(product=product, include_consigned=include_consigned, include_consumable=include_consumable)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    consign_note_id = fields.Many2one('clickerp.consign.note', 'Catatan Titipan', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            if any(vals.get('consign_note_id') for vals in vals_list):
                raise AccessError(self.env._('Transfer titipan dibuat dari catatan titipannya.'))
            vals_list = [{**vals, 'consign_note_id': False} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if 'consign_note_id' in vals and not self.env.su:
            raise AccessError(self.env._('Transfer titipan dibuat dari catatan titipannya.'))
        return super().write(vals)

    def _create_backorder_picking(self):
        rest = super()._create_backorder_picking()
        rest.sudo().consign_note_id = self.sudo().consign_note_id       # sisanya tetap milik catatan yang sama
        return rest

    def _prepare_return_picking_default_values(self):
        """Barang yang dikembalikan toko menjadi titipan lagi di sana. Tujuannya masih bisa diganti ke gudang."""
        vals = super()._prepare_return_picking_default_values()
        if self.picking_type_code == 'outgoing' and self.env['clickerp.consign.point'].sudo().with_context(active_test=False).search_count([('location_id', '=', self.location_id.id)], limit=1):
            vals['location_dest_id'] = self.location_id.id
        return vals

    def action_cancel(self):
        """Transfer yang dibatalkan Gudang membuka lagi catatannya, supaya tidak menunggu selamanya."""
        res = super().action_cancel()
        for note in self.sudo().consign_note_id.filtered(lambda n: n.state == 'ready' and n.kind != 'sold' and not self.env.context.get('consign_cancel')):
            if note.picking_ids.filtered(lambda p: p.state != 'cancel'):
                note._settle()
                continue
            note.state = 'draft'
            note.message_post(body=self.env._('Transfernya dibatalkan Gudang, jadi catatannya kembali ke draf.'), partner_ids=note.user_id.partner_id.ids)
        return res
