"""Kemampuan ukur, uji, dan analisis. Satu produk boleh punya banyak; varian mewarisi, mengganti, atau meniadakan baris serinya."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import is_internal
from odoo.addons.clickerp_pi_measure.lib.engine import ConversionError, range_to_base

VALUE_FIELDS = frozenset({
    'product_tmpl_id', 'product_id', 'overrides_id', 'is_excluded', 'kind', 'parameter_id', 'method_id', 'unit_id', 'range_min', 'range_max',
    'min_unbounded', 'max_unbounded', 'resolution', 'accuracy_abs', 'accuracy_unit_id', 'accuracy_rel_pct', 'accuracy_rel_basis', 'accuracy_digits',
    'accuracy_class', 'accuracy_note', 'tolerance', 'material_ids', 'standard_ids', 'condition_note', 'accessory_note'})
TOLERANCE = 1e-9


def slack(value):
    return TOLERANCE * max(1.0, abs(value))


class Capability(models.Model):
    _name = 'pi.product.capability'
    _description = 'Kemampuan Produk'
    _inherit = ['pi.provenance.mixin']
    _order = 'product_tmpl_id, sequence, id'
    _pi_value_fields = VALUE_FIELDS

    sequence = fields.Integer('Urutan', default=10)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='product_tmpl_id.company_id', store=True, index=True)
    # restrict: Odoo mengarsipkan varian yang masih punya data, bukan menghapusnya diam-diam
    product_id = fields.Many2one('product.product', 'Hanya untuk Varian', ondelete='restrict', index=True, domain="[('product_tmpl_id', '=', product_tmpl_id)]",
                                 help='Kosong berarti berlaku untuk semua varian seri ini.')
    overrides_id = fields.Many2one('pi.product.capability', 'Mengganti Baris Seri', ondelete='cascade', index='btree_not_null',
                                   domain="[('product_tmpl_id', '=', product_tmpl_id), ('product_id', '=', False), ('parameter_id', '=', parameter_id)]",
                                   help='Isi bila varian ini berbeda dari baris serinya. Baris seri itu tidak berlaku lagi untuk varian ini.')
    is_excluded = fields.Boolean('Varian Tidak Punya Ini', help='Centang bila varian ini tidak memiliki kemampuan yang ada di serinya.')
    mode = fields.Selection([('base', 'Semua varian'), ('add', 'Tambahan varian'), ('override', 'Mengganti seri'), ('exclude', 'Ditiadakan')],
                            'Berlaku', compute='_compute_mode', store=True)
    kind = fields.Selection([('measurement', 'Mengukur'), ('testing', 'Menguji'), ('analysis', 'Menganalisis')], 'Jenis', required=True, default='measurement')
    parameter_id = fields.Many2one('pi.measurement.parameter', 'Parameter', required=True, ondelete='restrict', index=True, domain=[('is_group', '=', False)])
    parameter_scale_ids = fields.Many2many(related='parameter_id.scale_ids', string='Skala Parameter')
    method_id = fields.Many2one('pi.measurement.method', 'Metode', ondelete='restrict')
    unit_id = fields.Many2one('pi.measurement.unit', 'Satuan', ondelete='restrict', index=True, domain="[('scale_id', 'in', parameter_scale_ids)]")
    scale_id = fields.Many2one(related='unit_id.scale_id', store=True)
    is_primary = fields.Boolean('Utama', help='Parameter yang paling mewakili alat ini. Satu per produk.')
    # nilai seperti tertulis di datasheet
    range_min = fields.Float('Dari', digits=0)
    range_max = fields.Float('Sampai', digits=0)
    min_unbounded = fields.Boolean('Tanpa Batas Bawah', help='Mis. "maks. 220 g".')
    max_unbounded = fields.Boolean('Tanpa Batas Atas', help='Mis. "di atas 5 HV".')
    range_filled = fields.Boolean('Rentang Terisi', compute='_compute_base', store=True)
    range_text = fields.Char('Rentang', compute='_compute_texts')
    resolution = fields.Float('Resolusi', digits=0, help='Perubahan terkecil yang terbaca, dalam satuan rentangnya.')
    accuracy_abs = fields.Float('Akurasi ±', digits=0)
    accuracy_unit_id = fields.Many2one('pi.measurement.unit', 'Satuan Akurasi', ondelete='restrict', domain="[('scale_id', '=', scale_id)]",
                                       help='Kosong berarti sama dengan satuan rentang.')
    accuracy_rel_pct = fields.Float('Akurasi ± (%)', digits=0)
    accuracy_rel_basis = fields.Selection([('reading', 'dari pembacaan'), ('full_scale', 'dari skala penuh')], 'Persen dari')
    accuracy_digits = fields.Integer('+ Digit')
    accuracy_class = fields.Char('Kelas Akurasi')
    accuracy_note = fields.Char('Akurasi Tertulis', help='Untuk akurasi yang tidak muat di isian lain, tulis seperti di datasheet.')
    accuracy_text = fields.Char('Akurasi', compute='_compute_texts')
    tolerance = fields.Char('Toleransi')
    # nilai yang sama dalam satuan dasar, supaya bisa dibandingkan
    base_min = fields.Float('Batas Bawah Dasar', digits=0, compute='_compute_base', store=True)
    base_max = fields.Float('Batas Atas Dasar', digits=0, compute='_compute_base', store=True)
    base_min_open = fields.Boolean(compute='_compute_base', store=True)
    base_max_open = fields.Boolean(compute='_compute_base', store=True)
    resolution_base = fields.Float('Resolusi Dasar', digits=0, compute='_compute_base', store=True)
    accuracy_base = fields.Float('Akurasi Dasar', digits=0, compute='_compute_base', store=True)
    material_ids = fields.Many2many('pi.material', string='Material')
    standard_ids = fields.Many2many('pi.standard', string='Standar')
    condition_note = fields.Char('Kondisi', help='Mis. "pada 23 °C ± 5 °C" atau "untuk biji kopi".')
    accessory_note = fields.Char('Perlu Aksesori', help='Mis. "dengan probe suhu terpisah".')

    _range_order = models.Constraint('CHECK (min_unbounded IS TRUE OR max_unbounded IS TRUE OR range_min <= range_max)', 'Batas bawah tidak boleh melebihi batas atas.')
    _one_primary = models.UniqueIndex('(product_tmpl_id, COALESCE(product_id, 0)) WHERE is_primary',
                                      'Produk ini sudah punya parameter utama. Lepas centang "Utama" di baris itu dulu.')
    _one_override = models.UniqueIndex('(product_id, overrides_id) WHERE overrides_id IS NOT NULL', 'Varian ini sudah punya pengganti untuk baris seri itu.')
    _no_twins = models.UniqueIndex(
        "(product_tmpl_id, COALESCE(product_id, 0), kind, parameter_id, COALESCE(method_id, 0), COALESCE(scale_id, 0), base_min, base_max, "
        "COALESCE(condition_note, '')) WHERE overrides_id IS NULL", 'Baris yang sama sudah ada di produk ini.')
    _search_range = models.Index('(parameter_id, scale_id, base_min, base_max) WHERE range_filled')

    # ------------------------------------------------------------------ hitungan
    @api.depends('product_id', 'overrides_id', 'is_excluded')
    def _compute_mode(self):
        for rec in self:
            rec.mode = 'exclude' if rec.is_excluded else 'override' if rec.overrides_id else 'add' if rec.product_id else 'base'

    @api.depends('range_min', 'range_max', 'min_unbounded', 'max_unbounded', 'resolution', 'accuracy_abs', 'unit_id', 'accuracy_unit_id', 'is_excluded')
    def _compute_base(self):
        for rec in self:
            rec.range_filled = bool(rec.unit_id and not rec.is_excluded and (rec.range_min or rec.range_max or rec.min_unbounded or rec.max_unbounded))
            rec.base_min = rec.base_max = rec.resolution_base = rec.accuracy_base = 0
            rec.base_min_open, rec.base_max_open = rec.min_unbounded, rec.max_unbounded
            if rec.range_filled:
                rec._set_base_range()
            if rec.unit_id:
                for name, value, unit in (('resolution_base', rec.resolution, rec.unit_id), ('accuracy_base', rec.accuracy_abs, rec.accuracy_unit_id or rec.unit_id)):
                    try:
                        rec[name] = unit._delta_to_base(value) if value else 0
                    except ConversionError:
                        rec[name] = 0   # skala tidak lurus: nilai tertulis tetap ada, hanya tidak dibandingkan

    def _set_base_range(self):
        spec = self.unit_id._spec()
        try:
            if self.min_unbounded or self.max_unbounded:
                low = None if self.min_unbounded else self.unit_id._to_base(self.range_min)
                high = None if self.max_unbounded else self.unit_id._to_base(self.range_max)
                if spec.strategy == 'named_formula' and self.unit_id._to_base(2) < self.unit_id._to_base(1):   # rumus menurun: atas dan bawah bertukar
                    low, high = high, low
                self.base_min, self.base_max, self.base_min_open, self.base_max_open = low or 0, high or 0, low is None, high is None
            else:
                self.base_min, self.base_max = range_to_base(self.range_min, self.range_max, spec)
        except ConversionError:
            self.range_filled = False   # ditolak oleh _check_values dengan alasannya

    @api.depends('range_min', 'range_max', 'min_unbounded', 'max_unbounded', 'is_excluded', 'unit_id', 'accuracy_abs', 'accuracy_unit_id', 'accuracy_rel_pct',
                 'accuracy_rel_basis', 'accuracy_digits', 'accuracy_class', 'accuracy_note')
    @api.depends_context('lang')
    def _compute_texts(self):
        basis = {'reading': self.env._('pembacaan'), 'full_scale': self.env._('skala penuh')}
        for rec in self:
            show, unit = rec.unit_id._format, rec.unit_id.symbol or ''
            if rec.is_excluded:
                rec.range_text = self.env._('Tidak ada di varian ini')
            elif not (rec.range_min or rec.range_max or rec.min_unbounded or rec.max_unbounded):
                rec.range_text = ''
            elif rec.min_unbounded and rec.max_unbounded:
                rec.range_text = self.env._('Tanpa batas (%s)', unit)
            elif rec.min_unbounded:
                rec.range_text = f'≤ {show(rec.range_max)} {unit}'
            elif rec.max_unbounded:
                rec.range_text = f'≥ {show(rec.range_min)} {unit}'
            else:
                rec.range_text = f'{show(rec.range_min)}–{show(rec.range_max)} {unit}'
            parts = []
            if rec.accuracy_rel_pct:
                parts.append(f"{show(rec.accuracy_rel_pct)}% {basis.get(rec.accuracy_rel_basis, '')}".strip())
            if rec.accuracy_abs:
                parts.append(f'{show(rec.accuracy_abs)} {rec.accuracy_unit_id.symbol or unit}')
            if rec.accuracy_digits:
                parts.append(self.env._('%s digit', rec.accuracy_digits))
            text = f"±({' + '.join(parts)})" if len(parts) > 1 else f'±{parts[0]}' if parts else ''
            klass = self.env._('kelas %s', rec.accuracy_class) if rec.accuracy_class else ''
            rec.accuracy_text = ', '.join(filter(None, [text, klass])) or rec.accuracy_note or ''

    @api.depends('parameter_id', 'range_text')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = ': '.join(filter(None, [rec.parameter_id.name_id, rec.range_text]))

    @api.onchange('parameter_id')
    def _onchange_parameter(self):
        for rec in self:
            if rec.parameter_id and rec.unit_id.scale_id not in rec.parameter_id.scale_ids:
                rec.unit_id = rec.parameter_id.default_unit_id
            rec.method_id = rec.method_id or rec.parameter_id.default_method_id

    # ------------------------------------------------------------------ aturan
    @api.constrains('parameter_id', 'unit_id', 'accuracy_unit_id', 'range_min', 'range_max', 'min_unbounded', 'max_unbounded', 'resolution', 'accuracy_abs')
    def _check_values(self):
        for rec in self:
            parameter, unit = rec.parameter_id, rec.unit_id
            if parameter.is_group:
                raise ValidationError(self.env._('"%s" adalah kelompok. Pilih parameter di dalamnya.', parameter.name_id))
            if not unit:
                if rec.range_min or rec.range_max:
                    raise ValidationError(self.env._('Pilih satuan untuk rentang %s.', parameter.name_id))
                continue
            if unit.scale_id not in parameter.scale_ids:
                raise ValidationError(self.env._('Satuan %(u)s tidak dipakai untuk %(p)s. Pilih salah satu: %(l)s.', u=unit.symbol, p=parameter.name_id,
                                                 l=', '.join(parameter.unit_ids[:8].mapped('symbol'))))
            if rec.accuracy_unit_id and rec.accuracy_unit_id.scale_id != unit.scale_id:
                raise ValidationError(self.env._('Satuan akurasi %(a)s tidak sebanding dengan %(u)s.', a=rec.accuracy_unit_id.symbol, u=unit.symbol))
            if min(rec.resolution, rec.accuracy_abs, rec.accuracy_rel_pct, rec.accuracy_digits) < 0:
                raise ValidationError(self.env._('Akurasi dan resolusi ditulis sebagai angka positif.'))
            if not (rec.range_min or rec.range_max or rec.min_unbounded or rec.max_unbounded):
                continue
            try:
                bounds = [unit._to_base(v) for v, is_open in ((rec.range_min, rec.min_unbounded), (rec.range_max, rec.max_unbounded)) if not is_open]
            except ConversionError as error:
                raise ValidationError(self.env._('%(p)s: %(e)s', p=parameter.name_id, e=error)) from error
            scale = unit.scale_id
            if scale.has_minimum and bounds and min(bounds) < scale.minimum - slack(scale.minimum):
                raise ValidationError(self.env._('%(p)s di bawah batas fisik (%(v)s %(u)s). Periksa angka dan satuannya.', p=parameter.name_id,
                                                 v=scale.base_unit_id._format(scale.minimum), u=scale.base_unit_id.symbol))

    @api.constrains('product_tmpl_id', 'product_id', 'overrides_id', 'is_excluded', 'parameter_id')
    def _check_variant(self):
        for rec in self:
            if rec.product_id and rec.product_id.product_tmpl_id != rec.product_tmpl_id:
                raise ValidationError(self.env._('Varian "%s" bukan bagian dari produk ini.', rec.product_id.display_name))
            base = rec.overrides_id
            if rec.is_excluded and not base:
                raise ValidationError(self.env._('Pilih baris seri yang tidak dimiliki varian ini.'))
            if base and (not rec.product_id or base.product_id or base.product_tmpl_id != rec.product_tmpl_id or base.parameter_id != rec.parameter_id):
                raise ValidationError(self.env._('Penggantian hanya berlaku untuk satu varian, terhadap baris seri produk yang sama dengan parameter yang sama.'))

    # ------------------------------------------------------------------ perubahan spesifikasi
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._after_change(self.env._('Kemampuan ditambahkan'))
        return records

    def write(self, vals):
        filled = self.filtered(lambda r: r.range_filled or r.is_excluded)
        res = super().write(vals)
        if VALUE_FIELDS & set(vals):
            self._after_change(self.env._('Kemampuan diubah'), also=filled)
        return res

    def unlink(self):
        products, names = self.filtered(lambda r: r.range_filled or r.is_excluded).product_tmpl_id, ', '.join(self.mapped('display_name')[:5])
        res = super().unlink()
        products.exists()._pi_spec_changed(self.env._('Kemampuan dihapus: %s', names))
        return res

    def _after_change(self, reason, also=None):
        """Satu revisi spesifikasi per produk per simpan. Baris yang masih kosong bukan perubahan."""
        if is_internal(self.env) and self.env.context.get('pi_skip_revision'):
            return
        changed = self.filtered(lambda r: r.range_filled or r.is_excluded) | (also or self.browse())
        for product in changed.product_tmpl_id:
            names = ', '.join(changed.filtered(lambda r, p=product: r.product_tmpl_id == p)[:5].mapped('display_name'))
            product._pi_spec_changed(f'{reason}: {names}')

    # ------------------------------------------------------------------ verifikasi
    def _pi_check_verifiable(self):
        for rec in self:
            if not (rec.range_filled or rec.is_excluded or rec.condition_note):
                raise UserError(self.env._('Isi rentang "%s" dulu, atau jelaskan di "Kondisi" bila alat ini hanya mendeteksi.', rec.parameter_id.name_id))

    def action_pi_open_row(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.display_name, 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}
