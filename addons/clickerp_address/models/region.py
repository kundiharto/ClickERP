import re

from odoo import api, fields, models

from ..lib.text import normalize

SOURCES = [
    ('manual', 'Manual'),
    ('kemendagri', 'Kemendagri (cahyadsn/wilayah)'),
    ('dr5hn', 'dr5hn countries-states-cities'),
    ('geonames', 'GeoNames'),
]
# prioritas sumber: angka lebih besar menang saat kode pos bentrok (kemendagri > dr5hn > geonames)
SOURCE_PRIORITY = {'manual': 200, 'kemendagri': 100, 'dr5hn': 50, 'geonames': 10}


class ResCountry(models.Model):
    _inherit = 'res.country'

    clickerp_address_format = fields.Text(
        'Format cetak alamat', help='Token: {street_line} {street} {street2} {rt_rw} {area_line} {subdistrict} {district} '
        '{city} {state} {state_code} {zip} {country} {country_code}. Baris kosong dibuang otomatis.')
    zip_regex = fields.Char('Pola kode pos (regex)')
    zip_required = fields.Boolean('Kode pos wajib')
    has_districts = fields.Boolean('Punya kecamatan')
    has_subdistricts = fields.Boolean('Punya kelurahan/desa')
    label_state = fields.Char('Label provinsi/negara bagian', default='Provinsi')
    label_city = fields.Char('Label kota', default='Kota/Kabupaten')
    label_district = fields.Char('Label kecamatan', default='Kecamatan')
    label_subdistrict = fields.Char('Label kelurahan', default='Kelurahan/Desa')
    label_zip = fields.Char('Label kode pos', default='Kode Pos')

    def clickerp_config(self):
        """Konfigurasi UI per negara untuk AddressInput."""
        self.ensure_one()
        return {
            'id': self.id, 'code': self.code, 'name': self.name,
            'zip_regex': self.zip_regex or '', 'zip_required': self.zip_required,
            'has_districts': self.has_districts, 'has_subdistricts': self.has_subdistricts,
            'has_states': bool(self.env['res.country.state'].search_count([('country_id', '=', self.id)], limit=1)),
            'labels': {'state': self.label_state or 'Provinsi', 'city': self.label_city or 'Kota',
                       'district': self.label_district or 'Kecamatan', 'subdistrict': self.label_subdistrict or 'Kelurahan',
                       'zip': self.label_zip or 'Kode Pos'},
        }


class _SourceMixin(models.AbstractModel):
    _name = 'clickerp.address.source.mixin'
    _description = 'Penanda sumber data wilayah'

    source = fields.Selection(SOURCES, default='manual', index=True)
    external_ref = fields.Char('Kode sumber', index=True, help='Kode kemendagri / id sumber; kunci UPSERT seed.')


class ResCountryState(models.Model):
    _name = 'res.country.state'
    _inherit = ['res.country.state', 'clickerp.address.source.mixin']

    name_norm = fields.Char(compute='_compute_name_norm', store=True, index='trigram')

    @api.depends('name', 'country_id.code')
    def _compute_name_norm(self):
        for r in self:
            r.name_norm = normalize(r.name, r.country_id.code)


class ResCity(models.Model):
    _name = 'res.city'
    _inherit = ['res.city', 'clickerp.address.source.mixin']

    name_norm = fields.Char(compute='_compute_name_norm', store=True, index='trigram')
    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))

    @api.depends('name', 'country_id.code')
    def _compute_name_norm(self):
        for r in self:
            r.name_norm = normalize(r.name, r.country_id.code)


class AddressDistrict(models.Model):
    _name = 'clickerp.address.district'
    _inherit = ['clickerp.address.source.mixin']
    _description = 'Kecamatan'
    _order = 'name'

    name = fields.Char(required=True, index=True)
    name_norm = fields.Char(compute='_compute_name_norm', store=True, index='trigram')
    city_id = fields.Many2one('res.city', required=True, index=True, ondelete='cascade')
    state_id = fields.Many2one('res.country.state', related='city_id.state_id', store=True, index=True)
    country_id = fields.Many2one('res.country', related='city_id.country_id', store=True, index=True)
    active = fields.Boolean(default=True)
    _external_unique = models.Constraint('unique(country_id, external_ref)', 'Kode sumber kecamatan harus unik per negara.')

    @api.depends('name', 'country_id.code')
    def _compute_name_norm(self):
        for r in self:
            r.name_norm = normalize(r.name, r.country_id.code)

    @api.depends('name', 'city_id.name')
    def _compute_display_name(self):
        for r in self:
            r.display_name = f'{r.name}, {r.city_id.name}' if r.city_id else r.name


class AddressSubdistrict(models.Model):
    _name = 'clickerp.address.subdistrict'
    _inherit = ['clickerp.address.source.mixin']
    _description = 'Kelurahan/Desa'
    _order = 'name'

    name = fields.Char(required=True, index=True)
    name_norm = fields.Char(compute='_compute_name_norm', store=True, index='trigram')
    district_id = fields.Many2one('clickerp.address.district', required=True, index=True, ondelete='cascade')
    city_id = fields.Many2one('res.city', related='district_id.city_id', store=True, index=True)
    state_id = fields.Many2one('res.country.state', related='district_id.state_id', store=True, index=True)
    country_id = fields.Many2one('res.country', related='district_id.country_id', store=True, index=True)
    active = fields.Boolean(default=True)
    _external_unique = models.Constraint('unique(country_id, external_ref)', 'Kode sumber kelurahan harus unik per negara.')

    @api.depends('name', 'country_id.code')
    def _compute_name_norm(self):
        for r in self:
            r.name_norm = normalize(r.name, r.country_id.code)

    @api.depends('name', 'district_id.name')
    def _compute_display_name(self):
        for r in self:
            r.display_name = f'{r.name}, {r.district_id.name}' if r.district_id else r.name


class AddressPostalCode(models.Model):
    _name = 'clickerp.address.postal.code'
    _description = 'Kode pos'
    _order = 'country_id, zip, priority desc'

    zip = fields.Char('Kode pos', required=True, index=True)
    place_name = fields.Char('Nama tempat')
    place_norm = fields.Char(compute='_compute_place_norm', store=True)
    country_id = fields.Many2one('res.country', required=True, index=True, ondelete='cascade')
    state_id = fields.Many2one('res.country.state', index=True)
    city_id = fields.Many2one('res.city', index=True)
    district_id = fields.Many2one('clickerp.address.district', index=True, ondelete='set null')
    subdistrict_id = fields.Many2one('clickerp.address.subdistrict', index=True, ondelete='set null')
    state_name = fields.Char('Nama provinsi (sumber)')
    city_name = fields.Char('Nama kota (sumber)')
    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))
    source = fields.Selection(SOURCES, default='manual', required=True, index=True)
    priority = fields.Integer(default=0, index=True, help='Lebih besar menang. Diisi otomatis dari sumber bila 0.')
    dedupe_key = fields.Char(compute='_compute_dedupe_key', store=True, index=True)
    active = fields.Boolean(default=True)
    _dedupe_unique = models.Constraint('unique(dedupe_key)', 'Kode pos ini sudah ada (kunci dedupe sama).')

    @api.depends('place_name', 'country_id.code')
    def _compute_place_norm(self):
        for r in self:
            r.place_norm = normalize(r.place_name, r.country_id.code)

    @staticmethod
    def make_dedupe_key(country_code, zip_code, place_name):
        """Kunci deterministik, anti-NULL: tiap komponen diganti '' bila kosong."""
        z = re.sub(r'\s+', '', (zip_code or '')).upper()
        return '|'.join([(country_code or '').upper(), z, normalize(place_name or '', country_code)])

    @api.depends('country_id.code', 'zip', 'place_name')
    def _compute_dedupe_key(self):
        for r in self:
            r.dedupe_key = self.make_dedupe_key(r.country_id.code, r.zip, r.place_name)

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if not v.get('priority') and v.get('source'):
                v['priority'] = SOURCE_PRIORITY.get(v['source'], 0)
        return super().create(vals_list)


class AddressAlias(models.Model):
    _name = 'clickerp.address.alias'
    _description = 'Alias wilayah (jkt, jogja, ...)'
    _order = 'alias'

    alias = fields.Char(required=True)
    alias_norm = fields.Char(compute='_compute_norm', store=True, index='trigram')
    canonical = fields.Char('Nama wilayah (dinormalisasi)', required=True,
                            help='Dicocokkan sebagai kata utuh terhadap nama wilayah, mis. "jakarta selatan".')
    level = fields.Selection([('any', 'Semua tingkat'), ('state', 'Provinsi'), ('city', 'Kota/Kab.'), ('district', 'Kecamatan')],
                             default='any', required=True)
    country_id = fields.Many2one('res.country', ondelete='cascade')
    active = fields.Boolean(default=True)

    @api.depends('alias')
    def _compute_norm(self):
        for r in self:
            r.alias_norm = normalize(r.alias)

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if v.get('canonical'):
                v['canonical'] = normalize(v['canonical'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('canonical'):
            vals['canonical'] = normalize(vals['canonical'])
        return super().write(vals)
