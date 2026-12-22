from odoo.tests import BaseCase, tagged

from ..lib import identifiers as ids


@tagged('post_install', '-at_install', 'clickerp_smartfill', 'zf3')
class TestSharedIdentifiers(BaseCase):
    """Rekening, nomor part, teks polos, dan GTIN dari satu sumber (ZF-004)."""

    def test_account_and_part_number(self):
        self.assertEqual(ids.normalize_account(' id12-345 67.8a '), 'ID12345678A')
        self.assertEqual(ids.compact('6ES7 214-1AG40'), '6es72141ag40')
        self.assertEqual((ids.normalize_account(None), ids.compact(False)), ('', ''))

    def test_plain_text(self):
        self.assertEqual(ids.plain_text('P.T. Café & Co.'), 'pt cafe dan co')

    def test_gtin(self):
        self.assertTrue(ids.is_gtin('4006381333931'))
        self.assertFalse(ids.is_gtin('4006381333932'))
        self.assertFalse(ids.is_gtin('BT-1'))
        self.assertIn('036000291452', ids.gtin_candidates('0036000291452'))
