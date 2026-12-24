from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import CapabilityCommon


@tagged('post_install', '-at_install')
class TestVariant(CapabilityCommon):
    """Satu seri pressure gauge: kemampuan bersama di seri, rentang berbeda di varian."""

    def setUp(self):
        super().setUp()
        self.series, self.variants = self.make_variants('Pressure Gauge Seri Contoh', ['0-10 bar', '0-16 bar', '0-100 psi'],
                                                        categ_id=self.category('pressure_gauge').id)
        self.base = self.cap(self.series, 'pressure', 0, 10, 'bar', is_primary=True)
        self.override = self.cap(self.series, 'pressure', 0, 16, 'bar', product_id=self.variants['0-16 bar'].id, overrides_id=self.base.id)
        self.psi = self.cap(self.series, 'pressure', 0, 100, 'psi', product_id=self.variants['0-100 psi'].id, overrides_id=self.base.id)

    def test_effective_rows_per_variant(self):
        self.assertEqual(self.variants['0-10 bar']._pi_effective_capabilities(), self.base)
        self.assertEqual(self.variants['0-16 bar']._pi_effective_capabilities(), self.override)
        self.assertEqual((self.base.mode, self.override.mode), ('base', 'override'))

    def test_variant_only_and_excluded_rows(self):
        shared = self.cap(self.series, 'temperature', -20, 60, 'celsius')
        extra = self.cap(self.series, 'vacuum', 1, 1000, 'mbar', product_id=self.variants['0-10 bar'].id)
        exclusion = self.cap(self.series, 'temperature', product_id=self.variants['0-16 bar'].id, overrides_id=shared.id, is_excluded=True)
        self.assertEqual(self.variants['0-10 bar']._pi_effective_capabilities(), self.base | shared | extra)
        self.assertEqual(self.variants['0-16 bar']._pi_effective_capabilities(), self.override)
        self.assertEqual((extra.mode, exclusion.mode), ('add', 'exclude'))

    def test_search_answers_per_variant(self):
        found = self.found(self.search_range('pressure', 0, 12, 'bar'))
        self.assertEqual(found, self.variants['0-16 bar'])
        self.assertEqual(self.found(self.search_range('pressure', 0, 6, 'bar')), self.series.product_variant_ids)
        self.assertEqual(self.found(self.search_range('pressure', 0, 145, 'psi')), self.variants['0-10 bar'] | self.variants['0-16 bar'])

    def test_broken_links_are_refused(self):
        other = self.make_product('Seri Lain')
        for vals in ({'product_id': other.product_variant_id.id}, {'overrides_id': self.base.id}, {'is_excluded': True},
                     {'product_id': self.variants['0-10 bar'].id, 'overrides_id': self.override.id}):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.cap(self.series, 'pressure', 0, 7, 'bar', **vals)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.cap(self.series, 'temperature', 0, 7, product_id=self.variants['0-10 bar'].id, overrides_id=self.base.id)

    def test_copying_the_series_does_not_copy_rows(self):
        self.assertFalse(self.series.copy().pi_capability_ids)
