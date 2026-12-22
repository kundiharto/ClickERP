from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_smartfill.lib import identifiers
from odoo.addons.clickerp_smartfill.models import parsers


@tagged('post_install', '-at_install', 'clickerp_smartfill', 'zf2')
class TestIdentifiers(TransactionCase):
    """Satu aturan normalisasi nomor untuk semua modul (ZF-004)."""

    def test_tax_id_forms_are_equal(self):
        self.assertEqual(identifiers.normalize_tax_id('01.234.567.8-901.000'), identifiers.normalize_tax_id('0012345678901000'))
        self.assertEqual(identifiers.normalize_tax_id('123'), '')

    def test_smartfill_and_dedupe_read_phones_alike(self):
        for raw, want in {'0812-3456-7890': '+6281234567890', '6281234567890': '+6281234567890', '+62 (0)812 3456 7890': '+6281234567890',
                          '0062 812 3456 7890': '+6281234567890'}.items():
            self.assertEqual(identifiers.normalize_phone_e164(raw), want, raw)
            self.assertEqual(parsers.normalize_phone(raw), want, raw)
        self.assertIsNone(parsers.normalize_phone('0000000000'))
