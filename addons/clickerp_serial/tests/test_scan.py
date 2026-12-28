from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from .common import SerialCommon


@tagged('post_install', '-at_install', 'clickerp_serial')
class TestScan(SerialCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Service = cls.env['clickerp.barcode.service'].with_user(cls.keeper)

    def scan(self, picking, *codes, ctx=None):
        for code in codes:
            res = self.Service.scan('stock.picking', picking.id, code, ctx or {})
            ctx = res.get('ctx')
        return res

    def test_scan_goods_then_number(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2)])
        self.assertEqual(self.scan(picking, 'SN-ALAT')['status'], 'need_lot')
        self.scan(picking, 'SN-ALAT', 'A-1')
        self.scan(picking, 'SN-ALAT', 'A-2')
        self.assertTrue(self.Service.validate('stock.picking', picking.id).get('done'))
        self.assertEqual(sorted(picking.move_line_ids.lot_id.mapped('name')), ['A-1', 'A-2'])

    def test_receiving_does_not_ask_when_off(self):
        self.begin(outgoing='reason')
        receipt = self.transfer([(self.device, 2)], 'in_type_id')
        self.assertEqual(self.scan(receipt, 'SN-ALAT', 'SN-ALAT')['status'], 'ok')
        self.assertTrue(self.Service.validate('stock.picking', receipt.id).get('done'))
        self.assertFalse(receipt.move_line_ids.lot_id)

    def test_no_number_button(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2)])
        self.scan(picking, 'SN-ALAT', 'A-1')
        ctx = self.scan(picking, 'SN-ALAT')['ctx']
        res = self.Service.serial_skip('stock.picking', picking.id, self.device.id, 'none', '', ctx)
        self.assertEqual(res['status'], 'ok')
        self.assertFalse(res['ctx'].get('product_id'), 'pindaian berikutnya mulai dari barang lagi')
        self.assertTrue(self.Service.validate('stock.picking', picking.id).get('done'))
        self.assertEqual(sorted(l.serial_skip or l.lot_id.name for l in picking.move_line_ids), ['A-1', 'none'])

    def test_required_has_no_skip(self):
        self.begin(outgoing='required')
        picking = self.transfer([(self.device, 1)])
        self.assertFalse(self.Service.get_document('stock.picking', picking.id)['serial_may_skip'])
        with self.assertRaises(UserError):
            self.Service.serial_skip('stock.picking', picking.id, self.device.id, 'none', '', {})

    def test_validate_tells_what_is_missing(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2)])
        res = self.Service.validate('stock.picking', picking.id)
        self.assertFalse(res.get('done'))
        self.assertIn('Anemometer Uji', res['message'])
        self.assertEqual(picking.state, 'assigned')

    def test_offered_is_not_asked_twice(self):
        self.begin(outgoing='optional')
        picking = self.transfer([(self.device, 1)])
        self.assertTrue(self.Service.validate('stock.picking', picking.id).get('done'))
        self.assertEqual(picking.move_line_ids.serial_skip, 'skipped')


@tagged('post_install', '-at_install', 'clickerp_serial')
class TestScanRoute(SerialCommon, HttpCase):

    def test_button_reaches_the_server(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 1)])
        self.keeper.password = 'seri_gudang'
        self.authenticate('seri_gudang', 'seri_gudang')
        res = self.make_jsonrpc_request('/clickerp_barcode/rpc/serial_skip', {'model': 'stock.picking', 'res_id': picking.id, 'product_id': self.device.id, 'reason': 'none'})
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(picking.move_line_ids.serial_skip, 'none')
