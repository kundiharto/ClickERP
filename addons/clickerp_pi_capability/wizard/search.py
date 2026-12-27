from odoo import api, fields, models
from odoo.exceptions import UserError


class CapabilitySearch(models.TransientModel):
    _name = 'pi.capability.search'
    _description = 'Cari Alat Menurut Kemampuan'

    parameter_id = fields.Many2one('pi.measurement.parameter', 'Yang Diukur', domain=[('is_group', '=', False)])
    parameter_scale_ids = fields.Many2many(related='parameter_id.scale_ids', string='Skala Parameter')
    use_range = fields.Boolean('Batasi Rentang', default=True)
    range_min = fields.Float('Dari', digits=0)
    range_max = fields.Float('Sampai', digits=0)
    unit_id = fields.Many2one('pi.measurement.unit', 'Satuan', domain="[('scale_id', 'in', parameter_scale_ids)]",
                              help='Boleh berbeda dari satuan di datasheet. Kosongkan untuk melihat semua basis.')
    match = fields.Selection([('covers', 'Mencakup seluruh rentang'), ('overlaps', 'Beririsan dengan rentang')], 'Kecocokan', default='covers', required=True)
    category_id = fields.Many2one('product.category', 'Kategori')
    verified_only = fields.Boolean('Hanya yang Terverifikasi')
    searched = fields.Boolean()
    filled_count = fields.Integer('Produk yang Sudah Terisi', readonly=True, help='Produk yang kemampuannya untuk besaran ini sudah diisi, tanpa melihat saringan.')
    notes = fields.Text('Keterangan', readonly=True)
    line_ids = fields.One2many('pi.capability.search.line', 'search_id', 'Hasil', readonly=True)

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Cari Alat Menurut Kemampuan')

    @api.onchange('parameter_id')
    def _onchange_parameter(self):
        self.unit_id = self.parameter_id.default_unit_id

    def action_search(self):
        self.ensure_one()
        if not self.parameter_id:
            raise UserError(self.env._('Pilih "Yang Diukur" dulu, mis. Suhu atau Tekanan.'))
        ranged = self.use_range and (self.range_min or self.range_max)
        answer = self.env['pi.capability.service'].search_range(
            self.parameter_id.id, self.range_min if ranged else None, self.range_max if ranged else None, self.unit_id.id, match=self.match,
            category_id=self.category_id.id, verified_only=self.verified_only)
        filled = self.env['pi.product.capability']._read_group(
            [('parameter_id', '=', self.parameter_id.id), ('is_excluded', '=', False)], [], ['product_tmpl_id:count_distinct'])[0][0]
        self.write({'searched': True, 'filled_count': filled, 'notes': '\n'.join(answer['notes']) or False, 'line_ids': [(5,), *(
            (0, 0, {k: r[k] for k in ('product_id', 'capability_id', 'basis', 'is_approximate')}) for r in answer['results'])]})
        return True


class CapabilitySearchLine(models.TransientModel):
    _name = 'pi.capability.search.line'
    _description = 'Hasil Pencarian Kemampuan'

    search_id = fields.Many2one('pi.capability.search', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Produk', ondelete='cascade')
    capability_id = fields.Many2one('pi.product.capability', ondelete='cascade')
    range_text = fields.Char(related='capability_id.range_text')
    accuracy_text = fields.Char(related='capability_id.accuracy_text')
    condition_note = fields.Char(related='capability_id.condition_note')
    tech_status = fields.Selection(related='capability_id.tech_status')
    basis = fields.Char('Basis')
    is_approximate = fields.Boolean('Perkiraan')

    def action_open_product(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'product.template', 'res_id': self.product_id.product_tmpl_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}
