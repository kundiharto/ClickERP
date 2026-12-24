"""Tabel acuan empiris (kekerasan). Dikirim KOSONG: isinya berhak cipta dan diimpor pemilik dari salinan berlisensi."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lib import engine


class Lookup(models.Model):
    _name = 'pi.measurement.lookup'
    _description = 'Tabel Acuan Konversi'
    _order = 'standard_code, material_group, id'

    # Hanya masuk lewat impor (tidak diketik), jadi identitas tabel tidak bisa disunting.
    standard_code = fields.Char('Kode Standar', required=True, readonly=True)
    edition_year = fields.Integer('Tahun Edisi', required=True, readonly=True)
    material_group = fields.Char('Kelompok Material', required=True, readonly=True, help='Tabel hanya berlaku untuk kelompok material ini.')
    source_scale_id = fields.Many2one('pi.measurement.scale', 'Skala Asal', required=True, readonly=True, ondelete='restrict', index=True)
    target_scale_id = fields.Many2one('pi.measurement.scale', 'Skala Tujuan', required=True, readonly=True, ondelete='restrict', index=True)
    license_ref = fields.Char('Bukti Lisensi', required=True, readonly=True, help='Nomor pembelian atau lisensi salinan standar yang Anda miliki.')
    is_approximate = fields.Boolean('Perkiraan', default=True, readonly=True)
    test_only = fields.Boolean('Hanya untuk Uji', readonly=True, help='Data buatan untuk pengujian. Tidak pernah dipakai pengguna.')
    point_ids = fields.One2many('pi.measurement.lookup.point', 'lookup_id', 'Titik')
    point_count = fields.Integer('Jumlah Titik', compute='_compute_point_count')
    active = fields.Boolean(default=True)

    _always_approximate = models.Constraint('CHECK (is_approximate)', 'Konversi empiris selalu berupa perkiraan.')
    _table_unique = models.UniqueIndex('(standard_code, edition_year, material_group, source_scale_id, target_scale_id) WHERE active',
                                       'Tabel yang sama sudah aktif. Centang "Ganti Tabel Lama" saat mengimpor.')

    @api.depends('point_ids')
    def _compute_point_count(self):
        for rec in self:
            rec.point_count = len(rec.point_ids)

    @api.depends('standard_code', 'edition_year', 'material_group', 'source_scale_id', 'target_scale_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.standard_code} ({rec.edition_year}) · {rec.source_scale_id.name_id} → {rec.target_scale_id.name_id} · {rec.material_group}'

    @api.constrains('source_scale_id', 'target_scale_id')
    def _check_pair(self):
        for rec in self:
            link = self.env['pi.measurement.scale.link']._between(rec.source_scale_id, rec.target_scale_id)
            if link.strategy != 'lookup_table':
                raise ValidationError(self.env._('%(a)s dan %(b)s tidak dikonversi lewat tabel acuan.', a=rec.source_scale_id.name_id, b=rec.target_scale_id.name_id))

    @api.model
    def _convert(self, value, source, target, material_group=None):
        domain = [('source_scale_id', '=', source.scale_id.id), ('target_scale_id', '=', target.scale_id.id)]
        if not self.env.context.get('pi_test_lookup'):
            domain.append(('test_only', '=', False))
        if material_group:
            domain.append(('material_group', '=', material_group))
        tables = self.sudo().search(domain)
        if not tables:
            raise engine.ConversionError('lookup_missing', self.env._(
                'Konversi %(a)s ke %(b)s memerlukan tabel standar yang belum diimpor. Bandingkan produk pada skala yang sama, '
                'atau minta Admin Produk mengimpor tabel dari salinan berlisensi.', a=source.symbol, b=target.symbol))
        if len(tables) > 1:
            raise engine.ConversionError('ambiguous', self.env._(
                'Ada beberapa tabel untuk konversi ini. Pilih kelompok materialnya: %s.', ', '.join(sorted(set(tables.mapped('material_group'))))))
        points = [(p.source_value, p.target_value) for p in tables.point_ids]
        base = engine.interpolate(points, source._to_base(value))
        return {'value': engine.convert(base, target.scale_id.base_unit_id._spec(), target._spec()), 'is_approximate': True,
                'note': self.env._('Perkiraan menurut %(s)s (%(y)s) untuk %(m)s.', s=tables.standard_code, y=tables.edition_year, m=tables.material_group)}


class LookupPoint(models.Model):
    _name = 'pi.measurement.lookup.point'
    _description = 'Titik Tabel Acuan'
    _order = 'lookup_id, source_value'

    lookup_id = fields.Many2one('pi.measurement.lookup', required=True, ondelete='cascade', index=True)
    source_value = fields.Float('Nilai Asal', digits=0, required=True)
    target_value = fields.Float('Nilai Tujuan', digits=0, required=True)

    _point_unique = models.Constraint('unique(lookup_id, source_value)', 'Nilai asal tidak boleh ganda dalam satu tabel.')
