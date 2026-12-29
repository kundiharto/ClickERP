from odoo import models
from odoo.exceptions import AccessError, UserError

from .policy import MANAGER


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_confirm(self):
        """Perpanjangan berlaku untuk alat yang tertulis di barisnya, jadi jumlahnya harus sama."""
        for order in self:
            linked = self.env['clickerp.warranty.extension'].sudo().search([('order_line_id', 'in', order.order_line.ids)])
            for line, rows in linked.grouped('order_line_id').items():
                units = sum(rows.unit_id.mapped('qty'))
                if line.product_uom_qty and line.product_uom_id.compare(line.product_uom_qty, units) != 0:
                    raise UserError(self.env._('Penawaran ini menyebut %(a)g alat, tetapi jumlah perpanjangannya %(b)g. Bila pelanggan hanya mau sebagian, batalkan penawaran ini, lalu pilih alatnya di Kartu Garansi dan tawarkan lagi.', a=units, b=line.product_uom_qty))
        return super().action_confirm()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def write(self, vals):
        if 'quote_warranty' in vals and not self.env.su and not (self.env.user.has_group(MANAGER) or self.env.user.has_group('sales_team.group_sale_manager')):
            if self.filtered(lambda l: l.state == 'sale' and l.qty_delivered and (l.quote_warranty or '') != (vals['quote_warranty'] or '')):
                raise AccessError(self.env._('Barangnya sudah dikirim, jadi masa garansinya hanya diubah Manajer Penjualan atau Manajer Layanan.'))
        return super().write(vals)
