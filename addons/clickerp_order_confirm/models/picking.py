"""Ekspedisi yang disetujui pelanggan terbaca di Gudang dan surat jalan, dan nomor resinya terbaca sales."""
from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    expedition_id = fields.Many2one('clickerp.expedition', 'Ekspedisi', related='sale_id.expedition_id', related_sudo=True, help='Pilihan di pesanannya, yang sudah disetujui pelanggan.')
    expedition_ref = fields.Char('Nomor Resi', copy=False, tracking=True, help='Boleh diisi setelah barangnya berangkat. Penjualan membacanya di pesanan.')

    def do_print_picking(self):
        """Yang ikut barang ke pelanggan adalah surat jalan. Daftar pengambilan tetap ada di menu cetak."""
        if self and all(picking.picking_type_code == 'outgoing' for picking in self):
            self.write({'printed': True})
            return self.env.ref('stock.action_report_delivery').report_action(self)
        return super().do_print_picking()


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    expedition_ref = fields.Char('Nomor Resi', compute='_compute_expedition_ref', compute_sudo=True)

    @api.depends('picking_ids.expedition_ref')
    def _compute_expedition_ref(self):
        for order in self:
            order.expedition_ref = ', '.join(ref for ref in order.picking_ids.sorted('id').mapped('expedition_ref') if ref) or False
