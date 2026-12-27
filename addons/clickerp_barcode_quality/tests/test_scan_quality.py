from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

PIXEL = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='


@tagged('post_install', '-at_install', 'clickerp_barcode_quality')
class TestScanQuality(TransactionCase):
    """Penerimaan berpemeriksaan wajib selesai dari layar pindai; yang gagal tetap lewat karantina."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.keeper = new_test_user(env, 'pindai_mutu', 'base.group_user,clickerp_barcode.group_barcode_user')
        cls.manager = new_test_user(env, 'pindai_manajer', 'base.group_user,clickerp_barcode.group_barcode_user,clickerp_quality.group_quality_manager')
        cls.warehouse = env['stock.warehouse'].create({'name': 'Gudang Pindai Mutu', 'code': 'GPM'})
        cls.stock, cls.supplier = cls.warehouse.lot_stock_id, env.ref('stock.stock_location_suppliers')
        cls.product = env['product.product'].create({'name': 'Alat Pindai', 'type': 'consu', 'is_storable': True, 'barcode': 'PINDAI-1'})
        cls.point = env['clickerp.quality.point'].create({
            'title': 'Uji fungsi', 'picking_type_ids': [Command.set((cls.warehouse.in_type_id | cls.warehouse.out_type_id).ids)],
            'product_ids': [Command.set(cls.product.ids)]})
        cls.Service = env['clickerp.barcode.service'].with_user(cls.keeper)

    def receipt(self, qty=5, kind='in_type_id'):
        operation = self.warehouse[kind]
        source = self.supplier if kind == 'in_type_id' else self.stock
        dest = self.stock if kind == 'in_type_id' else self.env.ref('stock.stock_location_customers')
        picking = self.env['stock.picking'].create({
            'picking_type_id': operation.id, 'location_id': source.id, 'location_dest_id': dest.id, 'move_ids': [Command.create({
                'product_id': self.product.id, 'product_uom_qty': qty, 'location_id': source.id, 'location_dest_id': dest.id})]})
        picking.action_confirm()
        if kind == 'out_type_id':
            picking.action_assign()
        return picking

    def scan(self, picking, times=1):
        for _i in range(times):
            result = self.Service.scan('stock.picking', picking.id, 'PINDAI-1')
        return result

    def fill(self, picking, result, service=None, **kw):
        check = picking.quality_check_ids[:1]
        return (self.Service if service is None else service).quality_fill('stock.picking', picking.id, check.id, result, **kw)

    def validate(self, picking, backorder=None, service=None):
        return (self.Service if service is None else service).validate('stock.picking', picking.id, backorder)

    def quarantined(self):
        return self.env['stock.quant']._get_available_quantity(self.product, self.warehouse.quality_quarantine_id) if self.warehouse.quality_quarantine_id else 0

    def test_receipt_finished_without_leaving_barcode(self):
        picking = self.receipt()
        self.assertEqual(self.Service.get_document('stock.picking', picking.id)['checks_pending'], 1)
        self.scan(picking, 5)
        stop = self.validate(picking)
        self.assertEqual((stop['quality'], stop['data']['checks_pending'], picking.state), ('pending', 1, 'assigned'))
        self.assertNotIn('redirect', stop)
        done = self.fill(picking, 'pass')
        self.assertEqual((done['status'], done['data']['checks_pending'], done['data']['checks'][0]['by']), ('ok', 0, self.keeper.name))
        self.assertEqual(picking.quality_check_ids.user_id, self.keeper)
        self.assertEqual((self.validate(picking)['status'], picking.state), ('ok', 'done'))

    def test_failed_part_goes_to_quarantine(self):
        picking = self.receipt()
        self.scan(picking, 5)
        self.assertEqual(self.fill(picking, 'fail')['status'], 'warning')
        self.assertTrue(picking.quality_check_ids.alert_ids)
        stop = self.validate(picking)
        self.assertEqual((stop['quality'], stop['failed']['can_quarantine'], stop['failed']['can_release']), ('failed', True, False))
        self.assertNotIn('redirect', stop)
        line, = stop['failed']['lines']
        settle = lambda **kw: self.Service.quality_settle('stock.picking', picking.id, stop['failed']['id'], **kw)
        with self.assertRaises(UserError):
            settle(action='quarantine', lines=[{'id': line['id'], 'qty': 6}])
        with self.assertRaises(UserError):
            settle(action='release', reason='coba')
        result = settle(action='quarantine', lines=[{'id': line['id'], 'qty': 2}])
        self.assertEqual((result['status'], picking.state, self.quarantined()), ('ok', 'done', 2))
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.product, self.stock, strict=True), 3)

    def test_backorder_choice_survives_the_quarantine_step(self):
        picking = self.receipt()
        self.scan(picking, 3)
        self.fill(picking, 'fail')
        self.assertEqual(self.validate(picking)['status'], 'backorder')
        stop = self.validate(picking, 'create')
        self.assertEqual(stop['quality'], 'failed')
        result = self.Service.quality_settle('stock.picking', picking.id, stop['failed']['id'], 'quarantine', backorder='create')
        self.assertEqual((result['status'], picking.state, sum(picking.backorder_ids.move_ids.mapped('product_uom_qty'))), ('ok', 'done', 2))

    def test_manager_releases_with_a_reason(self):
        service = self.Service.with_user(self.manager)
        picking = self.receipt()
        self.scan(picking, 5)
        self.fill(picking, 'fail')
        stop = self.validate(picking, service=service)
        self.assertTrue(stop['failed']['can_release'])
        with self.assertRaises(UserError):
            service.quality_settle('stock.picking', picking.id, stop['failed']['id'], 'release', reason=' ')
        service.quality_settle('stock.picking', picking.id, stop['failed']['id'], 'release', reason='Goresan kecil')
        self.assertEqual((picking.state, picking.quality_check_ids.fail_reason, self.quarantined()), ('done', 'Goresan kecil', 0))

    def test_failed_shipment_stays_held(self):
        self.env['stock.quant']._update_available_quantity(self.product, self.stock, 5)
        picking = self.receipt(kind='out_type_id')
        self.scan(picking, 5)
        self.fill(picking, 'fail')
        with self.assertRaisesRegex(UserError, 'ditahan'):
            self.validate(picking)
        self.fill(picking, 'reset')
        self.fill(picking, 'pass')
        self.assertEqual(self.validate(picking)['status'], 'ok')

    def test_measure_decides_and_photo_is_required(self):
        self.point.write({'test_type': 'measure', 'tolerance_min': 1, 'tolerance_max': 2, 'unit': 'mm'})
        picking = self.receipt()
        for bad in (None, 'x', True):
            with self.assertRaises(UserError):
                self.fill(picking, 'measure', value=bad)
        with self.assertRaises(UserError):
            self.fill(picking, 'pass')
        self.fill(picking, 'measure', value=2.5)
        self.assertEqual(picking.quality_check_ids.quality_state, 'fail')
        with self.assertRaises(UserError):
            self.fill(picking, 'measure', value=1.5)
        self.fill(picking, 'reset')
        self.fill(picking, 'measure', value=1.5)
        self.assertEqual(picking.quality_check_ids.quality_state, 'pass')
        self.point.test_type = 'picture'
        other = self.receipt()
        with self.assertRaises(UserError):
            self.fill(other, 'pass')
        self.fill(other, 'pass', picture=PIXEL)
        self.assertTrue(other.quality_check_ids.picture)

    def test_checks_of_other_documents_are_out_of_reach(self):
        mine, other = self.receipt(), self.receipt()
        with self.assertRaises(UserError):
            self.Service.quality_fill('stock.picking', mine.id, other.quality_check_ids.id, 'pass')
        with self.assertRaises(UserError):
            self.fill(mine, 'apa saja')
        self.fill(mine, 'fail')
        self.scan(mine, 5)
        stop = self.validate(mine)
        with self.assertRaises(UserError):
            self.Service.quality_settle('stock.picking', other.id, stop['failed']['id'], 'quarantine')
        with self.assertRaises(AccessError):
            self.env['clickerp.barcode.service'].with_user(new_test_user(self.env, 'pindai_luar')).quality_open('stock.picking', mine.id)
        with self.assertRaises(UserError):
            self.Service.with_user(self.manager).quality_settle('stock.picking', mine.id, stop['failed']['id'], 'quarantine')

    def test_done_document_is_closed(self):
        picking = self.receipt()
        self.scan(picking, 5)
        self.fill(picking, 'pass')
        self.validate(picking)
        with self.assertRaises(UserError):
            self.fill(picking, 'reset')
