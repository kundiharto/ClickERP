"""Dasar semua master katalog: kode, nama Indonesia dan Inggris, serta sinonim yang bisa dicari."""
from odoo import api, fields, models

from ..lib.terms import search_key, split_terms


class MasterMixin(models.AbstractModel):
    _name = 'pi.master.mixin'
    _description = 'Dasar Master Katalog'
    _rec_name = 'name_id'
    _rec_names_search = ['name_id', 'name_en', 'code', 'search_key']

    code = fields.Char('Kode', copy=False, help='Kode tetap untuk impor dan integrasi. Jangan diubah setelah dipakai.')
    name_id = fields.Char('Nama (Indonesia)')
    name_en = fields.Char('Nama (Inggris)')
    synonyms = fields.Text('Sinonim', help='Nama lain yang dipakai orang saat mencari, satu per baris, dalam bahasa Indonesia atau Inggris.')
    search_key = fields.Char(compute='_compute_search_key', store=True, index='trigram')

    _code_unique = models.UniqueIndex('(code) WHERE code IS NOT NULL', 'Kode ini sudah dipakai. Pakai kode lain atau buka data yang ada.')

    def _pi_terms(self):
        """Semua istilah satu rekaman, belum dinormalkan."""
        self.ensure_one()
        return [self.name_id, self.name_en, *split_terms(self.synonyms)]

    @api.depends('name_id', 'name_en', 'synonyms')
    def _compute_search_key(self):
        for rec in self:
            rec.search_key = search_key(rec._pi_terms())


class Method(models.Model):
    _name = 'pi.measurement.method'
    _inherit = ['pi.master.mixin']
    _description = 'Metode Ukur'
    _order = 'name_id'

    name_id = fields.Char(required=True)
    principle = fields.Text('Prinsip Kerja')
    active = fields.Boolean(default=True)


class Material(models.Model):
    _name = 'pi.material'
    _inherit = ['pi.master.mixin']
    _description = 'Material yang Diukur'
    _order = 'name_id'

    name_id = fields.Char(required=True)
    parent_id = fields.Many2one('pi.material', 'Kelompok', ondelete='restrict', index=True)
    active = fields.Boolean(default=True)


class Application(models.Model):
    _name = 'pi.application'
    _inherit = ['pi.master.mixin']
    _description = 'Aplikasi Penggunaan'
    _order = 'name_id'

    name_id = fields.Char(required=True)
    parent_id = fields.Many2one('pi.application', 'Kelompok', ondelete='restrict', index=True)
    active = fields.Boolean(default=True)


class Standard(models.Model):
    _name = 'pi.standard'
    _inherit = ['pi.master.mixin']
    _description = 'Standar & Sertifikasi'
    _order = 'code'
    _rec_names_search = ['code', 'name_id', 'search_key']

    code = fields.Char('Kode Standar', required=True, help='Mis. ISO 6508 atau IP67. Hanya kode dan nama; isi standar tidak disimpan di sini.')
    name_id = fields.Char('Nama Singkat', required=True)
    issuer = fields.Char('Penerbit')
    kind = fields.Selection([('issuer', 'Penerbit standar'), ('method', 'Metode uji'), ('product', 'Standar produk'), ('safety', 'Keselamatan'),
                             ('ingress', 'Perlindungan debu & air'), ('certification', 'Sertifikasi'), ('accreditation', 'Akreditasi'),
                             ('conversion', 'Tabel konversi'), ('management', 'Sistem manajemen')], 'Jenis', required=True, default='method',
                            help='Akreditasi seperti KAN dan ISO/IEC 17025 melekat pada laboratorium atau sertifikat kalibrasinya, bukan pada alat.')
    active = fields.Boolean(default=True)

    @api.depends('code', 'name_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.code} — {rec.name_id}' if rec.name_id and rec.name_id != rec.code else rec.code or ''

    def _pi_terms(self):
        return [self.code, *super()._pi_terms()]

    @api.depends('code')
    def _compute_search_key(self):
        super()._compute_search_key()
