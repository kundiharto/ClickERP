from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .point import MONEY

FIXED = {'consign_point_id', 'consign_commission'}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    consign_note_id = fields.Many2one('clickerp.consign.note', 'Catatan Titipan', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            if any(vals.get('consign_note_id') for vals in vals_list):
                raise AccessError(self.env._('Pesanan dari titipan dibuat lewat catatan titipannya.'))
            vals_list = [{**vals, 'consign_note_id': False} for vals in vals_list]      # ditulis tegas, supaya isian bawaan dari layar lain tidak terpakai
        return super().create(vals_list)

    def write(self, vals):
        if 'consign_note_id' in vals and not self.env.su:
            raise AccessError(self.env._('Pesanan dari titipan dibuat lewat catatan titipannya.'))
        return super().write(vals)

    def _action_confirm(self):
        res = super()._action_confirm()
        for note in self.sudo().consign_note_id:
            note.held_note = False
            note._deliver_now()
        return res

    # ------------------------------------------------------------------ konfirmasi pelanggan
    def _consign_reported(self):
        """Seluruh barangnya dilaporkan laku oleh tokonya sendiri, dan jumlahnya tidak melebihi laporannya."""
        self.ensure_one()
        order = self.sudo()
        lines = order.order_line.filtered(lambda l: l.product_id and not l.display_type)
        if not order.consign_note_id or order.consign_note_id.point_id.partner_id.commercial_partner_id != order.partner_id.commercial_partner_id or not lines or not all(lines.mapped('consign_point_id')):
            return False
        told = order.consign_note_id.line_ids
        return all(line.product_id.uom_id.compare(line._quote_product_qty(), sum(told.filtered(lambda t, line=line: t.sale_line_id == line._origin).mapped('qty'))) <= 0 for line in lines)

    def _order_confirm_needed(self):
        """Tokonya sendiri yang melapor laku, jadi tidak perlu ditanya lagi. Penahan harga dan kredit tetap berlaku."""
        return super()._order_confirm_needed() and not self._consign_reported()

    @api.depends('consign_note_id', 'order_line.consign_point_id', 'order_line.product_uom_qty')
    def _compute_order_confirm(self):
        super()._compute_order_confirm()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    consign_point_id = fields.Many2one('clickerp.consign.point', 'Diambil dari Titipan', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')
    consign_commission = fields.Float('Komisi Titipan (%)', digits='Discount', readonly=True, copy=False, groups=MONEY, help='Komisi saat barangnya dilaporkan laku. Tetap berlaku walau jumlahnya diubah.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            if any(vals.get(name) for vals in vals_list for name in FIXED):
                raise AccessError(self.env._('Barang titipan masuk ke pesanan lewat catatan titipannya.'))
            vals_list = [{**vals, 'consign_point_id': False} for vals in vals_list]      # tanpa penerima, komisinya tidak berpengaruh
        return super().create(vals_list)

    def write(self, vals):
        if FIXED & set(vals) and not self.env.su:
            raise AccessError(self.env._('Barang titipan masuk ke pesanan lewat catatan titipannya.'))
        return super().write(vals)

    @api.depends('consign_point_id', 'consign_commission')
    def _compute_discount(self):
        """Komisinya dihitung di atas potongan daftar harganya, juga setelah jumlahnya diubah."""
        super()._compute_discount()
        listed = self.env['product.pricelist.item']._is_discount_feature_enabled()
        for line in self.filtered(lambda l: l.sudo().consign_point_id and l.sudo().consign_commission and l.product_id and not l.display_type):
            base = line.discount if listed and line.order_id.pricelist_id and line.product_uom_id else 0       # tanpa daftar harga, bawaannya tidak menghitung ulang
            line.discount = 100 - (100 - base) * (100 - line.sudo().consign_commission) / 100

    def _quote_ready_qty(self):
        """Barangnya sudah di penerima titipan, jadi memang siap."""
        return self.product_uom_qty if self.sudo().consign_point_id else super()._quote_ready_qty()

    @api.depends('consign_point_id')
    def _compute_quote_stock_status(self):
        super()._compute_quote_stock_status()

    def _action_launch_stock_rule(self, **kwargs):
        """Yang sudah di penerima titipan dikeluarkan dari lokasinya; sisanya lewat gudang seperti biasa."""
        mine = self.filtered(lambda l: l.sudo().consign_point_id)
        if not self.env.context.get('skip_procurement'):
            for line in mine.sudo().filtered(lambda l: l.state == 'sale' and not l.order_id.locked):
                line.with_company(line.company_id)._consign_deliver()
        return super(SaleOrderLine, self - mine)._action_launch_stock_rule(**kwargs)

    def _consign_deliver(self):
        """Samakan pengeluarannya dengan jumlah di pesanan, juga bila jumlahnya diubah kemudian."""
        self.ensure_one()
        order, product, point = self.order_id, self.product_id, self.consign_point_id
        if point.company_id != order.company_id or point.warehouse_id.company_id != order.company_id:
            raise UserError(self.env._('Titipan %s milik perusahaan lain, jadi tidak bisa dikeluarkan untuk pesanan ini.', point.partner_id.display_name))
        place, unit = point.location_id, product.uom_id
        going, coming = self._get_outgoing_incoming_moves()
        moved = lambda moves: sum(m.uom_id._compute_quantity(m.quantity if m.state == 'done' else m.product_uom_qty, unit) for m in moves)      # noqa: E731
        change = self.product_uom_id._compute_quantity(self.product_uom_qty, unit) - moved(going) + moved(coming)
        if unit.compare(change, 0) < 0:
            for move in self.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and m.location_id == place):
                gone = min(-change, move.product_qty)
                change += gone
                if unit.compare(gone, move.product_qty) >= 0:
                    move._action_cancel()
                elif gone:
                    move._do_unreserve()
                    move.product_uom_qty -= unit._compute_quantity(gone, move.uom_id)
                    move._consign_reserve(place, self._consign_lots(but=move))
            return
        if unit.is_zero(change):
            return
        free = self.env['stock.quant']._get_available_quantity(product, place)
        if unit.compare(free, change) < 0:
            raise UserError(self.env._('%(p)s di titipan %(w)s tinggal %(q)g. Kurangi jumlahnya, atau buat pesanan biasa untuk sisanya.', p=product.display_name, w=point.partner_id.display_name, q=max(free, 0)))
        warehouse, customer = point.warehouse_id, order.partner_shipping_id
        target = customer.property_stock_customer
        picking = order.picking_ids.filtered(lambda p: p.location_id == place and p.state not in ('done', 'cancel'))[:1] or self.env['stock.picking'].create({
            'picking_type_id': warehouse.out_type_id.id, 'partner_id': customer.id, 'location_id': place.id, 'location_dest_id': target.id, 'origin': order.name, 'company_id': order.company_id.id, 'consign_note_id': order.consign_note_id.id})
        move = self.env['stock.move'].create({
            'picking_id': picking.id, 'picking_type_id': warehouse.out_type_id.id, 'warehouse_id': warehouse.id, 'product_id': product.id, 'product_uom_qty': change, 'uom_id': unit.id, 'location_id': place.id, 'location_dest_id': target.id,
            'partner_id': customer.id, 'sale_line_id': self.id, 'origin': order.name, 'company_id': order.company_id.id, 'procure_method': 'make_to_stock'})
        move._action_confirm(merge=False)
        move._consign_reserve(place, self._consign_lots(but=move))

    def _consign_lots(self, but):
        """{nomor seri atau lot: jumlah yang dilaporkan laku dan belum disisihkan pengiriman lain dari baris ini}."""
        lots = {}
        for line in self.env['clickerp.consign.note.line'].sudo().search([('sale_line_id', '=', self.id)]):
            lots[line.lot_id] = lots.get(line.lot_id, 0) + line.qty
        for row in (self.move_ids - but).filtered(lambda m: m.state != 'cancel' and not m.origin_returned_move_id).move_line_ids:
            if row.lot_id in lots:
                lots[row.lot_id] -= row.quantity_product_uom
        return {lot: qty for lot, qty in lots.items() if self.product_id.uom_id.compare(qty, 0) > 0}
