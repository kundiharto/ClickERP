from odoo import Command
from odoo.addons.clickerp_ai.models.ai_tools import execute_step
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestQualityHoldPaths(TransactionCase):
    """Barang gagal pemeriksaan tetap tertahan lewat pemindai barcode, yang menampilkan karantinanya sendiri, dan rencana AI, yang tidak bisa menampilkan jendelanya."""

    def setUp(self):
        super().setUp()
        warehouse = self.env['stock.warehouse'].create({'name': 'Gudang Jalur Mutu', 'code': 'GJM'})
        product = self.env['product.product'].create({'name': 'Alat Jalur Mutu', 'type': 'consu', 'is_storable': True})
        operation, source = warehouse.in_type_id, self.env.ref('stock.stock_location_suppliers')
        self.env['clickerp.quality.point'].create({
            'title': 'Uji jalur', 'picking_type_ids': [Command.set(operation.ids)], 'product_ids': [Command.set(product.ids)]})
        place = {'location_id': source.id, 'location_dest_id': operation.default_location_dest_id.id}
        self.picking = self.env['stock.picking'].create({'picking_type_id': operation.id, **place, 'move_ids': [
            Command.create({'product_id': product.id, 'product_uom_qty': 2, **place})]})
        self.picking.action_confirm()
        self.picking.quality_check_ids.do_fail()

    def test_barcode_asks_what_to_do_with_the_failed_goods(self):
        res = self.env['clickerp.barcode.service'].validate('stock.picking', self.picking.id)
        self.assertEqual((res['status'], res['quality'], res['failed']['titles']), ('warning', 'failed', 'Uji jalur'))
        self.assertTrue(res['failed']['can_quarantine'])
        self.assertNotIn('clickerp.quality', res['message'], 'nama teknis tidak ditampilkan')
        self.assertNotEqual(self.picking.state, 'done')

    def test_ai_step_is_reported_as_unfinished(self):
        step = {'kind': 'method', 'model': 'stock.picking', 'res_ids': self.picking.ids, 'method': 'button_validate'}
        with self.assertRaisesRegex(UserError, 'Barang Gagal Pemeriksaan'):
            execute_step(self.env, step)
        self.assertNotEqual(self.picking.state, 'done')
