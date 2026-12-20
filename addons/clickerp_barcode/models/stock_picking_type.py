from odoo import fields, models


class StockPickingType(models.Model):
    _inherit = 'stock.picking.type'

    clickerp_barcode_show = fields.Boolean(
        'Tampilkan di aplikasi Barcode', default=True,
        help='Tipe operasi ini muncul sebagai kartu di layar utama aplikasi Barcode.')
