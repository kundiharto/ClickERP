from odoo import Command, api, fields, models

from ..models.move import DRAFT


class SupplyBackfill(models.TransientModel):
    """Dipakai sekali setelah modul dipasang: PO yang barangnya belum datang dan menyebut nomor pesanan."""
    _name = 'clickerp.supply.backfill'
    _description = 'Kaitkan PO Berjalan'

    line_ids = fields.One2many('clickerp.supply.backfill.line', 'wizard_id', 'Usulan', default=lambda self: self._suggest())

    @api.model
    def _suggest(self):
        """Jumlahnya dibagi seperti saat dikaitkan nanti: jadwal kirim terdekat lebih dulu, tidak melebihi sisa PO."""
        self.browse().check_access('create')        # nilai bawaan bisa diminta tanpa membuat jendelanya
        lines = self.env['purchase.order.line'].sudo().search([
            ('order_id.origin', '!=', False), ('state', 'in', (*DRAFT, 'purchase')), ('product_id.is_storable', '=', True), ('company_id', 'in', self.env.companies.ids)], order='date_planned, id')
        lines = lines.filtered(lambda l: l.state != 'purchase' or l._supply_receipts())
        orders = {order: order._dp_sale_orders().filtered(lambda s: s.state == 'sale') for order in lines.order_id}
        moves = self.env['sale.order'].concat(*orders.values()).order_line.move_ids
        needs, out = moves._supply_needs(), []
        waiting = self.env['stock.move'].sudo().concat(*needs)._supply_sorted()
        for line in lines:
            free = line._supply_free_qty()
            for move in waiting.filtered(lambda m: m.product_id == line.product_id and m.sale_line_id.order_id in orders[line.order_id]):
                part = min(free, needs[move])
                if line.product_id.uom_id.compare(part, 0) > 0:
                    free -= part
                    needs[move] -= part
                    out.append(Command.create({'purchase_line_id': line.id, 'sale_line_id': move.sale_line_id.id, 'purchase_name': line.order_id.name, 'order_name': move.sale_line_id.order_id.name,
                                               'product_id': line.product_id.id, 'qty': part}))
        return out

    @api.model
    def action_open(self):
        """Usulannya disimpan sebelum tampil, supaya mencentang satu baris tidak mengirim ulang semuanya."""
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kaitkan PO Berjalan'), 'res_model': self._name, 'res_id': self.create({}).id, 'views': [(False, 'form')], 'target': 'new'}

    def _apply(self):
        """Kembalikan jumlah usulan yang benar-benar terkait."""
        self.ensure_one()
        self.check_access('write')
        Link, count = self.env['clickerp.supply.link'], 0
        chosen = self.sudo().line_ids.filtered('selected')
        for purchase_line, rows in chosen.grouped('purchase_line_id').items():
            for row in rows:
                moves = row.sale_line_id.move_ids.filtered(lambda m: m.product_id == row.product_id)
                Link._lock(moves)
                count += bool(Link._link(purchase_line, moves))
        chosen.sale_line_id.order_id._sync_ready_date()
        return count

    def action_apply(self):
        count = self._apply()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success' if count else 'warning', 'sticky': False,
            'message': self.env._('%s barang pesanan terkait ke PO-nya.', count) if count else self.env._('Tidak ada yang dikaitkan.'),
            'next': {'type': 'ir.actions.act_window_close'}}}


class SupplyBackfillLine(models.TransientModel):
    _name = 'clickerp.supply.backfill.line'
    _description = 'Usulan Kaitan PO'

    wizard_id = fields.Many2one('clickerp.supply.backfill', required=True, ondelete='cascade')
    selected = fields.Boolean('Kaitkan', default=True)
    purchase_line_id = fields.Many2one('purchase.order.line', readonly=True, required=True, ondelete='cascade')
    sale_line_id = fields.Many2one('sale.order.line', readonly=True, required=True, ondelete='cascade')
    purchase_name = fields.Char('PO', readonly=True)
    order_name = fields.Char('Untuk Pesanan', readonly=True)
    product_id = fields.Many2one('product.product', 'Produk', readonly=True, required=True)
    qty = fields.Float('Jumlah', digits='Product Unit', readonly=True)
