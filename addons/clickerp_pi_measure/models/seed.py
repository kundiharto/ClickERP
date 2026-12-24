"""Isi master lengkap, sekali jalan dan idempoten.

Aturannya satu: yang belum ada dibuat, yang masih kosong diisi, dan yang sudah diisi orang TIDAK PERNAH ditimpa."""
import csv
import itertools
from decimal import Decimal

from odoo import api, models
from odoo.tools import file_open

from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib.terms import normalized, split_terms

FOLDER = 'clickerp_pi_measure/data/seed/'
STRATEGY = {'L': 'linear_factor', 'A': 'affine_offset', 'F': 'named_formula'}
METAL_HARDNESS = ('hardness_hrc', 'hardness_hrb', 'hardness_hra', 'hardness_hv', 'hardness_hbw', 'hardness_hk', 'hardness_hld')
HARDNESS_REASON = ('Skala kekerasan memakai cara tekan yang berbeda, jadi konversinya hanya perkiraan menurut tabel standar. '
                   'Bandingkan produk pada skala yang sama bila memungkinkan.')


def read_rows(name):
    with file_open(FOLDER + name, 'r') as handle:
        lines = [line for line in handle if not line.startswith('#')]
    return list(csv.DictReader(lines, delimiter='|', quoting=csv.QUOTE_NONE))


def number(text):
    """'5/9' atau '0.0254'. Hanya angka dan satu garis bagi."""
    top, _, bottom = (text or '0').partition('/')
    return float(Decimal(top) / Decimal(bottom)) if bottom else float(top)


class CatalogSeed(models.AbstractModel):
    _name = 'pi.catalog.seed'
    _description = 'Pengisi Master Katalog'

    @api.model
    def _run(self):
        """Mengembalikan {'Kategori': {'created': n, 'filled': n, 'unchanged': n}, ...}."""
        self = self.sudo().with_context(active_test=False, tracking_disable=True, lang=None)
        report = {}
        for label, step in self._steps():
            report[label] = step()
        return report

    def _steps(self):
        return [
            ('Skala', self._seed_scales), ('Satuan', self._seed_units), ('Hubungan antar-skala', self._seed_links),
            ('Metode', self._seed_methods), ('Parameter', self._seed_parameters), ('Industri', self._seed_industries),
            ('Material', lambda: self._seed_tree('pi.material', 'materials.csv')),
            ('Aplikasi', lambda: self._seed_tree('pi.application', 'applications.csv')),
            ('Standar', self._seed_standards), ('Kategori', self._seed_categories),
        ]

    # ------------------------------------------------------------------ alat
    def _upsert(self, model, code, vals, adopt=None):
        """Cari menurut kode, lalu `adopt`. Mengembalikan (rekaman, 'created' | 'filled' | 'unchanged')."""
        Model = internal(self.env[model])
        record = Model.search([('code', '=', code)], limit=1) or (internal(adopt) if adopt else Model)
        vals = {k: v for k, v in vals.items() if v not in (None, '', False)}
        if not record:
            return Model.create(dict(vals, code=code)), 'created'
        # angka, centang, dan pilihan selalu berisi, jadi hanya teks dan relasi yang bisa disebut masih kosong
        missing = {k: v for k, v in dict(vals, code=code).items()
                   if record._fields[k].type not in ('boolean', 'float', 'integer') and not record[k]}
        if missing:
            record.write(missing)
        return record, 'filled' if missing else 'unchanged'

    def _count(self, results):
        report = {'created': 0, 'filled': 0, 'unchanged': 0}
        for outcome in results:
            report[outcome] += 1
        return report

    @staticmethod
    def _current(record):
        """Data yang sudah digabung diwakili penggantinya, supaya isi baru tidak masuk ke data yang diarsipkan."""
        while 'merged_into_id' in record._fields and record.merged_into_id:
            record = record.merged_into_id
        return record

    def _by_code(self, model):
        return {rec.code: self._current(rec) for rec in self.env[model].search([('code', '!=', False)])}

    @staticmethod
    def _synonyms(row):
        return '\n'.join(split_terms(row.get('synonyms')))

    # ------------------------------------------------------------------ langkah
    def _seed_scales(self):
        return self._count(self._upsert('pi.measurement.scale', r['code'], {
            'dimension': r['dimension'], 'basis': r['basis'], 'name_id': r['name_id'], 'name_en': r['name_en'], 'note': r['note'],
            'has_minimum': bool(r['min']), 'minimum': number(r['min'])})[1] for r in read_rows('scales.csv'))

    def _seed_units(self):
        scales, outcomes, order = self._by_code('pi.measurement.scale'), [], {}
        for r in read_rows('units.csv'):
            order[r['scale']] = order.get(r['scale'], 0) + 10
            strategy = STRATEGY[r['strategy']]
            outcomes.append(self._upsert('pi.measurement.unit', r['code'], {
                'symbol': r['symbol'], 'scale_id': scales[r['scale']].id, 'name_id': r['name_id'], 'name_en': r['name_en'], 'sequence': order[r['scale']],
                'strategy': strategy, 'factor': number(r['factor']) or 1.0, 'offset': number(r['offset']), 'formula': r['formula'],
                'reference': r['reference'], 'synonyms': '\n'.join(split_terms(r['aliases']))})[1])
        units = self._by_code('pi.measurement.unit')
        for r in read_rows('scales.csv'):
            if not scales[r['code']].base_unit_id:
                scales[r['code']].base_unit_id = units[r['base']]
        return self._count(outcomes)

    def _seed_links(self):
        Link, scales = self.env['pi.measurement.scale.link'], self._by_code('pi.measurement.scale')
        wanted = [(r['a'], r['b'], 'non_convertible_basis_locked', r['reason']) for r in read_rows('locks.csv')]
        wanted += [(a, b, 'lookup_table', HARDNESS_REASON) for a, b in [*itertools.combinations(METAL_HARDNESS, 2), ('hardness_shore_a', 'hardness_shore_d')]]
        outcomes = []
        for a, b, strategy, reason in wanted:
            exists = Link._between(scales[a], scales[b])
            if not exists:
                Link.create({'scale_a_id': scales[a].id, 'scale_b_id': scales[b].id, 'strategy': strategy, 'reason': reason})
            outcomes.append('unchanged' if exists else 'created')
        return self._count(outcomes)

    def _seed_methods(self):
        return self._count(self._upsert('pi.measurement.method', r['code'], {
            'name_id': r['name_id'], 'name_en': r['name_en'], 'synonyms': self._synonyms(r)})[1] for r in read_rows('methods.csv'))

    def _seed_parameters(self):
        scales, units, methods = (self._by_code(m) for m in ('pi.measurement.scale', 'pi.measurement.unit', 'pi.measurement.method'))
        known, outcomes = {}, []
        for position, r in enumerate(read_rows('parameters.csv')):
            vals = {'name_id': r['name_id'], 'name_en': r['name_en'], 'synonyms': self._synonyms(r), 'description': r['description'],
                    'is_group': not r['scales'], 'parent_id': known[r['parent']].id if r['parent'] else False, 'sequence': position + 1,
                    'scale_ids': [(6, 0, [scales[s].id for s in r['scales'].split(';')])] if r['scales'] else False,
                    'default_unit_id': units[r['unit']].id if r['unit'] else False,
                    'default_method_id': methods[r['method']].id if r['method'] else False}
            known[r['code']], outcome = self._upsert('pi.measurement.parameter', r['code'], vals)
            outcomes.append(outcome)
        return self._count(outcomes)

    def _seed_tree(self, model, filename):
        known, outcomes = {}, []
        for r in read_rows(filename):
            known[r['code']], outcome = self._upsert(model, r['code'], {
                'name_id': r['name_id'], 'name_en': r['name_en'], 'synonyms': self._synonyms(r),
                'parent_id': known[r['parent']].id if r['parent'] else False})
            outcomes.append(outcome)
        return self._count(outcomes)

    def _seed_standards(self):
        return self._count(self._upsert('pi.standard', r['code'], {
            'name_id': r['name_id'], 'issuer': r['issuer'], 'kind': r['kind'], 'synonyms': self._synonyms(r)})[1] for r in read_rows('standards.csv'))

    def _adopt(self, model, row):
        """Data yang sudah ada dan maksudnya sama: menurut ID bawaannya, lalu menurut nama persis yang belum berkode."""
        if row.get('xmlid'):
            found = self.env.ref(row['xmlid'], raise_if_not_found=False)
            if found and not found.code:
                return found
        names = normalized([row['name_id'], row['name_en']])
        found = self.env[model].search([('code', '=', False)]).filtered(lambda rec: set(normalized([rec.name, rec.name_en])) & set(names))
        return found[:1]

    def _seed_industries(self):
        known, outcomes = {}, []
        for r in read_rows('industries.csv'):
            known[r['code']], outcome = self._upsert('res.partner.industry', r['code'], {
                'name': r['name_id'], 'name_id': r['name_id'], 'name_en': r['name_en'], 'synonyms': self._synonyms(r),
                'parent_id': known[r['parent']].id if r['parent'] else False}, adopt=self._adopt('res.partner.industry', r))
            outcomes.append(outcome)
        return self._count(outcomes)

    def _seed_categories(self):
        known, outcomes = {}, []
        for r in read_rows('categories.csv'):
            adopted = self._adopt('product.category', r)
            vals = {'name': r['name_id'], 'name_en': r['name_en'], 'synonyms': self._synonyms(r)}
            existing = adopted or self.env['product.category'].search_count([('code', '=', r['code'])], limit=1)
            if not existing and r['parent']:   # kategori yang sudah ada tidak dipindah: akun dan aturannya mungkin menurun dari induknya
                vals['parent_id'] = known[r['parent']].id
            record, outcome = self._upsert('product.category', r['code'], vals, adopt=adopted)
            known[r['code']] = self._current(record)
            outcomes.append(outcome)
        return self._count(outcomes)
