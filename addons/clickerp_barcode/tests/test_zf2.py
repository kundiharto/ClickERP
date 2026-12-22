from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_barcode import BarcodeCommon


@tagged('post_install', '-at_install', 'clickerp_barcode', 'zf2')
class TestLinkBarcode(BarcodeCommon):
    """Kode yang belum dikenal bisa ditautkan ke produk yang sudah ada (ZF-009)."""

    def setUp(self):
        super().setUp()
        self.bare = self.env['product.product'].create({'name': 'Tanpa Kode ZF', 'type': 'consu'})

    def test_unknown_code_is_linked(self):
        self.assertTrue(self.svc.resolve('ZF-BARU-1')['can_link'])
        res = self.svc.link_barcode('ZF-BARU-1', self.bare.id)
        self.assertEqual((self.bare.barcode, res['type'], res['product']['id']), ('ZF-BARU-1', 'product', self.bare.id))

    def test_existing_codes_are_never_replaced(self):
        with self.assertRaises(UserError):
            self.svc.link_barcode('ZF-BARU-2', self.p1.id)
        with self.assertRaises(UserError):
            self.svc.link_barcode('8991001', self.bare.id)
        self.assertEqual(self.p1.barcode, '8991001')
        self.assertFalse(self.bare.barcode)

    def test_needs_right_to_edit_products(self):
        svc = self.svc.with_user(self.user)
        self.assertFalse(svc.resolve('ZF-BARU-3').get('can_link'))
        with self.assertRaises(AccessError):
            svc.link_barcode('ZF-BARU-3', self.bare.id)

    def test_resolve_states_source_and_confidence(self):
        res = self.svc.resolve('8991001')
        self.assertEqual((res['source'], res['confidence']), ('lookup', 'high'))
        self.env['stock.lot'].create([{'name': 'LOT-ZF', 'product_id': p.id} for p in (self.p2, self.p3)])
        self.assertEqual(self.svc.resolve('LOT-ZF')['confidence'], 'medium')
