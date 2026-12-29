"""Definisi atribut spesifikasi (data, bukan kode) dan spesifikasi terstruktur per produk."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

TECHNICAL = 'clickerp_pi_core.group_pi_technical'
VALUE_FIELDS = {'value_number', 'value_min', 'value_max', 'value_text', 'value_enum', 'value_bool', 'accuracy', 'resolution',
                'operating_condition', 'attribute_id', 'product_tmpl_id'}


def category_chain(category):
    ids = []
    while category:
        ids.append(category.id)
        category = category.parent_id
    return ids


class SpecAttribute(models.Model):
    _name = 'pi.spec.attribute'
    _description = 'Definisi Atribut Spesifikasi'
    _order = 'sequence, name'

    name = fields.Char('Nama Atribut', required=True, help='Mis. "Rentang kecepatan udara", "Tegangan kerja".')
    code = fields.Char('Kode', help='Kode singkat untuk impor dan pencocokan, mis. AIR_SPEED.')
    sequence = fields.Integer('Urutan', default=10)
    group = fields.Selection([('general', 'Umum'), ('measurement', 'Parameter Ukur'), ('operating', 'Kondisi Operasi'),
                              ('physical', 'Fisik'), ('compliance', 'Kepatuhan & Sertifikasi')], 'Kelompok', default='general', required=True,
                             help='Kelompok hanya mengatur pengelompokan tampilan. Parameter Ukur memunculkan isian akurasi dan resolusi.')
    value_type = fields.Selection([('number', 'Angka'), ('range', 'Rentang (min–maks)'), ('text', 'Teks'), ('enum', 'Pilihan'),
                                   ('boolean', 'Ya / Tidak')], 'Jenis Nilai', default='number', required=True)
    unit = fields.Char('Satuan', help='Mis. m/s, °C, bar. Satuan ditetapkan di definisi supaya semua produk sebanding.')
    enum_options = fields.Text('Daftar Pilihan', help='Satu pilihan per baris. Hanya untuk jenis nilai "Pilihan".')
    category_ids = fields.Many2many('product.category', string='Kategori yang Memakai',
                                    help='Kosong = berlaku untuk semua kategori. Memilih kategori induk berlaku juga untuk turunannya.')
    required = fields.Boolean('Spesifikasi Inti', help='Atribut inti dihitung pada skor dossier dan (bila diaktifkan) pemeriksaan R15 '
                                                       '"kelengkapan informasi". Pilih sedikit saja yang benar-benar menentukan penawaran.')
    bounded = fields.Boolean('Periksa Batas Wajar', help='Menolak nilai di luar batas wajar di bawah (menangkap salah ketik, mis. 1000 m/s).')
    plausible_min = fields.Float('Batas Wajar Bawah')
    plausible_max = fields.Float('Batas Wajar Atas')
    description = fields.Text('Penjelasan', help='Arti atribut ini dan cara mengukurnya, supaya semua orang mengisinya dengan cara yang sama.')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    spec_count = fields.Integer('Dipakai di Produk', compute='_compute_spec_count')

    _name_unique = models.Constraint('unique(name, company_id)', 'Atribut dengan nama ini sudah ada. Pakai atribut yang ada atau beri nama yang berbeda.')

    def _compute_spec_count(self):
        counts = dict(self.env['pi.product.spec']._read_group([('attribute_id', 'in', self.ids)], ['attribute_id'], ['__count']))
        for rec in self:
            rec.spec_count = counts.get(rec, 0)

    @api.constrains('value_type', 'enum_options')
    def _check_enum(self):
        for rec in self:
            if rec.value_type == 'enum' and not rec._options():
                raise ValidationError(self.env._('Atribut "%s" berjenis Pilihan: isi daftar pilihan, satu per baris.', rec.name))

    @api.constrains('bounded', 'plausible_min', 'plausible_max')
    def _check_bounds(self):
        for rec in self:
            if rec.bounded and rec.plausible_min > rec.plausible_max:
                raise ValidationError(self.env._('Batas wajar bawah (%(a)s) tidak boleh melebihi batas atas (%(b)s) pada atribut "%(n)s".',
                                                 a=rec.plausible_min, b=rec.plausible_max, n=rec.name))

    def _options(self):
        self.ensure_one()
        return [o.strip() for o in (self.enum_options or '').splitlines() if o.strip()]

    def _applies_to(self, template):
        """True bila atribut berlaku untuk kategori produk (kosong = semua)."""
        self.ensure_one()
        return not self.category_ids or bool(set(self.category_ids.ids) & set(category_chain(template.categ_id)))

    @api.model
    def _applicable(self, template):
        attrs = self.sudo().search([('active', '=', True), '|', ('company_id', '=', False), ('company_id', 'in', (template.company_id or self.env.company).ids)])
        return attrs.filtered(lambda a: a._applies_to(template))

    def write(self, vals):
        if 'value_type' in vals:
            used = self.filtered(lambda a: a.value_type != vals['value_type'] and a.spec_count)
            if used:
                raise UserError(self.env._('Jenis nilai atribut "%s" tidak dapat diubah karena sudah dipakai di produk. '
                                           'Buat atribut baru dan arsipkan yang lama.', used[0].name))
        return super().write(vals)

    def unlink(self):
        if self.filtered('spec_count'):
            raise UserError(self.env._('Atribut yang sudah dipakai di produk tidak dapat dihapus. Arsipkan saja (matikan "Aktif").'))
        return super().unlink()


class ProductSpec(models.Model):
    _name = 'pi.product.spec'
    _description = 'Spesifikasi Produk'
    _order = 'product_tmpl_id, group, sequence, id'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    attribute_id = fields.Many2one('pi.spec.attribute', 'Atribut', required=True, ondelete='restrict', index=True,
                                   domain="[('active', '=', True)]")
    value_type = fields.Selection(related='attribute_id.value_type')
    group = fields.Selection(related='attribute_id.group', store=True)
    sequence = fields.Integer(related='attribute_id.sequence', store=True)
    unit = fields.Char(related='attribute_id.unit')
    value_number = fields.Float('Nilai', digits=(16, 4))
    value_min = fields.Float('Minimum', digits=(16, 4))
    value_max = fields.Float('Maksimum', digits=(16, 4))
    value_text = fields.Char('Teks')
    value_enum = fields.Char('Pilihan')
    value_bool = fields.Boolean('Ya')
    accuracy = fields.Char('Akurasi', help='Mis. ±0,03 m/s atau ±3% dari pembacaan.')
    resolution = fields.Char('Resolusi', help='Langkah terkecil yang dapat dibaca, mis. 0,01 m/s.')
    operating_condition = fields.Char('Kondisi Operasi', help='Kondisi saat nilai ini berlaku, mis. 0–50 °C, non-kondensasi.')
    source = fields.Selection([('datasheet', 'Datasheet'), ('supplier', 'Pemasok'), ('test', 'Hasil uji'), ('other', 'Lainnya')],
                              'Sumber', help='Kosongkan bila belum ada bukti.')
    source_note = fields.Char('Rujukan Sumber', help='Mis. halaman datasheet atau nomor kutipan.')
    filled = fields.Boolean('Terisi', compute='_compute_filled', store=True)
    display_value = fields.Char('Nilai Tampil', compute='_compute_display_value')
    verified = fields.Boolean('Terverifikasi', readonly=True, copy=False,
                              help='Diverifikasi oleh Verifikator Teknis. Mengubah nilai membatalkan verifikasi.')
    verified_by = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True, copy=False)
    verified_at = fields.Datetime('Waktu Verifikasi', readonly=True, copy=False)
    company_id = fields.Many2one(related='product_tmpl_id.company_id', store=True)

    _unique_attr = models.Constraint('unique(product_tmpl_id, attribute_id)',
                                     'Produk ini sudah punya spesifikasi untuk atribut tersebut. Ubah baris yang ada; gunakan "Kondisi Operasi" bila nilainya bergantung kondisi.')

    # ------------------------------------------------------------------ hitung
    @api.depends('attribute_id.value_type', 'value_number', 'value_min', 'value_max', 'value_text', 'value_enum', 'value_bool')
    def _compute_filled(self):
        for rec in self:
            kind = rec.attribute_id.value_type
            rec.filled = bool(
                (kind == 'number' and rec.value_number) or (kind == 'range' and (rec.value_min or rec.value_max))
                or (kind == 'text' and (rec.value_text or '').strip()) or (kind == 'enum' and rec.value_enum) or (kind == 'boolean'))

    @api.depends('attribute_id', 'value_number', 'value_min', 'value_max', 'value_text', 'value_enum', 'value_bool')
    def _compute_display_value(self):
        def num(x):
            return ('%.4f' % x).rstrip('0').rstrip('.')
        for rec in self:
            kind, unit = rec.attribute_id.value_type, (' %s' % rec.attribute_id.unit if rec.attribute_id.unit else '')
            rec.display_value = {
                'number': num(rec.value_number) + unit if rec.filled else '', 'range': '%s – %s%s' % (num(rec.value_min), num(rec.value_max), unit),
                'text': rec.value_text or '', 'enum': rec.value_enum or '', 'boolean': self.env._('Ya') if rec.value_bool else self.env._('Tidak'),
            }.get(kind, '')

    @api.depends('attribute_id', 'product_tmpl_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s — %s' % (rec.product_tmpl_id.name or '', rec.attribute_id.name or '')

    # ------------------------------------------------------------------ kendala
    @api.constrains('attribute_id', 'value_number', 'value_min', 'value_max', 'value_enum')
    def _check_values(self):
        for rec in self:
            attr = rec.attribute_id
            if attr.value_type == 'range' and rec.value_min > rec.value_max:
                raise ValidationError(self.env._('%(a)s: nilai minimum (%(lo)s) tidak boleh melebihi maksimum (%(hi)s).',
                                                 a=attr.name, lo=rec.value_min, hi=rec.value_max))
            if attr.value_type == 'enum' and rec.value_enum and rec.value_enum not in attr._options():
                raise ValidationError(self.env._('%(a)s: pilihan "%(v)s" tidak ada. Pilihan yang tersedia: %(o)s.',
                                                 a=attr.name, v=rec.value_enum, o=', '.join(attr._options())))
            if attr.bounded:
                values = {'number': [rec.value_number], 'range': [rec.value_min, rec.value_max]}.get(attr.value_type, [])
                for value in values:
                    if value and not (attr.plausible_min <= value <= attr.plausible_max):
                        raise ValidationError(self.env._(
                            '%(a)s: nilai %(v)s di luar batas wajar (%(lo)s – %(hi)s %(u)s). Periksa salah ketik atau satuan.',
                            a=attr.name, v=value, lo=attr.plausible_min, hi=attr.plausible_max, u=attr.unit or ''))

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, {'verified', 'verified_by', 'verified_at'})
        records = super(ProductSpec, model).create(vals_list).with_env(self.env)
        # baris kosong (disiapkan untuk diisi) belum mengubah spesifikasi produk
        records.filtered('filled')._after_change(self.env._('Spesifikasi ditambahkan'))
        return records

    def write(self, vals):
        if not is_internal(self.env) and {'verified', 'verified_by', 'verified_at'} & set(vals):
            raise AccessError(self.env._('Verifikasi spesifikasi ditetapkan lewat tombol "Verifikasi" oleh Verifikator Teknis.'))
        content = bool(VALUE_FIELDS & set(vals))
        if content and not is_internal(self.env):
            vals = dict(vals, verified=False, verified_by=False, verified_at=False)
        res = super().write(vals)
        if content:
            self._after_change(self.env._('Spesifikasi diubah'))
        return res

    def unlink(self):
        products, labels = self.product_tmpl_id, ', '.join(self.attribute_id.mapped('name'))
        res = super().unlink()
        products._pi_spec_changed(self.env._('Spesifikasi dihapus: %s', labels))
        return res

    def _after_change(self, reason):
        if is_internal(self.env) and self.env.context.get('pi_skip_revision'):
            return
        for product in self.product_tmpl_id:
            names = ', '.join(self.filtered(lambda r, p=product: r.product_tmpl_id == p).attribute_id.mapped('name'))
            product._pi_spec_changed('%s: %s' % (reason, names))

    # ------------------------------------------------------------------ verifikasi
    def action_verify(self):
        if not self.env.user.has_group(TECHNICAL):
            raise AccessError(self.env._('Hanya Verifikator Teknis yang dapat memverifikasi spesifikasi.'))
        self.check_access('write')
        pending = self.filtered(lambda r: not r.verified)
        empty = pending.filtered(lambda r: not r.filled)
        if empty:
            raise UserError(self.env._('Spesifikasi "%s" belum berisi nilai. Isi nilainya dulu, lalu verifikasi.', empty[0].attribute_id.name))
        internal(pending.sudo()).write({'verified': True, 'verified_by': self.env.uid, 'verified_at': self.env.cr.now()})
        for product in pending.product_tmpl_id:
            self.env['pi.decision']._log('spec_verify', product, 'verified', self.env._(
                '%(p)s: %(n)s spesifikasi diverifikasi', p=product.name, n=len(pending.filtered(lambda r, p=product: r.product_tmpl_id == p))))
        pending.product_tmpl_id._pi_dossier_refresh()
        return True

    def action_unverify(self):
        if not self.env.user.has_group(TECHNICAL):
            raise AccessError(self.env._('Hanya Verifikator Teknis yang dapat membatalkan verifikasi spesifikasi.'))
        self.check_access('write')
        internal(self.sudo()).write({'verified': False, 'verified_by': False, 'verified_at': False})
        self.product_tmpl_id._pi_dossier_refresh()
        return True
