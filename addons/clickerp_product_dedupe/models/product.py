from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    merged_into_id = fields.Many2one('product.template', 'Digabung ke', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def write(self, vals):
        if vals.get('active') and 'merged_into_id' not in vals:   # diaktifkan lagi dengan sengaja: bukan lagi produk yang sudah digabung
            vals = {**vals, 'merged_into_id': False}
        return super().write(vals)

    @api.model
    def _pi_duplicates(self, vals, exclude_ids=()):
        """Produk yang sudah digabung diwakili produk penggantinya."""
        found = super()._pi_duplicates(vals, exclude_ids)
        merged = found.filtered('merged_into_id')
        return ((found - merged) | merged.merged_into_id).filtered(lambda p: p.id not in set(exclude_ids))

    def action_dedupe_merge(self):
        return self.env['product.duplicate.pair']._open_for_selection(self)


class ProductCategory(models.Model):
    _inherit = 'product.category'

    active = fields.Boolean('Aktif', default=True, help='Kategori yang diarsipkan tidak muncul lagi di pilihan, tetapi riwayatnya tetap ada.')
    merged_into_id = fields.Many2one('product.category', 'Digabung ke', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def write(self, vals):
        if vals.get('active') and 'merged_into_id' not in vals:
            vals = {**vals, 'merged_into_id': False}
        return super().write(vals)

    def action_dedupe_merge(self):
        return self.env['product.category.duplicate.pair']._open_for_selection(self)
