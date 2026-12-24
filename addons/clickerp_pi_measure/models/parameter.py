from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Parameter(models.Model):
    _name = 'pi.measurement.parameter'
    _inherit = ['pi.master.mixin']
    _description = 'Parameter Ukur'
    _order = 'parent_id, sequence, name_id'

    code = fields.Char(required=True)
    name_id = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    is_group = fields.Boolean('Kelompok', help='Hanya mengelompokkan parameter lain; tidak bisa dipilih di produk.')
    parent_id = fields.Many2one('pi.measurement.parameter', 'Kelompok Parameter', ondelete='restrict', index=True, domain=[('is_group', '=', True)])
    child_ids = fields.One2many('pi.measurement.parameter', 'parent_id')
    description = fields.Text('Penjelasan')
    scale_ids = fields.Many2many('pi.measurement.scale', string='Skala yang Berlaku', help='Hanya satuan dari skala ini yang bisa dipilih. '
                                 'Beberapa skala berarti nilainya dibandingkan terpisah, mis. %WB dan %DB.')
    dimension = fields.Char('Besaran', compute='_compute_dimension', store=True)
    unit_ids = fields.Many2many('pi.measurement.unit', string='Satuan yang Bisa Dipakai', compute='_compute_unit_ids')
    default_unit_id = fields.Many2one('pi.measurement.unit', 'Satuan Bawaan', ondelete='restrict')
    base_unit_id = fields.Many2one(related='default_unit_id.scale_id.base_unit_id', string='Satuan Dasar')
    default_method_id = fields.Many2one('pi.measurement.method', 'Metode Bawaan', ondelete='set null')
    active = fields.Boolean(default=True)

    @api.depends('scale_ids.dimension')
    def _compute_dimension(self):
        for rec in self:
            rec.dimension = ', '.join(dict.fromkeys(rec.scale_ids.mapped('dimension'))) or False

    @api.depends('scale_ids.unit_ids')
    def _compute_unit_ids(self):
        for rec in self:
            rec.unit_ids = rec.scale_ids.unit_ids

    @api.constrains('default_unit_id', 'scale_ids', 'is_group')
    def _check_default_unit(self):
        for rec in self:
            if rec.default_unit_id and rec.default_unit_id.scale_id not in rec.scale_ids:
                raise ValidationError(self.env._('Satuan bawaan %(u)s tidak termasuk skala parameter "%(p)s".', u=rec.default_unit_id.symbol, p=rec.name_id))

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle():
            raise ValidationError(self.env._('Kelompok parameter tidak boleh berputar.'))

    @api.model
    def _match_term(self, text):
        """Parameter yang nama atau sinonimnya persis sama dengan teks (setelah dinormalkan)."""
        from ..lib.terms import plain_text
        term = plain_text(text)
        return self.search([('is_group', '=', False), ('search_key', 'like', f'|{term}|')]) if term else self.browse()
