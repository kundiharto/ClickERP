from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..services import normalizer as nz

USES = [('whatsapp', 'WhatsApp'), ('office', 'Kantor'), ('finance', 'Tagihan'), ('personal', 'Pribadi'), ('other', 'Lainnya')]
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
    use = fields.Selection(USES, 'Untuk', help='Nomor bertanda WhatsApp dipakai lebih dulu saat mengirim WhatsApp.')
    note = fields.Char('Catatan')

    _alias_unique = models.Constraint('unique(partner_id, kind, value_normalized)', 'Alias ini sudah ada pada kontak tersebut.')

    @api.depends('value', 'use', 'kind')
    def _compute_display_name(self):
        labels = dict(self._fields['use']._description_selection(self.env))
        for rec in self:
            rec.display_name = f'{rec.value} ({labels[rec.use]})' if rec.use else rec.value

    @api.constrains('kind', 'value', 'source')
    def _check_reachable(self):
        for rec in self.filtered(lambda r: r.source == 'manual' and r.kind in ('phone', 'email')):
            if not rec.value_normalized:
                raise ValidationError(self.env._('“%s” bukan nomor telepon yang benar. Contoh: 0812 3456 7890.', rec.value) if rec.kind == 'phone'
                                      else self.env._('“%s” bukan alamat email yang benar.', rec.value))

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
        if 'value' not in vals and 'kind' not in vals:
            return super().write(vals)
        for rec in self:        # bentuk bakunya disimpan bersama nilainya, supaya yang diperiksa bukan yang lama
            key = self._normalize_value(vals.get('kind', rec.kind), vals.get('value', rec.value), rec.partner_id.is_company)
            super(PartnerAlias, rec).write({**vals, 'value_normalized': key})
        return True
