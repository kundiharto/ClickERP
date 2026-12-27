from odoo import api, fields, models


class CalibrationTemplate(models.Model):
    _name = 'clickerp.calibration.template'
    _description = 'Templat Titik Ukur'
    _order = 'name, id'

    name = fields.Char('Nama', required=True)
    active = fields.Boolean(default=True)
    method = fields.Char('Metode', help='Tercetak di laporan, mis. nomor instruksi kerja.')
    category_ids = fields.Many2many('product.category', string='Untuk Kategori', help='Berlaku juga untuk kategori di bawahnya.')
    product_ids = fields.Many2many('product.product', string='Khusus Produk', domain="[('type', '!=', 'service')]", help='Mengalahkan templat kategorinya.')
    point_ids = fields.One2many('clickerp.calibration.template.point', 'template_id', 'Titik Ukur', copy=True)

    @api.model
    def _for_product(self, product):
        found = self.sudo().search([('active', '=', True), ('product_ids', 'in', product.ids)], limit=1)
        category = product.categ_id
        while category and not found:
            found = self.sudo().search([('active', '=', True), ('category_ids', 'in', category.ids)], limit=1)
            category = category.parent_id
        return found


class CalibrationTemplatePoint(models.Model):
    _name = 'clickerp.calibration.template.point'
    _description = 'Titik Ukur di Templat'
    _order = 'sequence, id'

    template_id = fields.Many2one('clickerp.calibration.template', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Besaran', required=True, help='Mis. Suhu atau Tekanan.')
    unit = fields.Char('Satuan')
    nominal = fields.Float('Titik Ukur', digits=(16, 4))
    tolerance = fields.Float('Batas Koreksi (±)', digits=(16, 4), help='0 berarti tidak dinilai sesuai atau tidak.')
