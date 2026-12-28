"""Membuang stok lama tanpa nomor, selama nomornya memang tidak diminta."""
from odoo import models


class StockMove(models.Model):
    _inherit = 'stock.move'

    def action_scrap(self):
        self.ensure_one()
        if self.quantity > 0 and not self.lot_ids and self.product_id._serial_free() and self.check_available_qty():
            self.product_id._serial_old_stock(self.location_id, self.uom_id._compute_quantity(self.quantity, self.product_id.uom_id))
            return self._action_scrap()
        return super().action_scrap()


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def _serial_place(self):
        return {'location_id': self.location_id.id, 'package_id': self.package_id.id, 'owner_id': self.owner_id.id}
