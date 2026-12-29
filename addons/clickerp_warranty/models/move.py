from odoo import fields, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    warranty_from_line_id = fields.Many2one('stock.move.line', 'Menggantikan Kiriman', readonly=True, copy=False, index='btree_not_null', ondelete='set null',
                                            help='Unit ini dikirim sebagai pengganti barang dari kiriman itu.')
    warranty_serial = fields.Char(readonly=True, copy=False)        # nomor unit lama yang diketik di kasusnya

    def _prepare_merge_moves_distinct_fields(self):
        return [*super()._prepare_merge_moves_distinct_fields(), 'warranty_from_line_id']


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _warranty_origin(self):
        """Unit pengganti melanjutkan garansi unit lamanya, kecuali perusahaan memberi garansi baru."""
        self.ensure_one()
        known = self.env.context.get('warranty_origin', {}).get(self.id)
        if known:
            return self.browse(known)
        old = self.move_id.warranty_from_line_id
        if old and old != self and self.env['clickerp.warranty.policy']._for(self.company_id).replace_rule == 'rest':
            return old._warranty_origin()
        return super()._warranty_origin()

    def _delivery_warranty(self):
        months, source = super()._delivery_warranty()
        old = self.move_id.warranty_from_line_id
        if not months and old:      # garansi baru untuk unit pengganti memakai lama yang sama
            return old._delivery_warranty()
        return months, source
