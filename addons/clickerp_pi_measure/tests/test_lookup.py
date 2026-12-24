"""Tabel empiris. Semua angka di sini BUATAN (test_only), bukan dari ASTM E140 atau ISO 18265."""
import io

from openpyxl import Workbook

from odoo.addons.clickerp_pi_measure.lib.engine import ConversionError
from odoo.addons.clickerp_pi_measure.wizard.lookup_import import HEADER
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes

from .common import MeasureCommon

POINTS = [(10, 111), (20, 222), (30, 444)]


@tagged('post_install', '-at_install')
class TestLookup(MeasureCommon):

    def _csv(self, rows=None, header=HEADER, **over):
        base = {'standard_code': 'UJI-1', 'edition_year': '2001', 'material_group': 'Material Uji', 'source_scale': 'HRC', 'target_scale': 'HV',
                'license_ref': 'LIS-UJI', 'is_approximate': 'true', **over}
        lines = [','.join(header)]
        for a, b in rows if rows is not None else POINTS:
            lines.append(','.join(str(v) for v in [*base.values(), a, b]))
        return '\n'.join(lines).encode()

    def _import(self, content, filename='uji.csv', user=None, confirmed=True, **vals):
        wizard = self.env['pi.measurement.lookup.import'].with_user(user or self.admin_product).create({
            'file': BinaryBytes(content), 'filename': filename, 'license_confirmed': confirmed, **vals})
        wizard.action_import()
        return self.env['pi.measurement.lookup'].search([('standard_code', '=', 'UJI-1')])

    def test_without_a_table_the_reason_is_helpful(self):
        with self.assertRaises(ConversionError) as ctx:
            self.convert(45, 'hrc', 'hv')
        self.assertEqual(ctx.exception.code, 'lookup_missing')
        self.assertIn('salinan berlisensi', str(ctx.exception))

    def test_synthetic_table_is_only_used_by_tests(self):
        self.env['pi.measurement.lookup'].create({
            'standard_code': 'UJI-0', 'edition_year': 2001, 'material_group': 'Uji', 'license_ref': '-', 'test_only': True,
            'source_scale_id': self.scale('hardness_hrc').id, 'target_scale_id': self.scale('hardness_hv').id,
            'point_ids': [(0, 0, {'source_value': a, 'target_value': b}) for a, b in POINTS]})
        with self.assertRaises(ConversionError):
            self.convert(15, 'hrc', 'hv')
        result = self.unit('hrc').with_context(pi_test_lookup=True)._convert(15, self.unit('hv'))
        self.assertEqual((result['value'], result['is_approximate']), (166.5, True))

    def test_import_csv_then_convert(self):
        table = self._import(self._csv())
        self.assertEqual((table.point_count, table.is_approximate), (3, True))
        self.assertTrue(self.convert(25, 'hrc', 'hv')['is_approximate'])
        with self.assertRaises(ConversionError) as ctx:
            self.convert(31, 'hrc', 'hv')
        self.assertEqual(ctx.exception.code, 'out_of_range')

    def test_import_xlsx(self):
        book = Workbook()
        book.active.append(list(HEADER))
        for a, b in POINTS:
            book.active.append(['UJI-1', 2001, 'Material Uji', 'HRC', 'HV', 'LIS', True, a, b])
        stream = io.BytesIO()
        book.save(stream)
        self.assertEqual(self._import(stream.getvalue(), 'uji.xlsx').point_count, 3)

    def test_same_file_twice_is_harmless_and_changes_need_confirmation(self):
        table = self._import(self._csv())
        self.assertEqual(self._import(self._csv()), table)
        changed = self._csv(rows=[(10, 1), (20, 2)])
        with self.assertRaises(UserError):
            self._import(changed)
        replaced = self._import(changed, replace_existing=True)
        self.assertEqual(replaced.point_count, 2)
        self.assertFalse(table.active)

    def test_bad_files_import_nothing(self):
        bad = {
            'lisensi kosong': self._csv(license_ref=''), 'bukan perkiraan': self._csv(is_approximate='false'), 'skala asing': self._csv(source_scale='XYZ'),
            'nilai ganda': self._csv(rows=[(10, 1), (10, 2)]), 'bukan angka': self._csv(rows=[(10, 'abc'), (20, 2)]), 'satu titik': self._csv(rows=[(10, 1)]),
            'rumus': self._csv(rows=[(10, '=1+1'), (20, 2)]), 'judul salah': self._csv(header=('a', 'b')), 'templat kosong': self._csv(rows=[]),
            'beda besaran': self._csv(target_scale='Shore A'),
        }
        for label, content in bad.items():
            with self.subTest(label), self.assertRaises(Exception) as ctx, self.env.cr.savepoint():
                self._import(content)
            self.assertIsInstance(ctx.exception, UserError, label)
        for name in ('uji.exe', 'uji.xlsx'):
            with self.subTest(name), self.assertRaises(UserError):
                self._import(b'bukan berkas excel', name)
        self.assertFalse(self.env['pi.measurement.lookup'].search([('standard_code', '=', 'UJI-1')]))

    def test_license_and_role_are_required(self):
        with self.assertRaises(UserError):
            self._import(self._csv(), confirmed=False)
        with self.assertRaises(AccessError):
            self._import(self._csv(), user=self.buyer)

    def test_template_matches_the_importer_and_is_empty(self):
        with file_open('clickerp_pi_measure/static/template/templat_konversi_kekerasan.csv') as handle:
            lines = handle.read().strip().splitlines()
        self.assertEqual([tuple(lines[0].split(',')), len(lines)], [HEADER, 1])
