from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    quote_warranty_months = fields.Integer('Garansi (bulan)', help='Tampil di kolom WTY pada penawaran. Bila versi penawaran produk sudah memuat garansi, '
                                                                 'angka di versi itu yang dipakai.')
