"""Baris siap isi per kategori. Memudahkan, tidak membatasi: baris yang tidak dipakai boleh dihapus."""
from odoo import fields, models

from odoo.addons.clickerp_pi_measure.models.seed import read_rows

KINDS = {'testing_equipment': 'testing', 'ndt': 'testing', 'analytical_instruments': 'analysis'}


class CapabilityPreset(models.Model):
    _name = 'pi.capability.preset'
    _description = 'Baris Siap Isi per Kategori'
    _order = 'category_id, sequence, id'

    category_id = fields.Many2one('product.category', 'Kategori', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer('Urutan', default=10)
    parameter_id = fields.Many2one('pi.measurement.parameter', 'Parameter', required=True, ondelete='cascade', domain=[('is_group', '=', False)])
    parameter_scale_ids = fields.Many2many(related='parameter_id.scale_ids', string='Skala Parameter')
    unit_id = fields.Many2one('pi.measurement.unit', 'Satuan', ondelete='restrict', domain="[('scale_id', 'in', parameter_scale_ids)]")
    kind = fields.Selection([('measurement', 'Mengukur'), ('testing', 'Menguji'), ('analysis', 'Menganalisis')], 'Jenis', required=True, default='measurement')

    _parameter_once = models.Constraint('unique(category_id, parameter_id)', 'Parameter ini sudah disiapkan untuk kategori tersebut.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.category_id.name}: {rec.parameter_id.name_id}'


class CatalogSeed(models.AbstractModel):
    _inherit = 'pi.catalog.seed'

    def _steps(self):
        return [*super()._steps(), ('Preset kemampuan', self._seed_presets)]

    def _seed_presets(self):
        """Hanya kategori yang belum punya preset sama sekali, supaya yang dihapus Admin Produk tidak muncul lagi."""
        Preset = self.env['pi.capability.preset']
        categories, parameters, units = (self._by_code(m) for m in ('product.category', 'pi.measurement.parameter', 'pi.measurement.unit'))
        done = set(Preset.search([]).category_id.ids)
        roots, vals_list, unchanged = {}, [], 0
        for row in read_rows('categories.csv'):
            roots[row['code']] = roots.get(row['parent'], row['parent']) or row['code']
            entries = [entry.split('@') for entry in filter(None, row['preset'].split(';'))]
            category = categories[row['code']]
            if category.id in done:
                unchanged += len(entries)
                continue
            vals_list += [{'category_id': category.id, 'sequence': (position + 1) * 10, 'parameter_id': parameters[parameter].id, 'unit_id': units[unit].id,
                           'kind': KINDS.get(roots[row['code']], 'measurement')} for position, (parameter, unit) in enumerate(entries)]
        Preset.create(vals_list)
        return {'created': len(vals_list), 'filled': 0, 'unchanged': unchanged}
