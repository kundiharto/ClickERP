from odoo import api, fields, models

from ..models.brand import CLOSED


class BrandMerge(models.TransientModel):
    _name = 'pi.brand.merge'
    _description = 'Gabungkan Merek'

    brand_ids = fields.Many2many('pi.brand', string='Merek yang Digabungkan', required=True, domain=[('state', 'not in', CLOSED)])
    target_id = fields.Many2one('pi.brand', 'Pertahankan', compute='_compute_target_id', store=True, readonly=False, domain=[('state', 'not in', CLOSED)],
                                help='Nama merek ini yang dipakai semua produknya. Nama lainnya menjadi "Nama Lain", jadi tetap bisa dicari.')
    product_count = fields.Integer('Produk yang Ikut Pindah', compute='_compute_product_count')

    @api.depends('brand_ids')
    def _compute_target_id(self):
        """Saran: dari beberapa merek, yang sudah disahkan dan paling banyak dipakai; dari satu merek, yang namanya paling mirip."""
        for wizard in self:
            brands = wizard.brand_ids._origin
            if len(brands) > 1 and wizard.target_id._origin not in brands:
                wizard.target_id = max(brands, key=lambda b: (b.state != 'candidate', b.product_count, -b.id))
            elif len(brands) == 1 and not wizard.target_id:
                wizard.target_id = brands.similar_ids[:1]

    @api.depends('brand_ids', 'target_id')
    def _compute_product_count(self):
        for wizard in self:
            wizard.product_count = sum((wizard.brand_ids._origin - wizard.target_id._origin).mapped('product_count'))

    def action_merge(self):
        self.ensure_one()
        self.env['pi.brand']._check_admin()
        count = self.brand_ids._merge_into(self.target_id)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Merek sudah digabung'),
            'message': self.env._('%(n)s produk sekarang bermerek "%(b)s".', n=count, b=self.target_id.name),
            'next': {'type': 'ir.actions.act_window', 'res_model': 'pi.brand', 'res_id': self.target_id.id, 'views': [[False, 'form']], 'target': 'current'}}}
