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
