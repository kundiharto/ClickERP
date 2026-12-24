from collections import defaultdict

from odoo.tests import tagged

from .common import MeasureCommon

MODELS = ['pi.measurement.scale', 'pi.measurement.unit', 'pi.measurement.scale.link', 'pi.measurement.method', 'pi.measurement.parameter', 'pi.material',
          'pi.application', 'pi.standard', 'res.partner.industry', 'product.category']


@tagged('post_install', '-at_install')
class TestSeed(MeasureCommon):

    def _snapshot(self):
        out = {}
        for model in MODELS:
            records = self.env[model].with_context(active_test=False).search([])
            names = [n for n, f in records._fields.items() if f.store and f.type in ('char', 'text', 'float', 'many2one', 'many2many', 'boolean', 'selection')]
            out[model] = {r['id']: r for r in records.read(names)}
        return out

    def test_running_twice_changes_nothing(self):
        before = self._snapshot()
        report = self.env['pi.catalog.seed']._run()
        self.assertEqual(self._snapshot(), before)
        for label, count in report.items():
            self.assertEqual((count['created'], count['filled']), (0, 0), label)

    def test_scope_of_the_seed(self):
        count = self.env['pi.measurement.parameter'].search_count
        self.assertGreaterEqual(count([('is_group', '=', False)]), 60)
        self.assertGreaterEqual(self.env['product.category'].search_count([('code', '!=', False)]), 200)
        self.assertGreaterEqual(self.env['res.partner.industry'].search_count([('code', '!=', False)]), 20)
        codes = set(self.env['pi.standard'].search([]).mapped('code'))
        self.assertLessEqual({'ISO', 'ASTM', 'SNI', 'EN', 'JIS', 'IP', 'CE', 'ATEX', 'KAN', 'ISO/IEC 17025'}, codes)

    def test_categories_are_two_to_three_levels_deep(self):
        for category in self.env['product.category'].search([('code', '!=', False)]):
            self.assertLessEqual(len(category.parent_path.strip('/').split('/')), 3, category.complete_name)

    def test_no_synonym_points_to_two_categories_or_parameters(self):
        for model, domain in (('product.category', [('code', '!=', False)]), ('pi.measurement.parameter', []), ('res.partner.industry', [('code', '!=', False)])):
            owners = defaultdict(set)
            for rec in self.env[model].search(domain):
                for term in (rec.search_key or '').strip('|').split('|'):
                    owners[term].add(rec.code)
            self.assertEqual({t: c for t, c in owners.items() if len(c) > 1}, {}, model)

    def test_synonyms_lead_to_one_category(self):
        Category = self.env['product.category']
        for text in ('Manometer', 'gauge tekanan', 'Pressure Gauge'):
            found = Category._pi_same_terms([text])
            self.assertEqual(found.mapped('code'), ['pressure_gauge'], text)
        self.assertIn(self.category('pressure_gauge').id, [i for i, _n in Category.name_search('gauge tekanan')])

    def test_what_people_changed_is_kept(self):
        category = self.category('pressure_gauge')
        category.write({'name': 'Manometer Kita', 'synonyms': 'istilah sendiri', 'parent_id': False})
        scale_note = self.scale('pressure_ref')
        scale_note.note = 'Catatan sendiri'
        self.env['pi.catalog.seed']._run()
        self.assertEqual((category.name, category.synonyms, category.parent_id.id), ('Manometer Kita', 'istilah sendiri', False))
        self.assertEqual(scale_note.note, 'Catatan sendiri')

    def test_deleted_rows_come_back(self):
        self.category('barometer').unlink()
        self.assertEqual(self.env['pi.catalog.seed']._run()['Kategori']['created'], 1)

    def test_archived_rows_stay_archived(self):
        steel, parameter = (self.env[m].search([('code', '!=', False), *d], limit=1) for m, d in (
            ('pi.material', [('parent_id', '!=', False)]), ('pi.measurement.parameter', [('is_group', '=', True)])))
        (steel.parent_id | steel).active = parameter.active = False
        for count in self.env['pi.catalog.seed']._run().values():
            self.assertEqual((count['created'], count['filled']), (0, 0))
        self.assertFalse(steel.active or parameter.active)

    def test_existing_category_with_the_same_name_is_adopted_not_duplicated(self):
        self.category('barometer').unlink()
        mine = self.env['product.category'].create({'name': 'Barometer'})
        self.env['pi.catalog.seed']._run()
        self.assertEqual(self.category('barometer'), mine)
        self.assertFalse(mine.parent_id, 'kategori yang sudah ada tidak dipindah')

    def test_builtin_industries_are_reused(self):
        mining = self.env.ref('base.res_partner_industry_B')
        self.assertEqual((mining.code, mining.name), ('mining', 'Mining'))
        partner = self.env['res.partner'].create({'name': 'PT Tambang Contoh', 'industry_id': mining.id})
        self.env['pi.catalog.seed']._run()
        self.assertEqual(partner.industry_id, mining)
        self.assertEqual(self.env['res.partner.industry'].search_count([('search_key', 'like', '|pertambangan|')]), 1)

    def test_hardness_tables_ship_empty(self):
        self.assertFalse(self.env['pi.measurement.lookup'].with_context(active_test=False).search([('test_only', '=', False)]))
