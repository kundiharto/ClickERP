"""Membuat draf retur dan nota kredit yang hanya memuat barang bermasalah. Tidak ada yang divalidasi atau diposting dari sini."""
from odoo import Command, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _claim_moves(self, product):
        self.ensure_one()
        return self.move_ids.filtered(lambda m: m.product_id == product and m.state == 'done')

    def _claim_returns(self, product):
        """Retur transfer ini yang memuat barangnya, termasuk yang masih draf."""
        return self.return_ids.filtered(lambda p: p.state != 'cancel' and product in p.move_ids.filtered(lambda m: m.product_uom_qty > 0).product_id)

    def _claim_create_return(self, product, qty, lot, reason):
        """Draf retur berisi barang dan jumlah kasusnya saja, dengan nomor seri yang sama."""
        self.ensure_one()
        moves = self._claim_moves(product)
        sent = sum(m.uom_id._compute_quantity(m.quantity, product.uom_id) for m in moves)
        back = sum(m.uom_id._compute_quantity(m.quantity or m.product_uom_qty, product.uom_id)
                   for m in moves.returned_move_ids.filtered(lambda m: m.state != 'cancel'))
        if product.uom_id.compare(qty, sent - back) > 0:
            raise UserError(self.env._('%(p)s hanya memuat %(q)s %(u)s yang bisa diretur, sedangkan kasus ini %(n)s. Periksa "Jumlah Bermasalah".',
                                       p=self.name, q=f'{sent - back:g}', u=product.uom_id.name, n=f'{qty:g}'))
        picking = self._create_return()
        picking.origin = f'{picking.origin or ""} · {reason}'.strip(' ·')
        left = qty
        for move in picking.move_ids:
            source = move.origin_returned_move_id
            if source not in moves or product.uom_id.compare(left, 0) <= 0:
                move.unlink()
                continue
            free = source.quantity - sum(source.returned_move_ids.filtered(lambda m: m != move and m.state != 'cancel').mapped('quantity'))
            take = min(left, source.uom_id._compute_quantity(free, product.uom_id))
            if product.uom_id.compare(take, 0) <= 0:
                move.unlink()
                continue
            move.product_uom_qty = product.uom_id._compute_quantity(take, move.uom_id)
            left -= take
        picking.action_confirm()
        picking.action_assign()
        if lot and len(picking.move_ids) == 1 and picking.move_ids.quantity == 1:
            picking.move_ids.move_line_ids[:1].lot_id = lot
        return picking


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _claim_refunds(self, product):
        """Nota kredit faktur ini yang memuat barangnya."""
        return self.reversal_move_ids.filtered(lambda m: m.state != 'cancel' and product in m.invoice_line_ids.product_id)

    def _claim_create_refund(self, source_lines, product, qty, reason):
        """Draf nota kredit untuk jumlah bermasalah saja. Harga, diskon, dan pajaknya sama dengan dokumen asal."""
        self.ensure_one()
        lines = source_lines.filtered(lambda l: l.move_id == self and l.product_id == product)
        total = sum(l.product_uom_id._compute_quantity(l.quantity, product.uom_id) for l in lines)
        done = sum(l.product_uom_id._compute_quantity(l.quantity, product.uom_id)
                   for l in self._claim_refunds(product).invoice_line_ids.filtered(lambda l: l.product_id == product))
        if product.uom_id.compare(qty, total - done) > 0:
            raise UserError(self.env._('%(m)s hanya menyisakan %(q)s %(u)s yang belum dikreditkan, sedangkan kasus ini %(n)s. Periksa "Jumlah Bermasalah".',
                                       m=self.name, q=f'{max(total - done, 0):g}', u=product.uom_id.name, n=f'{qty:g}'))
        today = fields.Date.context_today(self)
        refund = self._reverse_moves([{'ref': f'{self.name} · {reason}', 'date': today, 'invoice_date': today, 'invoice_date_due': today,
                                       'invoice_payment_term_id': False, 'invoice_origin': self.invoice_origin}])
        left, commands, taken = qty, [], False
        # salinan memakai urutan baris yang sama; satu-satunya baris yang disisakan adalah barang kasusnya
        for line in refund.invoice_line_ids:
            here = line.product_uom_id._compute_quantity(line.quantity, product.uom_id) if line.product_id == product and line.display_type == 'product' else 0
            if here <= 0 or product.uom_id.compare(left, 0) <= 0:
                commands.append(Command.delete(line.id))
                continue
            take = min(left, here)
            commands.append(Command.update(line.id, {'quantity': product.uom_id._compute_quantity(take, line.product_uom_id)}))
            left, taken = left - take, True
        if not taken:
            raise UserError(self.env._('Barang ini tidak ditemukan di %s.', self.name))
        refund.write({'invoice_line_ids': commands})
        return refund
