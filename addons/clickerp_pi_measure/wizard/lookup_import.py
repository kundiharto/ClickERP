"""Impor tabel konversi kekerasan dari salinan standar berlisensi milik pengguna. Modul ini tidak membawa isi tabel apa pun."""
from collections import defaultdict

from odoo import fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.product import PRODUCT_ADMIN

from ..lib.tabular import TableError, read_table
from ..lib.terms import plain_text

HEADER = ('standard_code', 'edition_year', 'material_group', 'source_scale', 'target_scale', 'license_ref', 'is_approximate', 'source_value', 'target_value')
YES = {'', '1', 'true', 'ya', 'yes', 'benar'}


class LookupImport(models.TransientModel):
    _name = 'pi.measurement.lookup.import'
    _description = 'Impor Tabel Konversi Kekerasan'

    file = fields.Binary('Berkas CSV atau XLSX', required=True)
    filename = fields.Char()
    license_confirmed = fields.Boolean('Saya memiliki salinan berlisensi dari standar ini',
                                       help='Isi ASTM E140, ISO 18265, dan sejenisnya berhak cipta. Tabel ini disimpan di database Anda saja.')
    replace_existing = fields.Boolean('Ganti Tabel Lama', help='Tabel lama dengan standar, edisi, material, dan skala yang sama diarsipkan.')

    def _parse(self):
        """Mengembalikan {(standar, edisi, material, asal, tujuan): {'license': str, 'points': [(a, b)]}}; satu kesalahan membatalkan semuanya."""
        try:
            rows = read_table(self.file.content if self.file else b'', self.filename)
        except TableError as error:
            raise UserError(str(error)) from error
        if not rows or tuple(plain_text(c).replace(' ', '_') for c in rows[0] if c) != HEADER:
            raise UserError(self.env._('Baris pertama harus persis seperti templat: %s.', ', '.join(HEADER)))
        if len(rows) < 2:
            raise UserError(self.env._('Berkas ini baru berisi judul kolom. Isi barisnya dari salinan standar Anda.'))
        scales = {}
        for scale in self.env['pi.measurement.scale'].search([('basis', '=', 'empirical')]):
            for name in (scale.code, scale.base_unit_id.symbol, scale.code.removeprefix('hardness_')):
                scales[plain_text(name)] = scale
        tables, problems = defaultdict(lambda: {'license': '', 'points': {}}), []
        for line, row in enumerate(rows[1:], 2):
            data = dict(zip(HEADER, [*row, *[''] * len(HEADER)]))
            try:
                source, target = (scales.get(plain_text(data[k])) for k in ('source_scale', 'target_scale'))
                if not source or not target:
                    raise ValueError(self.env._('skala "%s" tidak dikenal', data['target_scale'] if source else data['source_scale']))
                if not all(data[k] for k in ('standard_code', 'material_group', 'license_ref')):
                    raise ValueError(self.env._('kode standar, kelompok material, dan bukti lisensi wajib diisi'))
                if plain_text(data['is_approximate']) not in YES:
                    raise ValueError(self.env._('is_approximate harus true, karena konversi empiris selalu perkiraan'))
                year = int(float(data['edition_year']))
                if not 1900 <= year <= 2100:
                    raise ValueError(self.env._('tahun edisi tidak wajar'))
                a, b = (float(data[k].replace(',', '.')) for k in ('source_value', 'target_value'))
                if a != a or b != b or abs(a) > 1e6 or abs(b) > 1e6:
                    raise ValueError(self.env._('nilai tidak wajar'))
                table = tables[data['standard_code'], year, data['material_group'], source, target]
                if a in table['points']:
                    raise ValueError(self.env._('nilai asal %s ditulis dua kali', data['source_value']))
                table['points'][a] = b
                table['license'] = data['license_ref']
            except ValueError as error:
                text = str(error)
                problems.append(self.env._('Baris %(n)s: %(e)s', n=line, e=self.env._('angka tidak terbaca') if 'could not convert' in text else text))
        for key, table in tables.items():
            if len(table['points']) < 2:
                problems.append(self.env._('%(a)s ke %(b)s: perlu paling sedikit dua titik', a=key[3].name_id, b=key[4].name_id))
        if problems:
            more = self.env._('\n…dan %s masalah lain.', len(problems) - 10) if len(problems) > 10 else ''
            raise UserError(self.env._('Tidak ada yang diimpor. Perbaiki dulu:\n%s', '\n'.join(problems[:10])) + more)
        return tables

    def action_import(self):
        self.ensure_one()
        if not self.env.user.has_group(PRODUCT_ADMIN):
            raise AccessError(self.env._('Impor tabel hanya untuk Admin Produk.'))
        if not self.license_confirmed:
            raise UserError(self.env._('Centang pernyataan lisensi dulu. Isi tabel standar berhak cipta.'))
        Lookup = self.env['pi.measurement.lookup']
        done = Lookup.browse()
        for (standard, year, material, source, target), table in self._parse().items():
            existing = Lookup.search([('standard_code', '=', standard), ('edition_year', '=', year), ('material_group', '=', material),
                                      ('source_scale_id', '=', source.id), ('target_scale_id', '=', target.id)])
            if existing:
                if {p.source_value: p.target_value for p in existing.point_ids} == table['points']:
                    done |= existing   # berkas yang sama diimpor lagi: tidak ada yang berubah
                    continue
                if not self.replace_existing:
                    raise UserError(self.env._('Tabel "%s" sudah ada dengan isi berbeda. Centang "Ganti Tabel Lama" bila memang ingin diganti.', existing[0].display_name))
                existing.write({'active': False})
                existing.flush_recordset()   # indeks uniknya hanya memandang tabel aktif
            done |= Lookup.create({
                'standard_code': standard, 'edition_year': year, 'material_group': material, 'source_scale_id': source.id, 'target_scale_id': target.id,
                'license_ref': table['license'], 'point_ids': [(0, 0, {'source_value': a, 'target_value': b}) for a, b in sorted(table['points'].items())]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tabel yang diimpor'), 'res_model': 'pi.measurement.lookup',
                'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', done.ids)]}
