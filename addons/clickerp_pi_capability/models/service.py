"""Pencarian kemampuan lintas satuan. Nilai dibandingkan dalam satuan dasar; basis yang berbeda tidak pernah disamakan diam-diam."""
from collections import defaultdict

from odoo import api, models

from odoo.addons.clickerp_pi_measure.lib.engine import ConversionError, range_to_base

from .capability import slack

STATUS_RANK = {'manufacturer_confirmed': 0, 'verified': 1, 'draft': 2}


class CapabilityService(models.AbstractModel):
    _name = 'pi.capability.service'
    _description = 'Pencarian Kemampuan Produk'

    @api.model
    def search_range(self, parameter_id, low=None, high=None, unit_id=None, match='covers', category_id=None, verified_only=False, limit=200):
        """match: 'covers' (alat mencakup seluruh rentang) atau 'overlaps' (beririsan). Batas yang kosong berarti tidak dipersoalkan.
        Mengembalikan {'results': [satu dict per varian], 'notes': [penjelasan untuk pengguna]}."""
        Capability = self.env['pi.product.capability']
        parameter = self.env['pi.measurement.parameter'].browse(parameter_id)
        unit = self.env['pi.measurement.unit'].browse(unit_id or [])
        if not unit and len(parameter.scale_ids) == 1:
            unit = parameter.default_unit_id
        common = [('parameter_id', '=', parameter.id), ('is_excluded', '=', False)]
        if verified_only:
            common.append(('tech_status', '!=', 'draft'))
        if category_id:
            common += ['|', ('product_tmpl_id.categ_id', 'child_of', category_id), ('product_tmpl_id.pi_secondary_categ_ids', 'child_of', category_id)]
        notes, exact = [], {}
        if not unit or (low is None and high is None):
            rows = Capability.search(common, limit=limit)
            if len(rows.scale_id) > 1:
                notes.append(self.env._('Hasil memuat beberapa basis atau skala. Lihat lencananya sebelum membandingkan angka.'))
        else:
            rows = Capability.browse()
            for scale in parameter.scale_ids:
                found, approximate = self._search_scale(common, scale, unit, low, high, match, limit, notes)
                rows |= found
                exact.update(dict.fromkeys(found.ids, not approximate))
        return {'results': self._per_variant(rows, unit, exact, notes)[:limit], 'notes': list(dict.fromkeys(notes))}

    def _search_scale(self, common, scale, unit, low, high, match, limit, notes):
        """(baris yang cocok di satu skala, apakah perbandingannya hanya perkiraan)."""
        Capability = self.env['pi.product.capability']
        in_scale = [*common, ('scale_id', '=', scale.id)]
        source, approximate = unit, False
        if scale != unit.scale_id:
            rows = Capability.search(in_scale, limit=limit)
            if not rows:
                return rows, False
            if unit.scale_id.basis == 'unspecified' and scale.basis in ('wet', 'dry'):
                notes.append(self.env._('Basis %s tidak disebut di pencarian, jadi semua basis ditampilkan. Periksa lencana basisnya.', unit.symbol))
                return rows, True
            try:
                low, high = (None if v is None else unit._convert(v, scale.base_unit_id)['value'] for v in (low, high))
            except ConversionError as error:
                notes.append(self.env._('%(n)s baris memakai %(s)s dan tidak dibandingkan. %(e)s', n=len(rows), s=scale.name_id, e=error))
                return Capability, False
            source, approximate = scale.base_unit_id, True
        try:
            known = [v for v in (low, high) if v is not None]
            bottom, top = range_to_base(min(known), max(known), source._spec())
        except ConversionError as error:
            notes.append(str(error))
            return Capability, False
        if len(known) == 1:   # satu batas saja: baris harus mencapai nilai itu
            bottom = top
        return Capability.search([*in_scale, ('range_filled', '=', True), *self._range_domain(bottom, top, match)], limit=limit), approximate

    @staticmethod
    def _range_domain(bottom, top, match):
        lowest, highest = (top, bottom) if match == 'overlaps' else (bottom, top)
        return ['|', ('base_min_open', '=', True), ('base_min', '<=', lowest + slack(lowest)),
                '|', ('base_max_open', '=', True), ('base_max', '>=', highest - slack(highest))]

    def _per_variant(self, rows, unit, exact, notes):
        replaced = defaultdict(set)   # baris seri → varian yang mengganti atau meniadakannya
        for override in self.env['pi.product.capability'].search([('overrides_id', 'in', rows.ids)]):
            replaced[override.overrides_id.id].add(override.product_id.id)
        results = []
        for row in rows:
            crossing = bool(unit.reference and row.unit_id.reference and unit.reference != row.unit_id.reference)
            if crossing and row.scale_id.note:
                notes.append(row.scale_id.note)
            for variant in (row.product_id or row.product_tmpl_id.product_variant_ids):
                if variant.active and variant.id not in replaced[row.id]:
                    results.append({
                        'product_id': variant.id, 'product_tmpl_id': row.product_tmpl_id.id, 'capability_id': row.id, 'range_text': row.range_text,
                        'accuracy_text': row.accuracy_text, 'basis': '' if row.scale_id.basis in (False, 'general') else row.unit_id.symbol,
                        'tech_status': row.tech_status, 'is_approximate': crossing or not exact.get(row.id, True), 'is_primary': row.is_primary})
        results.sort(key=lambda r: (r['is_approximate'], STATUS_RANK[r['tech_status']], not r['is_primary'], r['product_id']))
        return results
