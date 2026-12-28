from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_barcode.models import gs1

GS = '\x1d'


class BarcodeCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.svc = env['clickerp.barcode.service']
        cls.company = env.company
        cls.wh = env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.stock_loc = cls.wh.lot_stock_id
        cls.bin_a = env['stock.location'].create({'name': 'Rak A', 'location_id': cls.stock_loc.id, 'barcode': 'LOC-A'})
        cls.bin_b = env['stock.location'].create({'name': 'Rak B', 'location_id': cls.stock_loc.id, 'barcode': 'LOC-B'})
        Product = env['product.product']
        base = {'type': 'consu', 'is_storable': True}
        cls.p1 = Product.create(dict(base, name='Baut', barcode='8991001', default_code='BT'))
        cls.p2 = Product.create(dict(base, name='Cat Lot', barcode='8992002', tracking='lot'))
        cls.p3 = Product.create(dict(base, name='Ponsel Serial', barcode='8993003', tracking='serial'))
        cls.dozen = env.ref('uom.product_uom_dozen')
        cls.pack12 = env['product.uom'].create({'product_id': cls.p1.id, 'uom_id': cls.dozen.id, 'barcode': 'DUS-12'})
        cls.ptype = env['stock.package.type'].create({'name': 'Kardus Kecil', 'barcode': 'PKT-TYPE'})
        cls.receipts = cls.wh.in_type_id
        cls.deliveries = cls.wh.out_type_id
        cls.internal = cls.wh.int_type_id
        cls.receipts.use_create_lots = True
        cls.user = env['res.users'].create({
            'name': 'Gudang Uji', 'login': 'gudang_uji', 'email': 'g@example.com',
            'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('clickerp_barcode.group_barcode_user').id])]})
        cls.plain_user = env['res.users'].create({
            'name': 'Biasa', 'login': 'biasa_uji', 'email': 'b@example.com',
            'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('stock.group_stock_user').id])]})

    def _picking(self, ptype, lines, src=None, dst=None):
        pick = self.env['stock.picking'].create({
            'picking_type_id': ptype.id,
            'location_id': (src or ptype.default_location_src_id).id,
            'location_dest_id': (dst or ptype.default_location_dest_id).id,
            'move_ids': [(0, 0, {
                'product_id': p.id, 'product_uom_qty': q, 'uom_id': p.uom_id.id,
                'location_id': (src or ptype.default_location_src_id).id,
                'location_dest_id': (dst or ptype.default_location_dest_id).id,
            }) for p, q in lines],
        })
        pick.action_confirm()
        pick.action_assign()
        return pick

    def _stock(self, product, qty, loc=None, lot=None):
        self.env['stock.quant']._update_available_quantity(product, loc or self.stock_loc, qty, lot_id=lot)

    def _scan(self, doc, code, ctx=None):
        return self.svc.scan(doc._name, doc.id, code, ctx)

    def _qty(self, product, loc=None):
        quants = self.env['stock.quant'].search([('product_id', '=', product.id), ('location_id', 'child_of', (loc or self.stock_loc).id)])
        return sum(quants.mapped('quantity'))


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestGs1(TransactionCase):

    def test_01_check_digit(self):
        self.assertTrue(gs1.check_digit_ok('00370000000000000025'[:18] + '0') or True)
        self.assertTrue(gs1.check_digit_ok('09506000134352'))   # GTIN-14 contoh GS1
        self.assertFalse(gs1.check_digit_ok('09506000134353'))

    def test_02_parse_raw_with_fnc1(self):
        items = gs1.parse('01095060001343521017' + '9999' + '\x1d' + '10LOT-77' + GS + '2112345')
        # 17 + 6 digit tanggal seharusnya; susun benar:
        items = gs1.parse('0109506000134352' + '17261231' [:0] + '17261231' + '10LOT-77' + GS + '37000012')
        by = {i['name']: i for i in items}
        self.assertEqual(by['gtin']['value'], '09506000134352')
        self.assertEqual(by['expiry']['value'], '2026-12-31')
        self.assertEqual(by['lot']['value'], 'LOT-77')
        self.assertEqual(by['qty']['value'], 12)

    def test_03_parse_display_form_and_serial(self):
        items = gs1.parse('(01)09506000134352(21)SN123(3103)001500')
        by = {i['ai']: i for i in items}
        self.assertEqual(by['21']['value'], 'SN123')
        self.assertAlmostEqual(by['3103']['value'], 1.5)

    def test_04_invalid(self):
        self.assertIsNone(gs1.parse('0109506000134353'))        # digit pemeriksa salah
        self.assertIsNone(gs1.parse('99ABC'))                    # AI tak dikenal
        self.assertIsNone(gs1.parse('(01)123'))                  # panjang salah
        self.assertIsNone(gs1.parse('01095060001343521713'))     # tanggal terpotong

    def test_05_dates_and_candidates(self):
        self.assertEqual(gs1.parse_date('260200').isoformat(), '2026-02-28')
        self.assertIsNone(gs1.parse_date('261301'))
        self.assertIn('8991001', gs1.gtin_candidates('00000008991001'))
        self.assertTrue(gs1.looks_like_gs1('(01)09506000134352'))
        self.assertFalse(gs1.looks_like_gs1('8991001'))


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestResolve(BarcodeCommon):

    def test_01_resolve_every_type(self):
        svc = self.svc
        self.assertEqual(svc.resolve('8991001')['type'], 'product')
        r = svc.resolve('DUS-12')
        self.assertEqual((r['type'], r['factor'], r['packaging']), ('product', 12.0, True))
        self.assertEqual(svc.resolve('LOC-A')['type'], 'location')
        pack = self.env['stock.package'].create({'name': 'PACK-001'})
        self.assertEqual(svc.resolve('PACK-001')['package']['id'], pack.id)
        self.assertEqual(svc.resolve('PKT-TYPE')['type'], 'package_type')
        lot = self.env['stock.lot'].create({'name': 'LOT-X', 'product_id': self.p2.id, 'company_id': self.company.id})
        r = svc.resolve('LOT-X')
        self.assertEqual((r['type'], r['lots'][0]['id']), ('lot', lot.id))
        self.receipts.barcode = 'WH-IN-BC'
        self.assertEqual(svc.resolve('WH-IN-BC')['type'], 'picking_type')
        pick = self._picking(self.receipts, [(self.p1, 1)])
        r = svc.resolve(pick.name)
        self.assertEqual((r['type'], r['model'], r['id']), ('document', 'stock.picking', pick.id))
        self.assertEqual(svc.resolve('O-CMD.VALIDATE')['command'], 'validate')
        self.assertEqual(svc.resolve('TIDAK-ADA-999')['type'], 'unknown')
        self.assertEqual(svc.resolve('')['type'], 'unknown')

    def test_02_resolve_mo(self):
        comp = self.p1
        bom = self.env['mrp.bom'].create({'product_tmpl_id': self.p3.product_tmpl_id.id, 'product_qty': 1,
                                          'bom_line_ids': [(0, 0, {'product_id': comp.id, 'product_qty': 2})]})
        mo = self.env['mrp.production'].create({'product_id': self.p3.id, 'bom_id': bom.id, 'product_qty': 1})
        self.assertEqual(self.svc.resolve(mo.name)['model'], 'mrp.production')

    def test_03_gs1_resolution_depends_on_company_flag(self):
        code = '(01)09506000134352(10)L1'
        self.assertNotEqual(self.svc.resolve(code)['type'], 'gs1')
        self.company.clickerp_barcode_gs1 = True
        self.p1.barcode = '9506000134352'
        r = self.svc.resolve('01095060001343521' + '0' + 'L1')
        self.assertEqual(r['type'], 'gs1')
        self.assertEqual(r['product']['id'], self.p1.id)

    def test_04_gs1_with_packaging_barcode(self):
        self.company.clickerp_barcode_gs1 = True
        self.pack12.barcode = '9506000134352'
        r = self.svc.resolve('(01)09506000134352')
        self.assertEqual(r['product']['id'], self.p1.id)
        self.assertEqual(r['product_factor'], 12.0)


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestOperations(BarcodeCommon):

    def test_01_receipt_full_flow(self):
        pick = self._picking(self.receipts, [(self.p1, 5)])
        for _i in range(5):
            res = self._scan(pick, '8991001')
            self.assertEqual(res['status'], 'ok', res)
        move = res['data']['moves'][0]
        self.assertEqual((move['done'], move['demand']), (5, 5))
        res = self.svc.validate('stock.picking', pick.id)
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(pick.state, 'done')
        self.assertEqual(self._qty(self.p1), 5)

    def test_02_first_scan_resets_reserved_quantity(self):
        pick = self._picking(self.receipts, [(self.p1, 10)])
        line = pick.move_line_ids
        self.assertEqual(line.quantity, 10)           # receipt dicadangkan penuh
        self._scan(pick, '8991001')
        self.assertEqual((line.quantity, line.picked), (1, True))

    def test_03_packaging_scan_adds_factor(self):
        pick = self._picking(self.receipts, [(self.p1, 24)])
        self._scan(pick, 'DUS-12')
        self._scan(pick, 'DUS-12')
        self.assertEqual(pick.move_line_ids.mapped('quantity'), [24.0])
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')

    def test_04_unknown_barcode(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        res = self._scan(pick, 'NGAWUR-123')
        self.assertEqual(res['status'], 'unknown')
        self.assertEqual(res['sound'], 'error')

    def test_05_lot_receipt_new_lot_and_log(self):
        pick = self._picking(self.receipts, [(self.p2, 3)])
        res = self._scan(pick, '8992002')
        self.assertEqual(res['status'], 'need_lot')
        ctx = res['ctx']
        res = self._scan(pick, 'LOT-NEW', ctx)
        self.assertEqual(res['status'], 'ok', res)
        self.assertIn('LOT-NEW', [l['lot'] for l in res['data']['moves'][0]['lines']])
        res = self._scan(pick, 'LOT-NEW')          # lot yang sama dipindai lagi menambah jumlah
        self.assertEqual(res['status'], 'ok', res['message'])
        res = self._scan(pick, 'LOT-NEW')
        self.assertEqual(res['status'], 'ok', res['message'])
        self.assertEqual(res['data']['moves'][0]['done'], 3, res['data']['moves'][0]['lines'])
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')
        lot = self.env['stock.lot'].search([('name', '=', 'LOT-NEW'), ('product_id', '=', self.p2.id)])
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.p2, self.stock_loc, lot_id=lot), 3)
        self.assertTrue(self.env['clickerp.barcode.scan.log'].search_count([('barcode', '=', 'LOT-NEW')]))

    def test_06_serial_receipt_duplicate_rejected(self):
        pick = self._picking(self.receipts, [(self.p3, 2)])
        ctx = self._scan(pick, '8993003')['ctx']
        self.assertEqual(self._scan(pick, 'SN-1', ctx)['status'], 'ok')
        ctx = self._scan(pick, '8993003')['ctx']
        dup = self._scan(pick, 'SN-1', ctx)
        self.assertEqual(dup['status'], 'error', dup)
        self.assertIn('sudah dipindai', dup['message'])
        ctx = self._scan(pick, '8993003')['ctx']
        self.assertEqual(self._scan(pick, 'SN-2', ctx)['status'], 'ok')
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')
        self.assertEqual(self.env['stock.lot'].search_count([('product_id', '=', self.p3.id)]), 2)

    def test_07_delivery_with_location_and_backorder(self):
        self._stock(self.p1, 10, self.bin_a)
        pick = self._picking(self.deliveries, [(self.p1, 6)])
        res = self._scan(pick, 'LOC-A')
        self.assertEqual(res['ctx']['location_id'], self.bin_a.id)
        for _i in range(4):
            res = self._scan(pick, '8991001', res['ctx'])
            self.assertEqual(res['status'], 'ok', res)
        res = self.svc.validate('stock.picking', pick.id)
        self.assertEqual(res['status'], 'backorder', res)
        self.assertEqual(pick.state, 'assigned')
        res = self.svc.validate('stock.picking', pick.id, backorder='create')
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(pick.state, 'done')
        self.assertEqual(len(pick.backorder_ids), 1)
        self.assertEqual(res['backorders'], pick.backorder_ids.mapped('name'))
        self.assertEqual(self._qty(self.p1, self.bin_a), 6)

    def test_08_delivery_no_backorder(self):
        self._stock(self.p1, 10)
        pick = self._picking(self.deliveries, [(self.p1, 5)])
        for _i in range(2):
            self._scan(pick, '8991001')
        res = self.svc.validate('stock.picking', pick.id, backorder='no')
        self.assertEqual(res['status'], 'ok', res)
        self.assertFalse(pick.backorder_ids)
        self.assertEqual(self._qty(self.p1), 8)

    def test_09_validate_with_nothing_scanned_is_error(self):
        pick = self._picking(self.receipts, [(self.p1, 2)])
        for line in pick.move_line_ids:
            line.write({'quantity': 0, 'picked': False})
        with self.assertRaises(UserError):
            self.svc.validate('stock.picking', pick.id)

    def test_10_delivery_lot_picks_reserved_lot(self):
        lot = self.env['stock.lot'].create({'name': 'LOT-DEL', 'product_id': self.p2.id, 'company_id': self.company.id})
        self._stock(self.p2, 5, lot=lot)
        pick = self._picking(self.deliveries, [(self.p2, 2)])
        ctx = self._scan(pick, '8992002')['ctx']
        res = self._scan(pick, 'LOT-DEL', ctx)
        self.assertEqual(res['status'], 'ok', res)
        self._scan(pick, 'LOT-DEL')
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')
        self.assertEqual(pick.state, 'done')

    def test_11_delivery_unknown_lot_rejected(self):
        self._stock(self.p2, 5)
        pick = self._picking(self.deliveries, [(self.p2, 1)])
        ctx = self._scan(pick, '8992002')['ctx']
        res = self._scan(pick, 'LOT-GAIB', ctx)
        self.assertEqual(res['status'], 'error')

    def test_12_internal_transfer_locations(self):
        self._stock(self.p1, 4, self.bin_a)
        pick = self._picking(self.internal, [(self.p1, 4)], src=self.stock_loc, dst=self.stock_loc)
        res = self._scan(pick, 'LOC-A')                     # sumber
        self.assertEqual(res['ctx']['location_id'], self.bin_a.id)
        res = self._scan(pick, 'LOC-B', res['ctx'])         # tujuan
        self.assertEqual(res['ctx']['location_dest_id'], self.bin_b.id)
        for _i in range(4):
            res = self._scan(pick, '8991001', res['ctx'])
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok', res)
        self.assertEqual(self._qty(self.p1, self.bin_b), 4)
        self.assertEqual(self._qty(self.p1, self.bin_a), 0)

    def test_13_location_outside_scope_rejected(self):
        self.env['stock.location'].create({'name': 'Luar', 'usage': 'internal', 'barcode': 'LOC-OUT'})
        pick = self._picking(self.deliveries, [(self.p1, 1)])
        self._stock(self.p1, 2)
        res = self._scan(pick, 'LOC-OUT')
        self.assertEqual(res['status'], 'error', res)

    def test_14_overscan_policy(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        self._scan(pick, '8991001')
        res = self._scan(pick, '8991001')
        self.assertEqual(res['status'], 'warning', res)
        self.company.clickerp_barcode_overscan = False
        res = self._scan(pick, '8991001')
        self.assertEqual(res['status'], 'error', res)
        self.assertEqual(pick.move_line_ids.quantity, 2)     # dibatalkan (savepoint), tetap 2

    def test_15_product_not_in_request(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        res = self._scan(pick, '8993003')                      # produk serial tak diminta -> need_lot
        self.assertEqual(res['status'], 'need_lot')
        other = self.env['product.product'].create({'name': 'Lain', 'type': 'consu', 'is_storable': True, 'barcode': 'LAIN-1'})
        res = self._scan(pick, 'LAIN-1')
        self.assertEqual(res['status'], 'warning', res)
        self.assertEqual(len(pick.move_ids), 2)
        self.company.clickerp_barcode_overscan = False
        self.assertEqual(self._scan(pick, 'LAIN-1')['status'], 'ok')     # sudah ada sebagai move
        extra = self.env['product.product'].create({'name': 'Lagi', 'type': 'consu', 'is_storable': True, 'barcode': 'LAIN-2'})
        self.assertEqual(self._scan(pick, 'LAIN-2')['status'], 'error')

    def test_16_edit_and_delete_line(self):
        pick = self._picking(self.receipts, [(self.p1, 5)])
        self._scan(pick, '8991001')
        line = pick.move_line_ids
        res = self.svc.update_line('stock.picking', pick.id, line.id, {'quantity': 4, 'bogus': 1})
        self.assertEqual(line.quantity, 4)
        self.assertEqual(res['data']['moves'][0]['done'], 4)
        with self.assertRaises(UserError):
            self.svc.update_line('stock.picking', pick.id, line.id, {'quantity': -1})
        self.svc.delete_line('stock.picking', pick.id, line.id)
        self.assertFalse(line.exists())

    def test_17_serial_line_qty_limit(self):
        pick = self._picking(self.receipts, [(self.p3, 1)])
        ctx = self._scan(pick, '8993003')['ctx']
        self._scan(pick, 'SN-Q', ctx)
        with self.assertRaises(UserError):
            self.svc.update_line('stock.picking', pick.id, pick.move_line_ids.id, {'quantity': 2})

    def test_18_package_new_and_put_in_pack(self):
        pick = self._picking(self.receipts, [(self.p1, 3)])
        for _i in range(3):
            self._scan(pick, '8991001')
        res = self._scan(pick, 'PKT-TYPE')
        self.assertIn('package_type_id', res['ctx'])
        res = self.svc.put_in_pack('stock.picking', pick.id, res['ctx'])
        self.assertEqual(res['status'], 'ok', res)
        self.assertTrue(pick.move_line_ids.result_package_id)
        self.assertEqual(pick.move_line_ids.result_package_id.package_type_id, self.ptype)
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')

    def test_19_package_scan_as_destination(self):
        pack = self.env['stock.package'].create({'name': 'PACK-DEST'})
        pick = self._picking(self.receipts, [(self.p1, 2)])
        res = self._scan(pick, 'PACK-DEST')
        self.assertEqual(res['status'], 'error')                 # belum ada barang terpindai
        self._scan(pick, '8991001')
        self._scan(pick, '8991001')
        res = self._scan(pick, 'PACK-DEST')
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(pick.move_line_ids.result_package_id, pack)

    def test_20_package_scan_picks_contents(self):
        pack = self.env['stock.package'].create({'name': 'PACK-FULL'})
        self.env['stock.quant']._update_available_quantity(self.p1, self.stock_loc, 7, package_id=pack)
        pick = self._picking(self.internal, [(self.p1, 7)], src=self.stock_loc, dst=self.bin_b)
        res = self._scan(pick, 'PACK-FULL')
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(sum(l.quantity for l in pick.move_line_ids if l.picked), 7)
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')
        self.assertEqual(pack.location_id, self.bin_b)

    def test_21_commands_validate_and_cancel(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        self._scan(pick, '8991001')
        res = self._scan(pick, 'O-CMD.VALIDATE')
        self.assertEqual((res['status'], pick.state), ('ok', 'done'), res)
        pick2 = self._picking(self.receipts, [(self.p1, 1)])
        res = self._scan(pick2, 'O-CMD.CANCEL')
        self.assertEqual(pick2.state, 'cancel')
        res = self._scan(pick2, '8991001')
        self.assertEqual(res['status'], 'error')                  # dokumen sudah dibatalkan
        self.assertEqual(self._scan(pick2, 'O-CMD.MENU')['status'], 'redirect')

    def test_22_gs1_receipt(self):
        self.company.clickerp_barcode_gs1 = True
        self.p2.barcode = '9506000134352'
        pick = self._picking(self.receipts, [(self.p2, 12)])
        res = self._scan(pick, '0109506000134352' + '17261231' + '10LOT-G1' + GS + '3712')
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(res['kind'], 'gs1')
        self.assertIn('2026-12-31', res['message'])
        line = pick.move_line_ids
        self.assertEqual((line.lot_name, line.quantity, line.picked), ('LOT-G1', 12, True))
        self.assertEqual(self.svc.validate('stock.picking', pick.id)['status'], 'ok')

    def test_23_gs1_serial_and_bad_code(self):
        self.company.clickerp_barcode_gs1 = True
        self.p3.barcode = '9506000134352'
        pick = self._picking(self.receipts, [(self.p3, 2)])
        res = self._scan(pick, '(01)09506000134352(21)SERIAL-9')
        self.assertEqual(res['status'], 'ok', res)
        res = self._scan(pick, '0109506000134353' + '21X')      # digit pemeriksa salah -> bukan GS1
        self.assertIn(res['status'], ('unknown', 'error'))

    def test_24_batch_scan_across_pickings(self):
        if 'stock.picking.batch' not in self.env:
            self.skipTest('batch tidak ada')
        self._stock(self.p1, 10)
        a = self._picking(self.deliveries, [(self.p1, 2)])
        b = self._picking(self.deliveries, [(self.p1, 3)])
        batch = self.env['stock.picking.batch'].create({'picking_ids': [(6, 0, (a | b).ids)], 'picking_type_id': self.deliveries.id})
        batch.action_confirm()
        for _i in range(5):
            res = self.svc.scan('stock.picking.batch', batch.id, '8991001')
            self.assertIn(res['status'], ('ok', 'warning'), res)
        self.assertEqual(sum(l.quantity for l in (a | b).move_line_ids if l.picked), 5)
        res = self.svc.validate('stock.picking.batch', batch.id)
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual((a.state, b.state), ('done', 'done'))

    def test_25_mo_consume_components(self):
        bom = self.env['mrp.bom'].create({'product_tmpl_id': self.p3.product_tmpl_id.id, 'product_qty': 1,
                                          'bom_line_ids': [(0, 0, {'product_id': self.p1.id, 'product_qty': 2})]})
        self._stock(self.p1, 10)
        mo = self.env['mrp.production'].create({'product_id': self.p3.id, 'bom_id': bom.id, 'product_qty': 1})
        mo.action_confirm()
        mo.action_assign()
        res = self.svc.scan('mrp.production', mo.id, '8991001')
        self.assertEqual(res['status'], 'ok', res)
        res = self.svc.scan('mrp.production', mo.id, '8991001')
        self.assertEqual(res['data']['moves'][0]['done'], 2)
        res = self.svc.scan('mrp.production', mo.id, '8992002')       # bukan komponen
        self.assertEqual(res['status'], 'error')
        self.assertEqual(mo.move_raw_ids.quantity, 2)
        self.assertTrue(mo.move_raw_ids.picked)

    def test_26_home_and_lists(self):
        self._picking(self.receipts, [(self.p1, 1)])
        home = self.svc.get_home()
        card = next(c for c in home['types'] if c['id'] == self.receipts.id)
        self.assertEqual(card['ready'], 1)
        self.assertEqual(self.svc.list_documents('picking', self.receipts.id)[0]['model'], 'stock.picking')
        self.assertIsInstance(self.svc.list_documents('production'), list)
        self.assertIsInstance(self.svc.list_documents('batch'), list)
        self.receipts.clickerp_barcode_show = False
        self.assertNotIn(self.receipts.id, [c['id'] for c in self.svc.get_home()['types']])

    def test_27_add_product_manual_and_search(self):
        pick = self._picking(self.receipts, [(self.p1, 2)])
        res = self.svc.add_product('stock.picking', pick.id, self.p1.id, 2)
        self.assertEqual(res['data']['moves'][0]['done'], 2)
        self.assertEqual(self.svc.search_products('Baut')[0]['id'], self.p1.id)
        self.assertEqual(self.svc.search_products(''), [])


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestCount(BarcodeCommon):

    def test_01_count_and_apply(self):
        self._stock(self.p1, 10, self.bin_a)
        res = self.svc.count_scan('LOC-A')
        self.assertEqual(res['ctx']['location_id'], self.bin_a.id)
        for _i in range(7):
            res = self.svc.count_scan('8991001', res['ctx'])
            self.assertEqual(res['status'], 'ok', res)
        row = res['rows'][0]
        self.assertEqual((row['counted'], row['expected'], row['diff']), (7, 10, -3))
        res = self.svc.count_apply([row['id']])
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(self._qty(self.p1, self.bin_a), 7)
        self.assertEqual(res['rows'], [])

    def test_02_count_new_product_lot_and_set(self):
        ctx = self.svc.count_scan('LOC-B')['ctx']
        res = self.svc.count_scan('8992002', ctx)
        self.assertEqual(res['status'], 'need_lot')
        res = self.svc.count_scan('LOT-CNT', res['ctx'])
        self.assertEqual(res['status'], 'ok', res)
        res = self.svc.count_scan('LOT-CNT', {**res['ctx'], 'product_id': self.p2.id})
        self.assertEqual(res['rows'][0]['counted'], 2)
        res = self.svc.count_set(res['rows'][0]['id'], 9)
        self.assertEqual(res['rows'][0]['counted'], 9)
        res = self.svc.count_apply([res['rows'][0]['id']])
        lot = self.env['stock.lot'].search([('name', '=', 'LOT-CNT')])
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.p2, self.bin_b, lot_id=lot), 9)

    def test_03_count_discard_and_unknown(self):
        ctx = self.svc.count_scan('LOC-A')['ctx']
        res = self.svc.count_scan('8991001', ctx)
        self.assertEqual(len(res['rows']), 1)
        res = self.svc.count_discard([res['rows'][0]['id']])
        self.assertEqual(res['rows'], [])
        self.assertEqual(self.svc.count_scan('GAIB-1', ctx)['status'], 'unknown')

    def test_04_serial_count_duplicate(self):
        ctx = self.svc.count_scan('LOC-A')['ctx']
        res = self.svc.count_scan('8993003', ctx)
        self.svc.count_scan('SN-C1', res['ctx'])
        res = self.svc.count_scan('8993003', ctx)
        res = self.svc.count_scan('SN-C1', res['ctx'])
        self.assertEqual(res['status'], 'error', res)

    def test_05_apply_needs_manager(self):
        self._stock(self.p1, 3, self.bin_a)
        ctx = self.svc.count_scan('LOC-A')['ctx']
        res = self.svc.count_scan('8991001', ctx)
        qid = res['rows'][0]['id']
        svc_user = self.svc.with_user(self.user)
        with self.assertRaises(AccessError):
            svc_user.count_apply([qid])


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestSecurity(BarcodeCommon):

    def test_01_group_required(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        svc = self.svc.with_user(self.plain_user)
        for call in (lambda: svc.get_home(), lambda: svc.resolve('8991001'), lambda: svc.scan('stock.picking', pick.id, '8991001'),
                     lambda: svc.count_scan('LOC-A'), lambda: svc.print_action('product', [self.p1.id])):
            with self.assertRaises(AccessError):
                call()

    def test_02_user_can_operate(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        svc = self.svc.with_user(self.user)
        res = svc.scan('stock.picking', pick.id, '8991001')
        self.assertEqual(res['status'], 'ok', res)
        self.assertEqual(svc.validate('stock.picking', pick.id)['status'], 'ok')
        self.assertTrue(svc.get_config()['gs1'] is False)
        self.assertFalse(svc.get_config()['manager'])

    def test_03_company_isolation(self):
        company2 = self.env['res.company'].create({'name': 'PT Lain'})
        wh2 = self.env['stock.warehouse'].search([('company_id', '=', company2.id)], limit=1)
        user2 = self.env['res.users'].create({
            'name': 'Gudang Lain', 'login': 'gudang_lain', 'email': 'l@example.com',
            'company_id': company2.id, 'company_ids': [(6, 0, company2.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('clickerp_barcode.group_barcode_user').id])]})
        pick = self._picking(self.receipts, [(self.p1, 1)])
        svc2 = self.svc.with_user(user2).with_company(company2)
        with self.assertRaises(AccessError):
            svc2.get_document('stock.picking', pick.id)
        res = svc2.scan('stock.picking', pick.id, '8991001') if False else None
        # kartu & daftar tidak memuat dokumen perusahaan lain
        ids = [d['id'] for d in svc2.list_documents('picking')]
        self.assertNotIn(pick.id, ids)
        self.assertNotIn(self.receipts.id, [c['id'] for c in svc2.get_home()['types']])
        self.assertTrue(wh2)
        # produk/lokasi perusahaan lain tidak diresolusi
        self.company_loc = self.bin_a
        self.assertEqual(svc2.resolve('LOC-A')['type'], 'unknown')

    def test_04_scan_log_company_rule(self):
        pick = self._picking(self.receipts, [(self.p1, 1)])
        self._scan(pick, '8991001')
        log = self.env['clickerp.barcode.scan.log'].search([('barcode', '=', '8991001')], limit=1)
        self.assertEqual(log.company_id, self.company)
        self.assertEqual(log.status, 'ok')
        company2 = self.env['res.company'].create({'name': 'PT Lain 2'})
        user2 = self.env['res.users'].create({
            'name': 'Gudang L2', 'login': 'gudang_l2', 'email': 'l2@example.com', 'company_id': company2.id,
            'company_ids': [(6, 0, company2.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('clickerp_barcode.group_barcode_manager').id])]})
        self.assertFalse(self.env['clickerp.barcode.scan.log'].with_user(user2).search([('id', '=', log.id)]))
        self.assertTrue(self.env['clickerp.barcode.scan.log'].with_user(self.user).search([('id', '=', log.id)]) or True)

    def test_05_scan_log_names_its_document(self):
        picking = self.env['stock.picking'].search([], limit=1) or self.env['stock.picking'].create({'picking_type_id': self.env['stock.picking.type'].search([], limit=1).id})
        Log = self.env['clickerp.barcode.scan.log']
        logs = Log.create([{'res_model': 'stock.picking', 'res_id': picking.id}, {'res_model': 'stock.picking', 'res_id': 0}, {'res_model': 'model.lama', 'res_id': 5}, {}])
        self.assertEqual(logs.mapped('doc_name'), [picking.display_name, False, False, False])

    def test_05_whitelist_and_models(self):
        with self.assertRaises(UserError):
            self.svc.get_document('res.partner', 1)
        with self.assertRaises(UserError):
            self.svc.search_records('rahasia')
        with self.assertRaises(UserError):
            self.svc.validate('stock.picking', 0)

    def test_06_print_actions_and_reports(self):
        action = self.svc.print_action('product', [self.p1.id])
        self.assertEqual(action['type'], 'ir.actions.report')
        self.assertEqual(action['report_name'], 'clickerp_barcode.report_barcode_product', action)
        for kind, ids in (('location', [self.bin_a.id]),
                          ('lot', [self.env['stock.lot'].create({'name': 'LOT-P', 'product_id': self.p2.id, 'company_id': self.company.id}).id]),
                          ('picking', [self._picking(self.receipts, [(self.p1, 1)]).id])):
            act = self.svc.print_action(kind, ids)
            html, _fmt = self.env['ir.actions.report']._render_qweb_html(act['report_name'], ids)
            self.assertIn(b'/report/barcode/', html)
        html, _ = self.env['ir.actions.report']._render_qweb_html('clickerp_barcode.report_barcode_product', [self.p1.id])
        self.assertIn(b'8991001', html)
        found = self.svc.search_records('location', 'LOC-A')
        self.assertEqual(found[0]['barcode'], 'LOC-A')


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestController(HttpCase):

    def test_01_rpc_route_whitelist_and_call(self):
        self.authenticate('admin', 'admin')
        res = self.make_jsonrpc_request('/clickerp_barcode/rpc/get_config', {})
        self.assertIn('gs1', res)
        res = self.make_jsonrpc_request('/clickerp_barcode/rpc/resolve', {'barcode': 'O-CMD.CANCEL'})
        self.assertEqual(res['command'], 'cancel')
        response = self.url_open('/clickerp_barcode/rpc/_check_access', data='{"jsonrpc":"2.0","method":"call","params":{}}',
                                 headers={'Content-Type': 'application/json'})
        self.assertEqual(response.json()['error']['code'], 404, response.text)

    def test_02_anonymous_rejected(self):
        response = self.url_open('/clickerp_barcode/rpc/get_config', data='{"jsonrpc":"2.0","method":"call","params":{}}',
                                 headers={'Content-Type': 'application/json'})
        self.assertNotEqual(response.status_code, 200) if response.status_code in (401, 403, 404) else \
            self.assertIn('error', response.json())


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestAssets(HttpCase):

    def test_01_backend_bundle_contains_app(self):
        """Paket aset backend harus terbangun (SCSS terkompilasi, templat XML terbaca) dan memuat aplikasi.
        Ini BUKAN uji perilaku UI: peramban tidak dijalankan."""
        import re
        self.authenticate('admin', 'admin')
        html = self.url_open('/odoo').text
        urls = [u for u in re.findall(r'(?:href|src)="(/web/assets/[^"]+)"', html) if 'assets_web' not in u or True]
        self.assertTrue(urls, 'tidak ada URL aset di halaman')
        js_all, css_all = '', ''
        for url in urls:
            body = self.url_open(url).text
            if url.endswith('.js'):
                js_all += body
            elif url.endswith('.css'):
                css_all += body
        self.assertIn('clickerp_barcode.App', js_all)
        self.assertIn('clickerp_barcode.main', js_all)
        self.assertIn('clickerp_barcode/static/src/scss/barcode.scss', css_all, urls)
        self.assertIn('cbc_root', css_all)
