from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

from .common import CapabilityCommon


@tagged('post_install', '-at_install')
class TestCapability(CapabilityCommon):

    def test_one_instrument_many_parameters(self):
        """Moisture meter serbaguna: kadar air, suhu, kelembapan, titik embun, masing-masing dengan satuan dan akurasinya sendiri."""
        product = self.make_product('Moisture Meter Serbaguna Contoh', categ_id=self.category('material_moisture_meter').id)
        self.cap(product, 'moisture_content', 5, 40, 'mc', is_primary=True, accuracy_abs=0.5)
        self.cap(product, 'temperature', -20, 60, 'celsius')
        self.cap(product, 'relative_humidity', 0, 100, 'rh')
        self.cap(product, 'dew_point', -30, 50, 'celsius')
        rows = product.pi_capability_ids
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows.filtered('is_primary').parameter_id.code, 'moisture_content')
        self.assertEqual(rows.filtered(lambda r: r.parameter_id.code == 'temperature').base_min, 253.15)
        self.assertEqual(rows.filtered('is_primary').range_text, '5–40 %MC')

    def test_unit_must_fit_the_parameter(self):
        product = self.make_product()
        with self.assertRaisesRegex(ValidationError, 'Tekanan'):
            self.cap(product, 'pressure', 0, 10, 'celsius')

    def test_order_and_physical_limits(self):
        product = self.make_product()
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.cap(product, 'temperature', 60, -20, 'celsius')
        with self.assertRaisesRegex(ValidationError, 'batas fisik'):
            self.cap(product, 'temperature', -300, 20, 'celsius')
        self.cap(product, 'temperature', -273.15, 20, 'celsius')

    def test_empty_range_is_not_zero(self):
        product = self.make_product()
        blank = self.cap(product, 'temperature')
        self.assertFalse(blank.range_filled)
        self.assertEqual(blank.range_text, '')
        open_ended = self.cap(product, 'mass', None, 220, 'g', min_unbounded=True)
        self.assertEqual(open_ended.range_text, '≤ 220 g')

    def test_decreasing_formula_keeps_low_below_high(self):
        row = self.cap(self.make_product(), 'density', 10, 70, 'api', max_unbounded=True)
        self.assertEqual((row.base_max, row.base_min_open, row.base_max_open), (1.0, True, False))

    def test_accuracy_in_base_unit_ignores_offset(self):
        row = self.cap(self.make_product(), 'temperature', 0, 100, 'celsius', accuracy_abs=1.8, accuracy_unit_id=self.unit('fahrenheit').id, resolution=0.1)
        self.assertEqual((row.accuracy_base, row.resolution_base), (1.0, 0.1))
        self.assertEqual(row.accuracy_text, '±1,8 °F')
        row.write({'accuracy_abs': 0, 'accuracy_rel_pct': 0.5, 'accuracy_rel_basis': 'reading', 'accuracy_digits': 2})
        self.assertEqual(row.accuracy_text, '±(0,5% pembacaan + 2 digit)')

    @mute_logger('odoo.sql_db')
    def test_only_one_primary_and_no_twins(self):
        product = self.make_product()
        self.cap(product, 'temperature', 0, 100, 'celsius', is_primary=True)
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.cap(product, 'relative_humidity', 0, 100, is_primary=True)
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.cap(product, 'temperature', 0, 100, 'celsius')
        self.cap(product, 'temperature', 0, 100, 'celsius', method_id=self.env['pi.measurement.method'].search([('code', '=', 'infrared')]).id)

    def test_used_unit_cannot_change_its_meaning(self):
        unit = self.unit('bar')
        self.cap(self.make_product(), 'pressure', 0, 10, 'bar')
        with self.assertRaises(UserError):
            unit.with_user(self.admin_product).write({'factor': 99999})
        unit.with_user(self.admin_product).write({'name_en': 'bar (gauge unspecified)', 'factor': unit.factor})
        with self.assertRaises(UserError):
            self.scale('pressure').with_user(self.admin_product).write({'base_unit_id': self.unit('psi').id})

    def test_changes_raise_the_spec_revision_once(self):
        product = self.make_product()
        before = product.pi_spec_revision
        row = self.cap(product, 'temperature', 0, 100, 'celsius')
        self.assertEqual(product.pi_spec_revision, before + 1)
        row.with_user(self.buyer).write({'range_max': 120, 'accuracy_abs': 1})
        self.assertEqual(product.pi_spec_revision, before + 2)
        self.cap(product, 'relative_humidity')
        self.assertEqual(product.pi_spec_revision, before + 2, 'baris yang masih kosong bukan perubahan spesifikasi')

    def test_rights(self):
        product = self.make_product()
        with self.assertRaises(AccessError):
            self.cap(product, 'temperature', 0, 100, user=self.sales)
        row = self.cap(product, 'temperature', 0, 100)
        self.assertEqual(row.with_user(self.sales).range_text, '0–100 °C')
        self.assertLessEqual({'pi.product.capability', 'pi.capability.preset'}, WRITE_DENIED_MODELS)

    def test_other_company_is_invisible(self):
        other = self.env['res.company'].create({'name': 'PT Lain Contoh'})
        product = self.make_product('Alat Perusahaan Lain', company_id=other.id)
        row = self.env['pi.product.capability'].sudo().create({'product_tmpl_id': product.id, 'parameter_id': self.parameter('temperature').id,
                                                              'unit_id': self.unit('celsius').id, 'range_max': 50})
        self.assertFalse(self.env['pi.product.capability'].with_user(self.sales).search([('id', '=', row.id)]))
        self.assertNotIn(product.product_variant_id, self.found(self.search_range('temperature', 0, 50, 'celsius')))
