"""Skala dan satuan teknis. TERPISAH dari uom.uom: tidak pernah dipakai untuk stok, pembelian, penjualan, atau akuntansi."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import is_internal

from ..lib import engine

DEFINITION = {'scale_id', 'strategy', 'factor', 'offset', 'formula', 'reference'}
LOCKED = 'non_convertible_basis_locked'
LOOKUP = 'lookup_table'


class Scale(models.Model):
    _name = 'pi.measurement.scale'
    _inherit = ['pi.master.mixin']
    _description = 'Skala Pengukuran'
    _order = 'dimension, name_id'

    name_id = fields.Char(required=True)
    dimension = fields.Char('Besaran', required=True, index=True)
    basis = fields.Selection([
        ('general', 'Umum'), ('unspecified', 'Basis tidak disebut'), ('wet', 'Basis basah'), ('dry', 'Basis kering'), ('dilute', 'Larutan encer dalam air'),
        ('reference', 'Gauge atau absolut'), ('normal', 'Keadaan normal'), ('weighting_a', 'Pembobotan A'), ('weighting_c', 'Pembobotan C'),
        ('weighting_z', 'Pembobotan Z'), ('empirical', 'Empiris')], 'Basis', required=True, default='general',
        help='Nilai dengan basis berbeda tidak pernah disamakan otomatis, walaupun satuannya sama-sama persen.')
    base_unit_id = fields.Many2one('pi.measurement.unit', 'Satuan Dasar', ondelete='restrict',
                                   help='Semua nilai disimpan juga dalam satuan ini supaya bisa dibandingkan.')
    unit_ids = fields.One2many('pi.measurement.unit', 'scale_id', 'Satuan')
    has_minimum = fields.Boolean('Punya Batas Fisik Bawah')
    minimum = fields.Float('Batas Fisik Bawah', digits=0, help='Dalam satuan dasar, mis. 0 K untuk suhu. Nilai di bawahnya ditolak.')
    note = fields.Text('Catatan Konversi', help='Ditampilkan bila konversi memakai anggapan, mis. tekanan atmosfer standar.')
    active = fields.Boolean(default=True)

    @api.constrains('base_unit_id')
    def _check_base_unit(self):
        for rec in self:
            base = rec.base_unit_id
            if base and (base.scale_id != rec or base.strategy == 'named_formula' or base.factor != 1 or base.offset):
                raise ValidationError(self.env._('Satuan dasar harus dari skala ini, dengan faktor 1 dan tanpa pergeseran nol.'))

    def write(self, vals):
        if 'base_unit_id' in vals and not is_internal(self.env):
            moved = self.filtered(lambda s: s.base_unit_id and s.base_unit_id.id != vals['base_unit_id'])
            if moved.unit_ids._usage_count():
                raise UserError(self.env._('Skala "%s" sudah dipakai produk, jadi satuan dasarnya tidak bisa diganti.', moved[0].name_id))
        return super().write(vals)


class ScaleLink(models.Model):
    _name = 'pi.measurement.scale.link'
    _description = 'Hubungan Antar-Skala'
    _order = 'scale_a_id, scale_b_id'

    scale_a_id = fields.Many2one('pi.measurement.scale', 'Skala', required=True, ondelete='cascade', index=True)
    scale_b_id = fields.Many2one('pi.measurement.scale', 'Skala Lain', required=True, ondelete='cascade', index=True)
    strategy = fields.Selection([(LOOKUP, 'Lewat tabel acuan (perkiraan)'), (LOCKED, 'Dikunci: bergantung kondisi')], 'Cara', required=True)
    reason = fields.Text('Alasan', required=True, help='Dibaca pengguna saat konversinya diminta.')

    _pair_unique = models.UniqueIndex('(LEAST(scale_a_id, scale_b_id), GREATEST(scale_a_id, scale_b_id))', 'Hubungan kedua skala ini sudah ada.')
    _different = models.Constraint('CHECK (scale_a_id <> scale_b_id)', 'Pilih dua skala yang berbeda.')

    @api.depends('scale_a_id', 'scale_b_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.scale_a_id.name_id} ↔ {rec.scale_b_id.name_id}'

    @api.model
    def _between(self, a, b):
        return self.sudo().search(['|', '&', ('scale_a_id', '=', a.id), ('scale_b_id', '=', b.id),
                                   '&', ('scale_a_id', '=', b.id), ('scale_b_id', '=', a.id)], limit=1)


class Unit(models.Model):
    _name = 'pi.measurement.unit'
    _inherit = ['pi.master.mixin']
    _description = 'Satuan Teknis'
    _order = 'scale_id, sequence, id'
    _rec_names_search = ['symbol', 'name_id', 'name_en', 'code', 'synonyms']

    code = fields.Char(required=True)
    name_id = fields.Char(required=True)
    symbol = fields.Char('Simbol', required=True, index=True)
    sequence = fields.Integer(default=10)
    scale_id = fields.Many2one('pi.measurement.scale', 'Skala', required=True, ondelete='restrict', index=True)
    dimension = fields.Char(related='scale_id.dimension', store=True)
    strategy = fields.Selection([('linear_factor', 'Dikali faktor'), ('affine_offset', 'Dikali faktor lalu digeser'),
                                 ('named_formula', 'Rumus bernama')], 'Cara Konversi', required=True, default='linear_factor',
                                help='Cara mengubah satuan ini ke satuan dasar skalanya. Antar-skala diatur di Hubungan Antar-Skala.')
    factor = fields.Float('Faktor', digits=0, default=1.0, help='Satu satuan ini sama dengan berapa satuan dasar.')
    offset = fields.Float('Pergeseran Nol', digits=0, help='Ditambahkan setelah dikali faktor. Mis. 273,15 untuk °C ke K.')
    formula = fields.Selection([(code, f.label) for code, f in engine.FORMULAS.items()], 'Rumus')
    reference = fields.Selection([('gauge', 'Gauge'), ('absolute', 'Absolut'), ('mass_fraction', 'Perbandingan massa'), ('mass_volume', 'Massa per volume')],
                                 'Acuan', help='Konversi antara dua acuan berbeda memakai anggapan, jadi selalu ditandai perkiraan.')
    precision = fields.Integer('Angka di Belakang Koma', default=6, help='Paling banyak sekian angka desimal yang ditampilkan.')
    uom_id = fields.Many2one('uom.uom', 'Padanan UoM Transaksi', ondelete='set null',
                             help='Hanya keterangan. Mengisinya tidak mengubah stok, pembelian, atau penjualan.')
    active = fields.Boolean(default=True)

    _factor_not_zero = models.Constraint("CHECK (strategy = 'named_formula' OR factor <> 0)", 'Faktor tidak boleh nol.')
    _formula_needed = models.Constraint("CHECK (strategy <> 'named_formula' OR formula IS NOT NULL)", 'Pilih rumusnya.')

    @api.depends('symbol', 'scale_id.name_id')
    @api.depends_context('pi_unit_show_scale')
    def _compute_display_name(self):
        show_scale = self.env.context.get('pi_unit_show_scale')   # psi untuk tekanan dan untuk tegangan bahan tertulis sama
        for rec in self:
            rec.display_name = f'{rec.symbol} — {rec.scale_id.name_id}' if show_scale and rec.symbol else rec.symbol or ''

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        """Simbol yang persis sama lebih dulu ("bar" sebelum "mbar"), lalu yang sejenis dengan satuan di konteks `pi_unit_near`."""
        text = (name or '').strip()
        near = self.browse(self.env.context.get('pi_unit_near') or []).scale_id
        if not text and not near:
            return super().name_search(name, domain, operator, limit)
        found = super().name_search(name, domain, operator, None)
        units = {unit.id: unit for unit in self.browse([uid for uid, _label in found])}

        def rank(pair):
            symbol = units[pair[0]].symbol or ''
            return symbol != text, symbol.lower() != text.lower(), units[pair[0]].scale_id != near
        return sorted(found, key=rank)[:limit]

    def _usage_count(self):
        """Modul yang menyimpan nilai dalam satuan ini menambah hitungannya di sini."""
        return 0

    def write(self, vals):
        changed = [f for f in DEFINITION & set(vals) if any(
            (rec[f].id if self._fields[f].relational else rec[f]) != (vals[f] or (False if self._fields[f].relational else vals[f])) for rec in self)]
        if changed and not is_internal(self.env):
            used = self.filtered(lambda u: u._usage_count())
            if used:
                raise UserError(self.env._('Satuan %s sudah dipakai produk, jadi cara konversinya tidak bisa diubah. '
                                           'Buat satuan baru lalu arsipkan yang ini.', used[0].symbol))
        return super().write(vals)

    # ------------------------------------------------------------------ konversi
    def _spec(self):
        self.ensure_one()
        return engine.UnitSpec(self.symbol, self.strategy, self.factor, self.offset, self.formula or None)

    def _to_base(self, value):
        return engine.to_base(value, self._spec())

    def _delta_to_base(self, value):
        return engine.delta_to_base(value, self._spec())

    def _convert(self, value, target, delta=False, material_group=None):
        """Mengembalikan {'value', 'is_approximate', 'note'} atau melempar engine.ConversionError berisi alasan untuk pengguna."""
        self.ensure_one()
        target.ensure_one()
        if self == target:
            return {'value': engine.clean(value), 'is_approximate': False, 'note': ''}
        if self.scale_id == target.scale_id:
            convert = engine.convert_delta if delta else engine.convert
            assumed = bool(self.reference and target.reference and self.reference != target.reference)
            if delta and 'affine_offset' in (self.strategy, target.strategy):
                assumed = False   # selisih tekanan sama saja, gauge maupun absolut
            return {'value': convert(value, self._spec(), target._spec()), 'is_approximate': assumed,
                    'note': (self.scale_id.note or '') if assumed else ''}
        link = self.env['pi.measurement.scale.link']._between(self.scale_id, target.scale_id)
        if not link:
            raise engine.ConversionError('incompatible', self.env._('%(a)s dan %(b)s mengukur besaran yang berbeda.', a=self.symbol, b=target.symbol))
        if link.strategy == LOCKED:
            raise engine.ConversionError('locked', link.reason)
        if delta:
            raise engine.ConversionError('no_delta', self.env._('Akurasi dan resolusi tidak bisa dikonversi lewat tabel acuan.'))
        return self.env['pi.measurement.lookup']._convert(value, self, target, material_group)

    @api.model
    def convert(self, value, from_unit_id, to_unit_id, material_group=None):
        """Dipanggil layar: tidak pernah gagal, selalu mengembalikan nilai atau alasannya."""
        source, target = (self.browse(uid or []).exists() for uid in (from_unit_id, to_unit_id))
        (source | target).check_access('read')
        try:
            if not source or not target:
                raise engine.ConversionError('incompatible', self.env._('Pilih satuan asal dan tujuan.'))
            result = source._convert(float(value), target, material_group=material_group)
            return {'ok': True, **result}
        except engine.ConversionError as error:
            return {'ok': False, 'reason_code': error.code, 'reason': str(error)}

    @api.model
    def _find_symbol(self, text, scales=None):
        """Satuan dari tulisan di datasheet. Huruf besar-kecil dibedakan dulu (mW ≠ MW), baru dilonggarkan bila hasilnya tunggal."""
        text = ' '.join((text or '').split())
        if not text:
            return self.browse()
        candidates = self.search([('scale_id', 'in', scales.ids)] if scales is not None else [])

        def names(unit):
            return [unit.symbol, *(unit.synonyms or '').split('\n')]
        for key in (lambda t: t.replace(' ', ''), lambda t: t.replace(' ', '').lower()):
            found = candidates.filtered(lambda u, k=key: k(text) in [k(n) for n in names(u)])
            if found:
                return found if len(found) == 1 else self.browse()
        return self.browse()

    @api.constrains('strategy', 'factor', 'offset', 'formula')
    def _check_definition(self):
        for rec in self:
            try:
                engine.to_base(1, rec._spec())
            except engine.ConversionError as error:
                raise ValidationError(str(error)) from error

    def _format(self, value):
        """'0–10' memakai koma desimal, tanpa nol di ujung."""
        places = self.precision if self else 6
        text = f'{value:.{max(places, 0)}f}'
        if value and not float(text):
            text = f'{value:.6g}'
            if 'e' in text:
                text = f'{value:.12f}'
        if '.' in text:
            text = text.rstrip('0').rstrip('.')
        return text.replace('.', ',')
