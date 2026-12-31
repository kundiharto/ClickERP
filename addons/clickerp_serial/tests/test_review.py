"""Temuan tinjauan terpisah, satu tes per keadaan."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import SerialCommon


@tagged('post_install', '-at_install', 'clickerp_serial')
class TestReview(SerialCommon):

    def receive(self, names, location=None):
        receipt = self.transfer([(self.device, len(names))], 'in_type_id')
        if location:
            receipt.move_line_ids.location_dest_id = location
        entry = self.ask(receipt)
        entry.line_ids.serials = '\n'.join(names)
        entry.action_confirm()
        self.assertEqual(receipt.state, 'done')
        return self.env['stock.lot'].search([('product_id', '=', self.device.id), ('name', 'in', names)])

    def only_numbered(self):
        self.env['stock.quant']._update_available_quantity(self.device, self.stock, -10)

    def where(self, lot):
        return self.env['stock.quant'].search([('lot_id', '=', lot.id), ('quantity', '!=', 0), ('location_id.usage', '!=', 'supplier')]).mapped(lambda q: (q.location_id.usage, q.quantity))

    # ---------------------------------------------------------------- nomor yang sudah dikenal
    def test_number_held_by_another_delivery(self):
        self.begin(incoming='required', outgoing='reason')
        self.only_numbered()
        lots = self.receive(['S-1', 'S-2'])
        first = self.transfer([(self.device, 1)])
        held = first.move_line_ids.lot_id
        self.assertTrue(held)
        second = self.transfer([(self.device, 1)], partner=self.rival)
        entry = self.ask(second)
        entry.line_ids.serials = held.name        # petugas mengambil unit yang disisihkan untuk pengiriman pertama
        entry.action_confirm()
        self.assertEqual(second.state, 'done')
        self.assertEqual(self.where(held), [('customer', 1)], 'nomornya hanya ada di satu tempat')
        self.assertEqual(first.move_line_ids.lot_id, lots - held, 'pengiriman pertama mendapat unit yang lain')

    def test_number_already_picked_elsewhere_is_refused(self):
        self.begin(incoming='required', outgoing='reason')
        self.only_numbered()
        self.receive(['S-1', 'S-2'])
        first = self.transfer([(self.device, 1)])
        first.move_line_ids.picked = True
        entry = self.ask(self.transfer([(self.device, 1)], partner=self.rival))
        entry.line_ids.serials = first.move_line_ids.lot_id.name
        with self.assertRaisesRegex(UserError, first.name):
            entry.action_confirm()

    def test_number_on_another_shelf(self):
        self.begin(incoming='required', outgoing='reason')
        shelf = self.env['stock.location'].create({'name': 'Rak 2', 'location_id': self.stock.id})
        lot = self.receive(['S-1'], location=shelf)
        picking = self.transfer([(self.device, 1)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'S-1'
        entry.action_confirm()
        self.assertEqual(self.where(lot), [('customer', 1)])
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.device, self.stock), 10, 'stok lama di rak lain tidak berkurang')

    def test_machine_choice_is_shown_and_can_be_changed(self):
        self.begin(incoming='required', outgoing='required')
        self.only_numbered()
        lots = self.receive(['S-1', 'S-2'])
        picking = self.transfer([(self.device, 1)])
        chosen = picking.move_line_ids.lot_id
        entry = self.ask(picking)
        self.assertEqual(entry.line_ids.serials, chosen.name)
        entry.line_ids.serials = (lots - chosen).name
        entry.action_confirm()
        self.assertEqual((picking.state, picking.move_line_ids.lot_id), ('done', lots - chosen))

    def test_unknown_number_when_all_stock_is_numbered(self):
        self.begin(incoming='required', outgoing='reason')
        self.only_numbered()
        self.receive(['S-1'])
        entry = self.ask(self.transfer([(self.device, 1)]))
        entry.line_ids.serials = 'S-9'
        with self.assertRaisesRegex(UserError, 'S-1'):
            entry.action_confirm()
        entry.line_ids.write({'serials': False, 'skip': 'unreadable'})
        with self.assertRaises(UserError):
            entry.action_confirm()

    def test_partial_return_confirms_which_one_came_back(self):
        self.begin(outgoing='reason', incoming='reason')
        sent = self.send([(self.device, 3)], 'A-1\nA-2\nA-3')
        back = self.env['stock.picking'].browse(sent.sudo().action_return()['res_id'])
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        entry = self.ask(back.with_user(self.keeper))
        entry.line_ids.serials = 'A-3'
        entry.action_confirm()
        self.assertEqual((back.state, back.move_line_ids.lot_id.name), ('done', 'A-3'))

    def test_wrong_number_can_be_corrected(self):
        self.begin(outgoing='required')
        picking = self.transfer([(self.device, 2)])
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(picking.action_serial_entry()['res_id'])
        entry.line_ids.serials = 'SALAH-1\nA-2'
        entry.action_save()
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(picking.action_serial_entry()['res_id'])
        self.assertEqual(sorted(entry.line_ids.serials.split('\n')), ['A-2', 'SALAH-1'])
        entry.line_ids.serials = 'A-1\nA-2'
        entry.action_save()
        self.assertTrue(picking.button_validate(), 'sudah dicocokkan, jadi tidak ditanya lagi')
        self.assertEqual(sorted(picking.move_line_ids.lot_id.mapped('name')), ['A-1', 'A-2'])

    def test_skip_can_be_undone(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 1)])
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(picking.action_serial_entry()['res_id'])
        entry.line_ids.skip = 'none'
        entry.action_save()
        self.assertEqual(picking.move_line_ids.serial_skip, 'none')
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(picking.action_serial_entry()['res_id'])
        entry.line_ids.write({'serials': 'A-1', 'skip': False})
        entry.action_save()
        self.assertEqual((picking.move_line_ids.lot_name, picking.move_line_ids.serial_skip), ('A-1', False))

    def test_same_number_on_two_rows(self):
        self.begin(outgoing='reason')
        picking = self.env['stock.picking'].create({'picking_type_id': self.warehouse.out_type_id.id, 'partner_id': self.partner.id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id,
                                                    'move_ids': [Command.create({'product_id': self.device.id, 'product_uom_qty': 1, 'location_id': self.stock.id, 'location_dest_id': self.customers.id, 'description_picking': text,
                                                                                 'sequence': n}) for n, text in enumerate(('Biru', 'Merah'))]})
        picking.action_confirm()
        picking.action_assign()
        entry = self.ask(picking.with_user(self.keeper))
        if len(entry.line_ids) < 2:
            self.skipTest('mesin stok menggabungkan kedua barisnya')
        entry.line_ids.serials = 'X-1'
        with self.assertRaisesRegex(UserError, 'X-1'):
            entry.action_confirm()

    def test_stale_window(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'A-1\nA-2'
        picking.sudo().move_ids.quantity = 1
        with self.assertRaises(UserError):
            entry.action_confirm()

    # ---------------------------------------------------------------- pengaturan
    def test_warehouse_manager_marks_the_category(self):
        root = self.root.with_user(self.manager)
        root.serial_rule = 'none'
        self.assertEqual(self.root.serial_effective, 'none')
        with self.assertRaises(AccessError):
            root.name = 'Diganti'
        with self.assertRaises(AccessError):
            self.root.with_user(self.keeper).serial_rule = 'serial'
        seller = new_test_user(self.env, 'seri_penjual', 'base.group_user,sales_team.group_sale_manager')
        with self.assertRaises(AccessError):
            self.root.with_user(seller).serial_rule = 'serial'

    def test_goods_with_batch_numbers_keep_asking(self):
        paint = self.env['product.product'].create({'name': 'Larutan Berlot', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        self.begin(outgoing='reason')
        self.policy.action_stop()
        receipt = self.transfer([(paint, 5)], 'in_type_id')
        with self.assertRaises(UserError):
            receipt.button_validate()

    def test_goods_tracked_by_hand_stay_tracked(self):
        for running in (False, True):
            if running:
                self.begin(outgoing='reason')
            product = self.env['product.product'].create({'name': 'Dilacak Tangan', 'type': 'consu', 'is_storable': True, 'tracking': 'serial'})
            self.env.invalidate_all()
            self.assertEqual(product.tracking, 'serial')
            product.product_tmpl_id.categ_id = self.env['product.category'].create({'name': 'Lain'})
            self.assertEqual(product.tracking, 'serial')

    def test_leaving_the_rule_stops_the_question(self):
        self.begin(outgoing='required')
        self.root.serial_rule = 'inherit'
        self.assertFalse(self.device.tracking)
        self.assertTrue(self.transfer([(self.device, 1)]).button_validate())

    def test_moving_to_a_free_category(self):
        self.begin(outgoing='required')
        self.device.product_tmpl_id.categ_id = self.env['product.category'].create({'name': 'Tanpa Aturan'})
        self.assertFalse(self.device.tracking)

    def test_untracking_after_stop(self):
        self.begin(outgoing='required')
        self.policy.action_stop()
        self.root.serial_rule = 'none'
        self.assertFalse(self.device.tracking)

    # ---------------------------------------------------------------- layar lain
    def produce(self):
        order = self.env['mrp.production'].create({'product_id': self.device.id, 'product_qty': 2, 'picking_type_id': self.warehouse.manu_type_id.id,
                                                   'move_raw_ids': [(0, 0, {'product_id': self.cable.id, 'product_uom_qty': 1})]})
        order.action_confirm()
        order.qty_producing = 2
        order.move_raw_ids.picked = True
        return order

    def test_production_does_not_invent_numbers(self):
        self.begin(outgoing='reason')
        order = self.produce()
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        self.assertFalse(order.lot_producing_ids | order.move_finished_ids.move_line_ids.lot_id)
        self.assertEqual(self.ask(self.transfer([(self.device, 1)])).line_ids.needed, 1)

    def test_required_production_asks(self):
        self.begin(mrp_operation='required')
        order = self.produce()
        with self.assertRaises(UserError):
            order.button_mark_done()
        order.lot_producing_ids = [Command.create({'name': n, 'product_id': self.device.id}) for n in ('P-1', 'P-2')]
        order.button_mark_done()
        self.assertEqual(sorted(order.move_finished_ids.move_line_ids.lot_id.mapped('name')), ['P-1', 'P-2'])

    def test_repair_scrap_and_unbuild_go_on(self):
        self.begin(outgoing='reason')
        repair = self.env['repair.order'].create({'product_id': self.device.id, 'product_qty': 1, 'picking_type_id': self.warehouse.repair_type_id.id, 'partner_id': self.partner.id})
        repair.action_validate()
        repair.action_repair_done()
        self.assertEqual(repair.state, 'done')
        self.assertTrue(repair.lot_id.serial_placeholder)
        self.assertFalse(self.env['stock.quant'].search_count([('lot_id', '=', repair.lot_id.id), ('location_id.usage', '=', 'internal'), ('quantity', '!=', 0)]), 'penandanya tidak tertinggal di stok')
        order = self.produce()
        order.button_mark_done()
        undo = self.env['mrp.unbuild'].create({'mo_id': order.id, 'product_id': self.device.id, 'product_qty': 1, 'location_id': self.stock.id})
        undo.action_unbuild()
        self.assertEqual(undo.state, 'done')
        self.assertFalse(self.env['stock.quant'].search_count([('product_id', '=', self.device.id), ('location_id.usage', '=', 'internal'), ('quantity', '<', 0)]))

    def test_scrap_old_stock(self):
        self.begin(outgoing='reason')
        scrap = self.env['stock.move'].create({'product_id': self.device.id, 'quantity': 1, 'location_id': self.stock.id, 'is_scrap': True, 'company_id': self.company.id,
                                               'location_dest_id': self.env['stock.location'].search([('usage', '=', 'inventory'), ('company_id', '=', self.company.id)], limit=1).id})
        scrap.action_scrap()
        self.assertEqual(scrap.state, 'done')
        self.assertEqual(self.device.with_context(location=self.stock.id).qty_available, 9)

    # ---------------------------------------------------------------- jalur validasi lain
    def test_validate_from_draft(self):
        self.begin(outgoing='reason')
        picking = self.env['stock.picking'].create({'picking_type_id': self.warehouse.out_type_id.id, 'partner_id': self.partner.id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id,
                                                    'move_ids': [Command.create({'product_id': self.device.id, 'product_uom_qty': 1, 'location_id': self.stock.id, 'location_dest_id': self.customers.id})]})
        self.assertEqual(picking.state, 'draft')
        entry = self.ask(picking.with_user(self.keeper))
        entry.line_ids.serials = 'A-1'
        entry.action_confirm()
        self.assertEqual((picking.state, picking.move_line_ids.lot_id.name), ('done', 'A-1'))

    def batch(self, *pickings):
        batch = self.env['stock.picking.batch'].create({'picking_ids': [Command.set([p.id for p in pickings])], 'picking_type_id': self.warehouse.out_type_id.id})
        batch.action_confirm()
        return batch

    def test_batch_with_picked_goods(self):
        self.begin(outgoing='reason')
        one, two = self.transfer([(self.device, 1)]), self.transfer([(self.other, 1)])
        batch = self.batch(one, two)
        one.sudo().move_line_ids.picked = True
        entry = self.ask_batch(batch)
        self.assertEqual(entry.line_ids.product_id, self.device, 'yang belum diambil tidak ditanya')
        entry.line_ids.serials = 'A-1'
        entry.action_confirm()
        self.assertEqual((one.state, two.state, two.batch_id), ('done', 'assigned', self.env['stock.picking.batch']))
        self.assertEqual((one.batch_id, batch.state), (batch, 'done'))

    def test_batch_with_nothing_picked(self):
        self.begin(outgoing='optional')
        one, two = self.transfer([(self.device, 1)]), self.transfer([(self.other, 1)])
        batch = self.batch(one, two)
        self.ask_batch(batch).action_confirm()
        self.assertEqual((one.state, two.state, batch.state), ('done', 'done', 'done'))

    def ask_batch(self, batch):
        action = batch.action_done()
        self.assertEqual(action['res_model'], 'clickerp.serial.entry')
        return self.env['clickerp.serial.entry'].browse(action['res_id'])

    # ---------------------------------------------------------------- layar pindai
    def scan(self, picking, *codes, ctx=None):
        Service = self.env['clickerp.barcode.service'].with_user(self.keeper)
        for code in codes:
            res = Service.scan('stock.picking', picking.id, code, ctx or {})
            ctx = res.get('ctx')
        return res

    def test_scanning_a_number_held_elsewhere(self):
        self.begin(incoming='required', outgoing='required')
        self.only_numbered()
        self.receive(['S-1', 'S-2'])
        first, second = self.transfer([(self.device, 1)]), self.transfer([(self.device, 1)])
        held = first.move_line_ids.lot_id
        res = self.scan(second, 'SN-ALAT', held.name.lower())
        self.assertNotEqual(res['status'], 'error', res['message'])
        self.assertTrue(self.env['clickerp.barcode.service'].with_user(self.keeper).validate('stock.picking', second.id).get('done'))
        self.assertEqual((second.move_line_ids.lot_id, len(second.move_line_ids)), (held, 1))
        self.assertEqual(self.where(held), [('customer', 1)])

    def test_unscanned_choice_is_not_shipped(self):
        self.begin(incoming='required', outgoing='required')
        self.only_numbered()
        self.receive(['S-1'])
        picking = self.transfer([(self.device, 1)])
        res = self.env['clickerp.barcode.service'].with_user(self.keeper).validate('stock.picking', picking.id)
        self.assertFalse(res.get('done'), 'nomor pilihan mesin belum dicocokkan dengan barangnya')

    def test_scanning_a_number_sent_before(self):
        self.begin(outgoing='reason')
        sent = self.send([(self.device, 1)], 'A-1', partner=self.rival)
        res = self.scan(self.transfer([(self.device, 1)]), 'SN-ALAT', 'A-1')
        self.assertEqual(res['status'], 'error')
        self.assertIn(sent.name, res['message'])

    def test_pack_reserved_before_start(self):
        picking = self.env['stock.picking'].create({'picking_type_id': self.warehouse.out_type_id.id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id, 'move_ids': [
            Command.create({'product_id': self.device.id, 'product_uom_qty': 1, 'uom_id': self.env.ref('uom.product_uom_pack_6').id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id})]})
        picking.action_confirm()
        picking.action_assign()
        self.begin(outgoing='required')
        for n in range(6):
            self.scan(picking, 'SN-ALAT', f'D-{n}')
        self.assertTrue(self.env['clickerp.barcode.service'].with_user(self.keeper).validate('stock.picking', picking.id).get('done'))
        self.assertEqual((picking.state, picking.move_ids.quantity, len(picking.move_line_ids.lot_id)), ('done', 1, 6))

    def test_counting_old_stock(self):
        self.begin(outgoing='reason')
        Service = self.env['clickerp.barcode.service'].with_user(self.manager)
        ctx = {'location_id': self.stock.id}
        for _n in range(3):
            res = Service.count_scan('SN-ALAT', ctx)
            self.assertEqual(res['status'], 'ok', res['message'])
            ctx = res['ctx']
        quant = self.env['stock.quant'].search([('product_id', '=', self.device.id), ('location_id', '=', self.stock.id)])
        self.assertEqual((len(quant), quant.inventory_quantity), (1, 3), 'stok lama dihitung tanpa nomor')

    def test_known_number_replaces_the_old_count(self):
        self.begin(outgoing='reason', incoming='required')
        self.receive(['S-1'])
        self.manager.group_ids += self.env.ref('clickerp_barcode.group_barcode_manager')
        Service, ctx = self.env['clickerp.barcode.service'].with_user(self.manager), {'location_id': self.stock.id}
        for _n in range(10):
            ctx = Service.count_scan('SN-ALAT', ctx)['ctx']
        ctx = Service.count_scan('SN-ALAT', ctx)['ctx']
        res = Service.count_scan('S-1', ctx)
        self.assertEqual(res['status'], 'ok', res['message'])
        Service.count_apply(self.env['stock.quant'].search([('product_id', '=', self.device.id), ('location_id', '=', self.stock.id)]).ids)
        self.assertEqual(self.device.with_context(location=self.stock.id).qty_available, 11)

    def test_foreign_code_while_counting_is_still_foreign(self):
        self.begin(outgoing='reason')
        self.env['stock.lot'].create({'name': 'MILIK-LAIN', 'product_id': self.other.id})
        Service = self.env['clickerp.barcode.service'].with_user(self.manager)
        ctx = Service.count_scan('SN-ALAT', {'location_id': self.stock.id})['ctx']
        self.assertEqual(Service.count_scan('BELUM-TERDAFTAR', dict(ctx))['status'], 'unknown')
        self.assertFalse(self.env['stock.lot'].search([('name', '=', 'BELUM-TERDAFTAR')]))
        Service.count_scan('MILIK-LAIN', dict(ctx))
        self.assertFalse(self.env['stock.lot'].search([('name', '=', 'MILIK-LAIN'), ('product_id', '=', self.device.id)]))

    # ---------------------------------------------------------------- tinjauan kedua
    def test_taking_a_number_from_a_half_picked_delivery(self):
        self.begin(incoming='required', outgoing='reason')
        self.receive(['S-1', 'S-2'])
        first = self.transfer([(self.device, 2)])
        self.assertEqual(sorted(first.move_line_ids.lot_id.mapped('name')), ['S-1', 'S-2'])
        first.move_line_ids.filtered(lambda l: l.lot_id.name == 'S-2').sudo().write({'picked': True, 'serial_checked': True})
        second = self.transfer([(self.device, 1)], partner=self.rival)
        entry = self.ask(second)
        entry.line_ids.serials = 'S-1'
        entry.action_confirm()
        taken = self.env['stock.lot'].search([('name', '=', 'S-1'), ('product_id', '=', self.device.id)])
        self.assertEqual(self.where(taken), [('customer', 1)])
        self.assertEqual((sum(first.move_line_ids.mapped('quantity')), first.move_line_ids.lot_id.mapped('name')), (2, ['S-2']), 'jumlah dan isian pengiriman pertama tetap')

    def test_typed_numbers_elsewhere_survive(self):
        self.begin(incoming='required', outgoing='reason')
        self.receive(['S-3'])
        first = self.transfer([(self.device, 3)])
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(first.action_serial_entry()['res_id'])
        entry.line_ids.serials = 'S-3\nA-1\nA-2'
        entry.action_save()
        first.move_line_ids.filtered(lambda l: l.lot_id.name == 'S-3').sudo().serial_checked = False
        second = self.transfer([(self.device, 1)])
        entry = self.ask(second)
        entry.line_ids.serials = 'S-3'
        entry.action_confirm()
        self.assertEqual((sorted(filter(None, first.move_line_ids.mapped('lot_name'))), sum(first.move_line_ids.mapped('quantity'))), (['A-1', 'A-2'], 3))

    def negative(self):
        return self.env['stock.quant'].search_count([('product_id', '=', self.device.id), ('location_id.usage', '=', 'internal'), ('quantity', '<', 0)])

    def test_old_unit_from_another_shelf(self):
        self.begin(incoming='required', outgoing='reason')
        shelf = self.env['stock.location'].create({'name': 'Rak 2', 'location_id': self.stock.id})
        for values in ({'serials': 'A-9'}, {'serials': False, 'skip': 'none'}):
            self.receive([f"S-{'a' if values['serials'] else 'b'}"], location=shelf)
            picking = self.transfer([(self.device, 1)])
            self.assertEqual(picking.move_line_ids.location_id, shelf, 'mesin mendahulukan yang bernomor')
            entry = self.ask(picking)
            entry.line_ids.write(values)
            entry.action_confirm()
            self.assertEqual((picking.state, self.negative()), ('done', 0))
            self.device.with_context(location=shelf.id)
            self.env['stock.quant']._update_available_quantity(self.device, shelf, -1, lot_id=self.env['stock.quant'].search([('product_id', '=', self.device.id), ('location_id', '=', shelf.id), ('quantity', '>', 0)]).lot_id)

    def test_three_step_delivery(self):
        self.warehouse.delivery_steps = 'pick_pack_ship'
        self.begin(outgoing='reason', incoming='required')
        self.only_numbered()
        self.receive(['S-1', 'S-2'])
        orders = []
        for partner in (self.partner, self.rival):
            order = self.env['sale.order'].create({'partner_id': partner.id, 'warehouse_id': self.warehouse.id, 'order_line': [Command.create({'product_id': self.device.id, 'product_uom_qty': 1})]})
            order.with_context(skip_duplicate_check=True).action_confirm()
            orders.append(order)
        for _step in range(4):
            for picking in (orders[0] | orders[1]).picking_ids.filtered(lambda p: p.picking_type_id.code != 'outgoing' and p.state == 'assigned'):
                picking.move_ids.picked = True
                picking.button_validate()
        ships = [order.picking_ids.filtered(lambda p: p.picking_type_id.code == 'outgoing') for order in orders]
        self.assertEqual([s.state for s in ships], ['assigned', 'assigned'])
        held = ships[0].move_line_ids.lot_id
        entry = self.ask(ships[1].with_user(self.keeper))
        entry.line_ids.serials = held.name
        entry.action_confirm()
        self.assertEqual((ships[1].move_line_ids.lot_id, ships[0].state, len(ships[0].move_line_ids.lot_id)), (held, 'assigned', 1), 'pengiriman pertama mendapat gantinya')
        self.assertNotEqual(ships[0].move_line_ids.lot_id, held)

    def test_offered_numbers_do_not_block_the_scanner(self):
        self.begin(incoming='required', outgoing='optional')
        self.only_numbered()
        self.receive(['S-1'])
        picking = self.transfer([(self.device, 1)])
        self.assertTrue(self.env['clickerp.barcode.service'].with_user(self.keeper).validate('stock.picking', picking.id).get('done'))

    def test_unbuild_returns_the_components_with_their_batch(self):
        self.begin(outgoing='reason')
        battery = self.env['product.product'].create({'name': 'Baterai', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        batch = self.env['stock.lot'].create({'name': 'B-1', 'product_id': battery.id})
        self.env['stock.quant']._update_available_quantity(battery, self.stock, 5, lot_id=batch)
        order = self.env['mrp.production'].create({'product_id': self.device.id, 'product_qty': 1, 'picking_type_id': self.warehouse.manu_type_id.id, 'move_raw_ids': [Command.create({'product_id': battery.id, 'product_uom_qty': 1})]})
        order.action_confirm()
        order.action_assign()
        order.qty_producing = 1
        order.move_raw_ids.picked = True
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        undo = self.env['mrp.unbuild'].create({'mo_id': order.id, 'product_id': self.device.id, 'product_qty': 1, 'location_id': self.stock.id, 'location_dest_id': self.stock.id})
        undo.action_unbuild()
        self.assertEqual(undo.state, 'done')
        self.assertEqual(self.env['stock.quant']._get_available_quantity(battery, self.stock, lot_id=batch), 5)
        self.assertFalse(self.env['stock.lot'].search([('serial_placeholder', '=', True), ('product_id', '=', self.device.id)]))

    def test_repair_from_a_return_keeps_its_quantity(self):
        self.begin(outgoing='reason')
        receipt = self.transfer([(self.device, 1)], 'in_type_id')
        receipt.button_validate()
        repair = self.env['repair.order'].create({'product_id': self.device.id, 'picking_id': receipt.id, 'picking_type_id': self.warehouse.repair_type_id.id, 'partner_id': self.partner.id})
        self.assertEqual(repair.product_qty, 1)
        repair.action_validate()
        repair.action_repair_done()
        self.assertEqual((repair.state, repair.product_qty, repair.move_id.quantity), ('done', 1, 1))

    def test_skipping_twice_needs_two_old_units(self):
        self.begin(incoming='required', outgoing='reason')
        self.env['stock.quant']._update_available_quantity(self.device, self.stock, -9)
        self.receive(['S-2'])
        picking = self.transfer([(self.device, 2)])
        Service = self.env['clickerp.barcode.service'].with_user(self.keeper)
        Service.serial_skip('stock.picking', picking.id, self.device.id, 'none', '', {})
        with self.assertRaises(UserError):
            Service.serial_skip('stock.picking', picking.id, self.device.id, 'none', '', {})

    def test_extra_goods_scanned_from_another_shelf(self):
        self.begin(incoming='required', outgoing='reason')
        shelf = self.env['stock.location'].create({'name': 'Rak 2', 'location_id': self.stock.id})
        lot = self.receive(['S-1'], location=shelf)
        picking = self.transfer([(self.cable, 1)])
        self.scan(picking, 'SN-KABEL')
        res = self.scan(picking, 'SN-ALAT', 'S-1')
        self.assertNotEqual(res['status'], 'error', res['message'])
        self.assertTrue(self.env['clickerp.barcode.service'].with_user(self.keeper).validate('stock.picking', picking.id).get('done'))
        self.assertEqual((self.where(lot), self.negative()), ([('customer', 1)], 0))

    def test_screens_that_show_the_tracking_still_open(self):
        """Pilihan pelacakannya milik produk; isian penggantinya di produksi dan pergerakan harus bisa menyebutkannya."""
        choices = dict(self.env['product.product'].fields_get(['tracking'])['tracking']['selection'])
        for model, field in (('mrp.production', 'product_tracking'), ('stock.move.line', 'tracking')):
            with self.subTest(model=model):
                self.assertEqual(dict(self.env[model].fields_get([field])[field]['selection']), choices)
                self.assertTrue(self.env[model].with_user(self.manager).get_views([(False, 'list'), (False, 'form')])['views'])
