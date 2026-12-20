from odoo import api, fields, models

from ..services import normalizer as nz

ALIAS_KINDS = [('name', 'Nama'), ('phone', 'Telepon'), ('email', 'Email'), ('place', 'ID Tempat (Maps)')]


class PartnerAlias(models.Model):
    _name = 'partner.alias'
    _description = 'Alias kontak (nama/telepon/email/ID tempat lama hasil penggabungan atau input manual)'
    _order = 'partner_id, kind, id'

    partner_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade', string='Kontak')
    company_id = fields.Many2one('res.company', related='partner_id.company_id', store=True, index=True)
    kind = fields.Selection(ALIAS_KINDS, required=True, default='name')
    value = fields.Char('Nilai asli', required=True)
    value_normalized = fields.Char('Nilai ternormalisasi', index=True, readonly=True)
    source = fields.Selection([('merge', 'Penggabungan'), ('manual', 'Manual'), ('import', 'Impor')], default='manual', required=True)
    note = fields.Char('Catatan')

    _alias_unique = models.Constraint('unique(partner_id, kind, value_normalized)', 'Alias ini sudah ada pada kontak tersebut.')

    @api.model
    def _normalize_value(self, kind, value, is_company=True):
        if kind == 'name':
            return nz.normalize_name_auto(value, is_company).name
        if kind == 'phone':
            return nz.normalize_phone_e164(value)
        if kind == 'email':
            return nz.normalize_email(value).email
        return (value or '').strip()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('value_normalized') and vals.get('value'):
                partner = self.env['res.partner'].browse(vals.get('partner_id')).sudo()
                vals['value_normalized'] = self._normalize_value(vals.get('kind', 'name'), vals['value'], partner.is_company)
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if 'value' in vals or 'kind' in vals:
            for rec in self:
                rec.value_normalized = self._normalize_value(rec.kind, rec.value, rec.partner_id.is_company)
        return res
