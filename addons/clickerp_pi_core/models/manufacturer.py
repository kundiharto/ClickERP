import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


def normalize_name(name):
    text = re.sub(r'[^a-z0-9]+', ' ', (name or '').lower())
    return ' '.join(t for t in text.split() if t not in ('pt', 'cv', 'tbk', 'ltd', 'inc', 'corp', 'gmbh'))


class Manufacturer(models.Model):
    _name = 'pi.manufacturer'
    _description = 'Produsen'
    _order = 'name'

    name = fields.Char('Nama Produsen', required=True)
    name_normalized = fields.Char(compute='_compute_normalized', store=True, index=True)
    country_id = fields.Many2one('res.country', 'Negara')
    website = fields.Char('Situs Web')
    aliases = fields.Text('Nama Lain / Merek', help='Satu nama per baris (merek, singkatan, ejaan lain). '
                                                    'Dipakai untuk mencocokkan permintaan pelanggan.')
    partner_id = fields.Many2one('res.partner', 'Kontak', help='Isi hanya bila produsen juga mitra transaksi Anda.')
    notes = fields.Text('Catatan')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)

    @api.depends('name')
    def _compute_normalized(self):
        for rec in self:
            rec.name_normalized = normalize_name(rec.name)

    @api.constrains('name_normalized', 'company_id')
    def _check_unique(self):
        for rec in self:
            if rec.name_normalized and self.search_count([
                    ('id', '!=', rec.id), ('name_normalized', '=', rec.name_normalized), ('company_id', '=', rec.company_id.id)]):
                raise ValidationError(self.env._('Produsen "%s" sudah ada. Buka yang lama dan tambahkan nama ini di "Nama Lain".', rec.name))
