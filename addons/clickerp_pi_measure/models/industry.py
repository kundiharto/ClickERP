"""Industri kontak bawaan diperluas dan dipakai juga oleh produk. Tidak ada tabel industri kedua; `industry_id` kontak tidak berubah."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Industry(models.Model):
    _name = 'res.partner.industry'
    _inherit = ['res.partner.industry', 'pi.master.mixin']
    _parent_name = 'parent_id'
    _rec_name = 'name'
    _rec_names_search = ['name', 'name_id', 'name_en', 'code', 'search_key']

    parent_id = fields.Many2one('res.partner.industry', 'Kelompok Industri', ondelete='restrict', index=True)

    def _pi_terms(self):
        return [self.name, *super()._pi_terms()]

    @api.depends('name')
    def _compute_search_key(self):
        super()._compute_search_key()

    @api.depends('name', 'name_id')
    @api.depends_context('lang')
    def _compute_display_name(self):
        english = (self.env.lang or 'id_ID').startswith('en')
        for rec in self:
            rec.display_name = (rec.name_en if english else rec.name_id) or rec.name or ''

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle():
            raise ValidationError(self.env._('Kelompok industri tidak boleh berputar.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name_id') and not vals.get('name'):
                vals['name'] = vals['name_id']
        return super().create(vals_list)
