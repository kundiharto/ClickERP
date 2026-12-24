from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..lib.match import category_pairs, product_pairs, same_name, typo_name


@tagged('post_install', '-at_install')
class TestMatch(BaseCase):

    def pairs(self, *rows):
        return product_pairs([{'id': i, 'name': f'Barang {chr(96 + i) * 6}', **row} for i, row in enumerate(rows, 1)])

    def test_names(self):
        for a, b in (('Anemometer TSI-9565', 'anemometer tsi 9565'), ('TSI9565 Anemometer', 'TSI 9565 anemometer'), ('Pompa Air Mini', 'Mini Pompa Air')):
            self.assertTrue(same_name(a, b), (a, b))
        for a, b in (('Kabel 10 m', 'Kabel 15 m'), ('Sensor CO', 'Sensor CO2'), ('Selang 1.5 m', 'Selang 15 m'), ('', '')):
            self.assertFalse(same_name(a, b) or typo_name(a, b), (a, b))

    def test_typos(self):
        self.assertTrue(typo_name('Anemometer Digital Portable', 'Anemometer Digital Portabel'))
        for a, b in (('Detektor Gas CO', 'Detektor Gas NO'), ('Sensor Kiri', 'Sensor Kanan'), ('Katup Internal', 'Katup External'), ('Kaos XL', 'Kaos XS')):
            self.assertFalse(typo_name(a, b), (a, b))

    def test_identity(self):
        self.assertEqual(self.pairs({'part': 'AB-1234'}, {'part': 'ab 1234'})[1, 2][0][0], 'part')
        self.assertFalse(self.pairs({'part': 'AB-1234', 'brand': 'X'}, {'part': 'AB1234', 'brand': 'Y'}), 'nomor part sama dari merek berbeda')
        self.assertEqual(self.pairs({'brand': 'TSI', 'model': '9565-P'}, {'brand': 'tsi', 'model': '9565P'})[1, 2][0][0], 'model')
        self.assertEqual(self.pairs({'code': 'ALT-01'}, {'code': 'alt-01 '})[1, 2][0][0], 'code')
        self.assertFalse(self.pairs({'name': 'Anemometer', 'model': 'A1'}, {'name': 'Anemometer', 'model': 'B2'}), 'model berbeda berarti barang berbeda')
        self.assertFalse(self.pairs({'part': 'AB-1234'}, {'part': 'AB1234', 'distinct': True}), 'sudah dinyatakan berbeda')
        self.assertFalse(self.pairs({'name': 'Sama', 'company': 1}, {'name': 'Sama', 'company': 2}))
        self.assertEqual(len(self.pairs(*[{'name': 'Sama Persis'}] * 3)), 3)

    def test_categories(self):
        rows = [{'id': 1, 'name': 'Alat Ukur', 'parent': False, 'company': False}, {'id': 2, 'name': 'alat ukur', 'parent': False, 'company': False},
                {'id': 3, 'name': 'Sensor', 'parent': 1, 'company': False}, {'id': 4, 'name': 'Sensor', 'parent': 9, 'company': False}]
        self.assertEqual(list(category_pairs(rows)), [(1, 2)])
        self.assertFalse(category_pairs([{'id': 1, 'name': 'Pompa', 'parent': False, 'company': False}, {'id': 2, 'name': 'Pompa', 'parent': 1, 'company': False}]))
