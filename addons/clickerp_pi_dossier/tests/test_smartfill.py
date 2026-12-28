from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import DossierCommon

TEXT = """Rentang kecepatan udara: 0,4-60 m/s
Jenis probe\tBaling-baling
Atribut Tidak Ada: 12
Tingkat proteksi (IP): IP99"""


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestDossierSmartFill(DossierCommon):

    def test_parse_matches_masters_and_flags_unknowns(self):
        svc = self.env['clickerp.smartfill.service']
        res = svc.parse_text('pi.product.specs', TEXT)
        by_name = {r['cells']['name']['value']: r for r in res['rows']}
        speed = by_name['Rentang kecepatan udara']
        self.assertEqual(speed['cells']['attribute_id']['source'], 'lookup')
        self.assertEqual(speed['cells']['value']['parsed'], {'value_min': 0.4, 'value_max': 60.0})
        self.assertFalse(speed['skip'])
        self.assertTrue(by_name['Atribut Tidak Ada']['skip'])        # master tak dibuat otomatis
        self.assertTrue(by_name['Atribut Tidak Ada']['low'])
        self.assertTrue(by_name['Tingkat proteksi (IP)']['low'])               # pilihan tak dikenal → disorot, tidak ditulis

    def parse_speed(self, text):
        res = self.env['clickerp.smartfill.service'].parse_text('pi.product.specs', f'Rentang kecepatan udara: {text} m/s')
        return res['rows'][0]['cells']['value']

    def test_small_decimals_keep_their_size(self):
        cell = self.parse_speed('0,125-0,750')
        self.assertEqual((cell['parsed'], cell['confidence']), ({'value_min': 0.125, 'value_max': 0.75}, 'high'))

    def test_number_with_two_meanings_asks_to_be_checked(self):
        cell = self.parse_speed('0,5-1.500')                         # seribu lima ratus atau satu koma lima?
        self.assertEqual((cell['parsed'], cell['confidence']), ({'value_min': 0.5, 'value_max': 1500.0}, 'low'))
        self.assertIn('1.500', cell['note'])

    def test_apply_creates_and_updates_unverified_specs(self):
        product = self.make_air_product()
        svc = self.env['clickerp.smartfill.service'].with_user(self.buyer)
        res = svc.parse_text('pi.product.specs', TEXT)
        out = product.with_user(self.buyer).smartfill_apply('pi.product.specs', {'rows': [r for r in res['rows']], 'source_text': TEXT})
        self.assertEqual(out['created'], 2)
        self.assertEqual(out['skipped'], 2)
        spec = self.env['pi.product.spec'].search([('product_tmpl_id', '=', product.id), ('attribute_id', '=', self.attr_speed.id)])
        self.assertEqual((spec.value_min, spec.value_max, spec.verified), (0.4, 60.0, False))
        again = product.with_user(self.buyer).smartfill_apply('pi.product.specs', {'rows': res['rows']})
        self.assertEqual(again['created'], 2)                         # menimpa baris yang sama, bukan duplikat (unik per atribut)
        self.assertEqual(self.env['pi.product.spec'].search_count([('product_tmpl_id', '=', product.id)]), 2)

    def test_sales_cannot_paste_specs(self):
        product = self.make_air_product()
        res = self.env['clickerp.smartfill.service'].parse_text('pi.product.specs', TEXT)
        with self.assertRaises(AccessError):
            product.with_user(self.sales).smartfill_apply('pi.product.specs', {'rows': res['rows']})

    def test_paste_on_a_variant(self):
        """Layar varian menampilkan kotak tempel yang sama. Hasilnya masuk ke produknya, karena spesifikasi berlaku untuk semua varian."""
        product = self.make_air_product()
        variant = product.product_variant_id.with_user(self.buyer)
        self.assertIn('pi.product.specs', variant.get_view(view_type='form')['arch'])
        res = self.env['clickerp.smartfill.service'].with_user(self.buyer).parse_text('pi.product.specs', TEXT)
        out = variant.smartfill_apply('pi.product.specs', {'rows': res['rows'], 'source_text': TEXT})
        self.assertEqual(out['created'], 2)
        self.assertEqual(self.env['pi.product.spec'].search_count([('product_tmpl_id', '=', product.id)]), 2)

    def test_every_button_on_the_variant_screen_works(self):
        """Layar varian mewarisi tampilan produk, jadi tombolnya harus ada di kedua model."""
        for view_type in ('form', 'list', 'kanban'):
            arch = etree.fromstring(self.env['product.product'].get_view(view_type=view_type)['arch'])
            buttons = {button.get('name') for button in arch.xpath("//button[@type='object'][not(ancestor::field)]")}
            missing = {name for name in buttons if not hasattr(type(self.env['product.product']), name)}
            self.assertFalse(missing, view_type)
