from unittest import SkipTest

from odoo.tests import tagged

from . import test_merge


@tagged('post_install', '-at_install')
class TestCatalogMerge(test_merge.TestProductMerge):
    """Katalog instrumen ikut pindah saat produk atau kategori digabung."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pi.product.capability' not in cls.env:
            raise SkipTest('Katalog instrumen tidak terpasang')
        cls.pressure = cls.env['pi.measurement.parameter'].search([('code', '=', 'pressure')])
        cls.temperature = cls.env['pi.measurement.parameter'].search([('code', '=', 'temperature')])

    def cap(self, product, parameter, high, **vals):
        return self.env['pi.product.capability'].create({
            'product_tmpl_id': product.id, 'parameter_id': parameter.id, 'unit_id': parameter.default_unit_id.id, 'range_max': high, **vals})

    def merge_categories(self, winner, loser):
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create(
            {'kind': 'category', 'category_a_id': winner.id, 'category_b_id': loser.id, 'keep': 'a'})
        self.assertFalse(wizard.blocker)
        wizard.action_merge()
        self.assertEqual((loser.active, loser.merged_into_id), (False, winner))

    def test_capabilities_and_catalog_lists_follow_the_product(self):
        kept = self.cap(self.a, self.pressure, 10, is_primary=True)
        moved = self.cap(self.b, self.temperature, 60, is_primary=True, product_id=self.b.product_variant_id.id)
        twin = self.cap(self.b, self.pressure, 10)
        industry = self.env['res.partner.industry'].create({'name': 'Kvartal Industri'})
        extra = self.env['product.category'].create({'name': 'Kvartal Sekunder'})
        self.b.write({'pi_industry_ids': [(4, industry.id)], 'pi_secondary_categ_ids': [(4, extra.id)]})
        self.merge()
        self.assertEqual(self.a.pi_capability_ids, kept | moved)
        self.assertEqual((moved.product_id, moved.is_primary, kept.is_primary), (self.a.product_variant_id, False, True))
        self.assertEqual(twin.product_tmpl_id, self.b, 'baris yang sama tidak digandakan')
        self.assertEqual((self.a.pi_industry_ids, self.a.pi_secondary_categ_ids), (industry, extra))

    def test_presets_synonyms_and_secondary_category_follow_the_category(self):
        keep, twin = self.env['product.category'].create([{'name': 'Kvartal Tekan', 'synonyms': 'kvartal satu'}, {'name': 'Kvartal Tekann', 'synonyms': 'kvartal dua'}])
        preset = self.env['pi.capability.preset'].create({'category_id': twin.id, 'parameter_id': self.pressure.id})
        self.a.pi_secondary_categ_ids = twin
        self.merge_categories(keep, twin)
        self.assertEqual((preset.category_id, self.a.pi_secondary_categ_ids), (keep, keep))
        for word in ('Kvartal Tekan', 'kvartal satu', 'Kvartal Tekann', 'kvartal dua'):
            self.assertEqual(self.env['product.category']._pi_same_terms([word]), keep, word)

    def test_seed_after_a_builtin_category_was_merged(self):
        Category = self.env['product.category']
        builtin, child = (Category.search([('code', '=', code)]) for code in ('pressure_vacuum', 'pressure_gauge'))
        mine, Preset = Category.create({'name': 'Kvartal Tekanan'}), self.env['pi.capability.preset']
        if not Preset.search([('category_id', '=', child.id)]) or not Preset.search([('category_id', '=', builtin.id)]):
            Preset.create({'category_id': builtin.id, 'parameter_id': self.temperature.id})
        self.merge_categories(mine, builtin)
        self.assertEqual(child.parent_id, mine)
        child.unlink()
        count = Category.with_context(active_test=False).search_count([])
        report = self.env['pi.catalog.seed']._run()
        self.assertEqual(report['Kategori']['created'], 1)
        self.assertEqual(Category.with_context(active_test=False).search_count([]), count + 1)
        self.assertEqual(Category.search([('code', '=', 'pressure_gauge')]).parent_id, mine, 'anak baru masuk ke kategori penggantinya')
        self.assertFalse(Preset.search([('category_id', '=', builtin.id)]), 'kategori yang diarsipkan tidak diisi lagi')
