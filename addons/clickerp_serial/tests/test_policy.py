from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import SerialCommon


@tagged('post_install', '-at_install', 'clickerp_serial')
class TestPolicy(SerialCommon):

    def test_nothing_changes_before_start(self):
        self.assertFalse(self.policy.running)
        self.assertFalse(self.device.tracking, 'produk belum dilacak selama belum dimulai')
        picking = self.transfer([(self.device, 2)])
        self.assertTrue(picking.button_validate())
        self.assertEqual(picking.state, 'done')

    def test_start_tracks_the_chosen_categories_only(self):
        before = self.device.with_company(self.company).total_value
        self.begin(outgoing='reason')
        self.assertEqual((self.device.tracking, self.other.tracking, self.cable.tracking), ('serial', 'serial', False))
        self.assertEqual(self.device.with_company(self.company).total_value, before, 'nilai persediaan tidak berubah')
        self.assertTrue(self.keeper.has_group('stock.group_production_lot'), 'nomor seri terlihat')

    def test_start_needs_something_to_track(self):
        self.env['product.category'].search([]).serial_rule = 'inherit'
        self.env['product.template'].search([('serial_rule', '!=', 'category')]).serial_rule = 'category'
        with self.assertRaises(UserError):
            self.begin(outgoing='reason')

    def test_start_needs_a_stage(self):
        with self.assertRaises(UserError):
            self.begin()

    def test_each_operation_has_its_own_choice(self):
        self.begin(outgoing='required')
        self.assertEqual((self.warehouse.out_type_id.serial_mode, self.warehouse.in_type_id.serial_mode), ('required', 'off'))
        receipt = self.transfer([(self.device, 2)], 'in_type_id')
        self.assertTrue(receipt.button_validate())
        self.assertEqual(receipt.state, 'done', 'penerimaan tidak meminta nomor')
        self.policy.stage_ids.filtered(lambda s: s.picking_type_id == self.warehouse.in_type_id).mode = 'required'
        self.assertEqual(self.warehouse.in_type_id.serial_mode, 'required', 'perubahan langsung berlaku')
        self.ask(self.transfer([(self.device, 2)], 'in_type_id'))

    def test_presets(self):
        self.policy.action_preset_shipping()
        modes = {s.picking_type_id.code: s.mode for s in self.policy.stage_ids}
        self.assertEqual((modes['outgoing'], modes['incoming']), ('reason', 'off'))
        self.policy.action_preset_receiving()
        modes = {s.picking_type_id.code: s.mode for s in self.policy.stage_ids}
        self.assertEqual((modes['outgoing'], modes['incoming']), ('reason', 'reason'))

    def test_stop_keeps_the_numbers(self):
        self.begin(outgoing='required')
        picking = self.send([(self.device, 1)], 'A-1')
        self.policy.action_stop()
        self.assertEqual(picking.move_line_ids.lot_id.name, 'A-1')
        after = self.transfer([(self.device, 1)])
        self.assertTrue(after.button_validate())
        self.assertEqual(after.state, 'done', 'tidak lagi meminta nomor')

    def test_production_knows_two_choices(self):
        stage = self.policy.stage_ids.filtered(lambda s: s.picking_type_id.code == 'mrp_operation')[:1]
        stage.mode = 'required'
        with self.assertRaises(ValidationError):
            stage.mode = 'reason'

    def test_new_product_and_moved_product_follow_the_category(self):
        self.begin(outgoing='reason')
        fresh = self.env['product.product'].create({'name': 'Alat Baru', 'type': 'consu', 'is_storable': True, 'categ_id': self.categ.id})
        self.assertEqual(fresh.tracking, 'serial')
        self.cable.product_tmpl_id.categ_id = self.categ
        self.assertEqual(self.cable.tracking, 'serial')

    def test_product_may_differ_from_its_category(self):
        self.begin(outgoing='reason')
        self.device.product_tmpl_id.serial_rule = 'none'
        self.assertFalse(self.device.tracking)
        self.cable.product_tmpl_id.serial_rule = 'serial'
        self.assertEqual(self.cable.tracking, 'serial')

    def test_untracked_products_outside_the_rules_are_left_alone(self):
        free = self.env['product.product'].create({'name': 'Dilacak Sendiri', 'type': 'consu', 'is_storable': True, 'tracking': 'lot',
                                                   'categ_id': self.env['product.category'].create({'name': 'Bebas'}).id})
        self.begin(outgoing='reason')
        self.assertEqual(free.tracking, 'lot')

    def test_numbered_stock_blocks_switching_off(self):
        self.begin(incoming='required', outgoing='reason')
        receipt = self.transfer([(self.device, 1)], 'in_type_id')
        entry = self.ask(receipt)
        entry.line_ids.serials = 'STOK-1'
        entry.action_confirm()
        with self.assertRaises(UserError):
            self.device.product_tmpl_id.serial_rule = 'none'

    def test_only_the_manager_decides(self):
        with self.assertRaises(AccessError):
            self.policy.with_user(self.keeper).action_start()
        with self.assertRaises(AccessError):
            self.policy.stage_ids[:1].with_user(self.keeper).mode = 'required'
        self.policy.with_user(self.manager).stage_ids.filtered(lambda s: s.picking_type_id.code == 'outgoing').mode = 'reason'
        self.policy.with_user(self.manager).action_start()
        self.assertTrue(self.policy.running)

    def test_new_warehouse_gets_its_rows(self):
        self.begin(outgoing='reason')
        fresh = self.env['stock.warehouse'].create({'name': 'Gudang Baru', 'code': 'GBR'})
        self.env['clickerp.serial.policy'].with_user(self.manager)._open()
        stage = self.policy.stage_ids.filtered(lambda s: s.picking_type_id == fresh.out_type_id)
        self.assertEqual(stage.mode, 'off', 'gudang baru tidak ikut meminta sebelum dipilih')

    def test_other_company_is_untouched(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Seri Lain'})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', other.id)], limit=1)
        flags = (warehouse.out_type_id.use_create_lots, warehouse.out_type_id.use_existing_lots)
        self.begin(outgoing='required')
        self.assertEqual((warehouse.out_type_id.use_create_lots, warehouse.out_type_id.use_existing_lots), flags)

    def test_company_that_never_started_is_not_asked(self):
        """Barang dipakai bersama: perusahaan lain tidak ikut dimintai nomor."""
        other = self.env['res.company'].create({'name': 'Perusahaan Belum Mulai'})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', other.id)], limit=1)
        self.begin(outgoing='required')
        self.env.user.company_ids += other
        env = self.env(context={'allowed_company_ids': [other.id]})
        self.env['stock.quant'].with_company(other)._update_available_quantity(self.device, warehouse.lot_stock_id, 5)
        picking = env['stock.picking'].create({'picking_type_id': warehouse.out_type_id.id, 'location_id': warehouse.lot_stock_id.id, 'location_dest_id': self.customers.id, 'move_ids': [
            (0, 0, {'product_id': self.device.id, 'product_uom_qty': 2, 'location_id': warehouse.lot_stock_id.id, 'location_dest_id': self.customers.id})]})
        picking.action_confirm()
        picking.action_assign()
        picking.button_validate()
        self.assertEqual(picking.state, 'done')

    def test_finished_goods_do_not_need_a_number_when_off(self):
        self.begin(outgoing='reason')
        order = self.env['mrp.production'].create({'product_id': self.device.id, 'product_qty': 1, 'picking_type_id': self.warehouse.manu_type_id.id,
                                                   'move_raw_ids': [(0, 0, {'product_id': self.cable.id, 'product_uom_qty': 1})]})
        order.action_confirm()
        order.qty_producing = 1
        order.move_raw_ids.picked = True
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
