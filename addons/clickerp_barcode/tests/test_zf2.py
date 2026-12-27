from odoo.exceptions import AccessError, UserError, ValidationError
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

    # ------------------------------------------------------------------ meminta kode didaftarkan
    def test_request_goes_to_someone_who_can_register(self):
        svc = self.svc.with_user(self.user)
        boss = self.env['res.users'].create({'name': 'Pengurus Produk', 'login': 'zf_produk', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('product.group_product_manager').id])]})
        self.env.company.clickerp_barcode_contact_id = boss
        res = svc.request_barcode('ZF-MINTA-1')
        self.assertEqual(res['status'], 'ok')
        self.assertIn('Pengurus Produk', res['message'])
        todo = self.env['mail.activity'].search([('summary', '=', 'Daftarkan barcode ZF-MINTA-1')])
        self.assertEqual((len(todo), todo.user_id), (1, boss))
        self.assertIn(self.user.name, todo.note)
        self.assertIn('sudah diminta', svc.request_barcode('ZF-MINTA-1')['message'])
        self.assertEqual(self.env['mail.activity'].search_count([('summary', '=', 'Daftarkan barcode ZF-MINTA-1')]), 1, 'satu kode satu tugas')
        with self.assertRaises(UserError):
            svc.request_barcode('8991001')

    def test_request_names_products_without_code(self):
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.env.ref('stock.warehouse0').in_type_id.id, 'location_id': self.env.ref('stock.stock_location_suppliers').id,
            'location_dest_id': self.env.ref('stock.warehouse0').lot_stock_id.id,
            'move_ids': [(0, 0, {'product_id': p.id, 'product_uom_qty': 1, 'location_id': self.env.ref('stock.stock_location_suppliers').id,
                                 'location_dest_id': self.env.ref('stock.warehouse0').lot_stock_id.id}) for p in (self.bare, self.p1)]})
        picking.action_confirm()
        self.svc.with_user(self.user).request_barcode('ZF-MINTA-2', 'stock.picking', picking.id)
        todo = self.env['mail.activity'].search([('summary', '=', 'Daftarkan barcode ZF-MINTA-2')])
        self.assertTrue(todo.user_id.has_group('product.group_product_manager'), 'tanpa penerima di pengaturan, tetap ke orang yang bisa mengerjakannya')
        self.assertIn(picking.name, todo.note)
        self.assertIn('Tanpa Kode ZF', todo.note)
        self.assertNotIn(self.p1.name, todo.note)

    def test_contact_must_be_able_to_register(self):
        with self.assertRaises(ValidationError):
            self.env.company.clickerp_barcode_contact_id = self.user
