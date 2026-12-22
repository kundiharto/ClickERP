from odoo.tests import tagged

from .test_barcode import BarcodeCommon


@tagged('post_install', '-at_install', 'clickerp_barcode', 'zf3')
class TestPasteCounts(BarcodeCommon):
    """Daftar kode dari pemindai batch atau Excel ditempel sekaligus pada hitung stok (ZF-044)."""

    def test_codes_with_and_without_quantity(self):
        res = self.svc.count_paste('LOC-A\n8991001\t5\n8991001\n\nDUS-12;2\nTIDAK-ADA\n8992002', {})
        quant = self.env['stock.quant'].with_context(inventory_mode=True).search([('product_id', '=', self.p1.id), ('location_id', '=', self.bin_a.id)])
        self.assertEqual(quant.inventory_quantity, 5 + 1 + 24)
        self.assertEqual(res['counted'], 3)
        self.assertEqual([p['code'] for p in res['problems']], ['TIDAK-ADA', '8992002'])
        self.assertNotIn('product_id', res['ctx'])

    def test_lot_after_its_product(self):
        res = self.svc.count_paste('LOC-A\n8992002\nLOT-ZF3 7', {})
        self.assertFalse(res['problems'])
        quant = self.env['stock.quant'].search([('product_id', '=', self.p2.id), ('lot_id.name', '=', 'LOT-ZF3')])
        self.assertEqual(quant.inventory_quantity, 7)

    def test_lot_product_without_lot_is_reported(self):
        res = self.svc.count_paste('LOC-A\n8992002\n8991001 1.000', {})
        self.assertEqual([p['code'] for p in res['problems']], ['8992002'])
        quant = self.env['stock.quant'].search([('product_id', '=', self.p1.id), ('location_id', '=', self.bin_a.id)])
        self.assertEqual(quant.inventory_quantity, 1000, '1.000 = seribu')

    def test_quantity_on_product_line_applies_to_its_lot(self):
        res = self.svc.count_paste('LOC-A\n8992002;5\nLOT-ZF3B', {})
        self.assertFalse(res['problems'])
        self.assertEqual(self.env['stock.quant'].search([('lot_id.name', '=', 'LOT-ZF3B')]).inventory_quantity, 5)

    def test_serial_cannot_have_quantity(self):
        res = self.svc.count_paste('LOC-A\n8993003\nSN-ZF3 3', {})
        self.assertTrue(res['problems'])
        self.assertFalse(self.env['stock.lot'].search([('name', '=', 'SN-ZF3')]))

    def test_leftover_list_keeps_location_and_quantity(self):
        """Sisa daftar bisa dikirim ulang setelah diperbaiki tanpa pindah lokasi atau kehilangan jumlah."""
        res = self.svc.count_paste('LOC-A\nSALAH 5\n8991001 2\nLOC-B\n8991001\nKELIRU;3', {})
        self.assertEqual(res['retry'], 'LOC-A\nSALAH 5\nLOC-B\nKELIRU;3')
        fixed = self.svc.count_paste(res['retry'].replace('SALAH', '8991001').replace('KELIRU', '8991001'), res['ctx'])
        self.assertFalse(fixed['problems'])
        qty = {q.location_id: q.inventory_quantity for q in self.env['stock.quant'].search(
            [('product_id', '=', self.p1.id), ('location_id', 'in', (self.bin_a | self.bin_b).ids)])}
        self.assertEqual(qty, {self.bin_a: 7, self.bin_b: 4})

    def test_leftover_lot_keeps_its_product(self):
        res = self.svc.count_paste('LOC-A\n8993003\nSN-ZF3C 3\n8991001', {})
        self.assertEqual(res['retry'], 'LOC-A\n8993003\nSN-ZF3C 3')

    def test_quantity_of_lot_product_never_moves_to_the_next_product(self):
        res = self.svc.count_paste('LOC-A\n8992002;5\n8991001', {})
        self.assertEqual(res['retry'], 'LOC-A\n8992002;5')
        self.assertEqual(self.env['stock.quant'].search([('product_id', '=', self.p1.id), ('location_id', '=', self.bin_a.id)]).inventory_quantity, 1)
