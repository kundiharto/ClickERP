from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    sale_moq = fields.Float('Minimum Pesanan', digits='Product Unit', tracking=True,
                            help='Jumlah paling sedikit per pesanan, dalam satuan dasar produk. 0 berarti tidak ada minimum. '
                                 'Produk yang punya varian: berlaku untuk tiap varian.')

    _sale_moq_positive = models.Constraint('CHECK(sale_moq >= 0)', 'Minimum Pesanan tidak boleh minus.')
