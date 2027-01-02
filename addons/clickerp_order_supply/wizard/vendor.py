from odoo import fields, models
from odoo.exceptions import UserError


class SupplyVendor(models.TransientModel):
    """Barang tanpa pemasok di data produknya. Pilihannya hanya untuk permintaan ini; data produk tidak diubah."""
    _name = 'clickerp.supply.vendor'
    _description = 'Pilih Pemasok'

    move_ids = fields.Json()
    line_ids = fields.One2many('clickerp.supply.vendor.line', 'wizard_id', 'Barang')

    def action_apply(self):
        self.ensure_one()
        Need = self.env['clickerp.supply.need']
        missing = self.line_ids.filtered(lambda line: not line.vendor_id)
        if missing:
            raise UserError(self.env._('Pilih pemasok untuk %s.', ', '.join(missing.product_id.mapped('display_name'))))
        rows = Need.browse(self.move_ids)._check_buyer()
        chosen = {line.product_id: line.vendor_id for line in self.line_ids}
        moves = Need._still_open(rows.ids)
        vendors = {row.id: chosen.get(row.product_id) or row.vendor_id for row in rows}
        return Need._create_rfq(moves.filtered(lambda m: vendors.get(m.id)), vendors)


class SupplyVendorLine(models.TransientModel):
    _name = 'clickerp.supply.vendor.line'
    _description = 'Barang yang Belum Punya Pemasok'

    wizard_id = fields.Many2one('clickerp.supply.vendor', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Produk', readonly=True, required=True)
    qty = fields.Float('Jumlah', digits='Product Unit', readonly=True)
    vendor_id = fields.Many2one('res.partner', 'Pemasok')
    note = fields.Char('Keterangan', readonly=True)
