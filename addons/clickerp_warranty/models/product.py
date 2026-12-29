from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    warranty_extension_months = fields.Integer('Memperpanjang Garansi (bulan)', help='Untuk jasa perpanjangan garansi. 0 berarti mengikuti Aturan Garansi.')
