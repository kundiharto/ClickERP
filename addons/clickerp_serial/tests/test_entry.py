from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import SerialCommon


@tagged('post_install', '-at_install', 'clickerp_serial')
class TestEntry(SerialCommon):

    def test_old_stock_is_numbered_when_it_leaves(self):
        self.begin(outgoing='reason')
        value = self.device.with_company(self.company).total_value
        picking = self.send([(self.device, 3)], 'A-1\nA-2\nA-3')
        self.assertEqual(picking.state, 'done')
        self.assertEqual(sorted(picking.move_line_ids.lot_id.mapped('name')), ['A-1', 'A-2', 'A-3'])
        self.assertEqual(self.device.with_context(location=self.stock.id).qty_available, 7)
        self.assertFalse(self.env['stock.quant'].search_count([('product_id', '=', self.device.id), ('location_id', '=', self.stock.id), ('quantity', '<', 0)]))
        self.assertAlmostEqual(self.device.with_company(self.company).total_value, value - 300)

    def test_one_window_for_the_whole_delivery(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2), (self.other, 1), (self.cable, 5)])
        entry = self.ask(picking)
        self.assertEqual([(line.product_id, line.needed) for line in entry.line_ids], [(self.device, 2), (self.other, 1)], 'aksesori tidak ditanya')
        entry.line_ids[0].serials, entry.line_ids[1].serials = 'A-1, A-2', 'B-1'
        entry.action_confirm()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(picking.move_ids.filtered(lambda m: m.product_id == self.cable).quantity, 5)

    def test_missing_needs_a_reason(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 2)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'A-1'
        with self.assertRaises(UserError):
            entry.action_confirm()
        entry.line_ids.skip = 'unreadable'
        entry.action_confirm()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(picking.move_line_ids.filtered(lambda l: not l.lot_id).mapped('serial_skip'), ['unreadable'])
        self.assertEqual(picking.move_line_ids.lot_id.mapped('name'), ['A-1'])

    def test_other_reason_needs_words(self):
        self.begin(outgoing='reason')
        entry = self.ask(self.transfer([(self.device, 1)]))
        entry.line_ids.skip = 'other'
        with self.assertRaises(UserError):
            entry.action_confirm()
        entry.line_ids.note = 'Label dilepas pelanggan'
        entry.action_confirm()

    def test_required_cannot_be_skipped(self):
        self.begin(outgoing='required')
        picking = self.transfer([(self.device, 1)])
        entry = self.ask(picking)
        entry.line_ids.skip = 'none'
        with self.assertRaises(UserError):
            entry.action_confirm()
        self.assertEqual(picking.state, 'assigned')

    def test_offered_may_be_left_empty(self):
        self.begin(outgoing='optional')
        picking = self.transfer([(self.device, 2)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'A-1'
        entry.action_confirm()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(picking.move_line_ids.filtered(lambda l: not l.lot_id).mapped('serial_skip'), ['skipped'])

    def test_too_many_and_repeated_numbers(self):
        self.begin(outgoing='reason')
        entry = self.ask(self.transfer([(self.device, 2)]))
        entry.line_ids.serials = 'A-1\nA-2\nA-3'
        with self.assertRaises(UserError):
            entry.action_confirm()
        entry.line_ids.serials = 'A-1\na-1'
        with self.assertRaises(UserError):
            entry.action_confirm()

    def test_number_already_with_another_customer(self):
        self.begin(outgoing='reason')
        first = self.send([(self.device, 1)], 'A-1', partner=self.rival)
        entry = self.ask(self.transfer([(self.device, 1)]))
        entry.line_ids.serials = 'a-1'
        with self.assertRaisesRegex(UserError, first.name):
            entry.action_confirm()

    def test_same_number_on_two_products_is_allowed(self):
        self.begin(outgoing='reason')
        self.send([(self.device, 1)], '1001')
        picking = self.send([(self.other, 1)], '1001')
        self.assertEqual(picking.state, 'done')

    def test_numbered_stock_is_used_as_is(self):
        self.begin(incoming='required', outgoing='required')
        receipt = self.transfer([(self.device, 2)], 'in_type_id')
        entry = self.ask(receipt)
        entry.line_ids.serials = 'S-1\nS-2'
        entry.action_confirm()
        self.assertEqual(receipt.state, 'done')
        picking = self.transfer([(self.device, 2)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'S-1\nS-2'
        entry.action_confirm()
        self.assertEqual(sorted(picking.move_line_ids.lot_id.mapped('name')), ['S-1', 'S-2'])
        self.assertEqual(len(self.env['stock.lot'].search([('product_id', '=', self.device.id)])), 2, 'nomornya tidak dibuat dua kali')

    def test_receiving_a_number_already_in_stock(self):
        self.begin(incoming='required')
        entry = self.ask(self.transfer([(self.device, 1)], 'in_type_id'))
        entry.line_ids.serials = 'S-1'
        entry.action_confirm()
        entry = self.ask(self.transfer([(self.device, 1)], 'in_type_id'))
        entry.line_ids.serials = 'S-1'
        with self.assertRaises(UserError):
            entry.action_confirm()

    def test_save_now_and_finish_later(self):
        self.begin(outgoing='required')
        picking = self.transfer([(self.device, 2)])
        action = picking.action_serial_entry()
        entry = self.env['clickerp.serial.entry'].with_user(self.keeper).browse(action['res_id'])
        entry.line_ids.serials = 'A-1'
        entry.action_save()
        self.assertEqual((picking.state, picking.serial_missing), ('assigned', 1))
        entry = self.ask(picking)
        self.assertEqual((entry.line_ids.needed, entry.line_ids.left, entry.line_ids.serials), (2, 1, 'A-1'))
        entry.line_ids.serials = 'A-1\nA-2'
        entry.action_confirm()
        self.assertEqual(sorted(picking.move_line_ids.lot_id.mapped('name')), ['A-1', 'A-2'])

    def test_partial_delivery_asks_for_what_leaves(self):
        self.begin(outgoing='required')
        picking = self.transfer([(self.device, 3)])
        picking.move_line_ids.sorted('id')[:1].write({'quantity': 1, 'picked': True})
        entry = self.ask(picking)
        self.assertEqual(entry.line_ids.needed, 1)
        entry.line_ids.serials = 'A-1'
        result = entry.action_confirm()
        self.assertEqual(result['res_model'], 'stock.backorder.confirmation', 'pertanyaan sisanya tetap muncul')

    def test_sold_by_the_dozen(self):
        self.begin(outgoing='required')
        picking = self.env['stock.picking'].create({'picking_type_id': self.warehouse.out_type_id.id, 'partner_id': self.partner.id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id, 'move_ids': [
            (0, 0, {'product_id': self.device.id, 'product_uom_qty': 1, 'uom_id': self.env.ref('uom.product_uom_pack_6').id, 'location_id': self.stock.id, 'location_dest_id': self.customers.id})]})
        picking.action_confirm()
        picking.action_assign()
        entry = self.ask(picking.with_user(self.keeper))
        self.assertEqual(entry.line_ids.needed, 6)
        entry.line_ids.serials = '\n'.join(f'D-{n}' for n in range(6))
        entry.action_confirm()
        self.assertEqual((picking.state, len(picking.move_line_ids.lot_id), picking.move_ids.quantity), ('done', 6, 1))

    def test_return_of_goods_sent_without_a_number(self):
        old = self.transfer([(self.device, 1)])
        old.button_validate()
        self.begin(outgoing='reason', incoming='reason')
        back = self.env['stock.picking'].browse(old.sudo().action_return()['res_id'])
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        entry = self.ask(back.with_user(self.keeper))
        entry.line_ids.serials = 'LAMA-9'
        entry.action_confirm()
        self.assertEqual((back.state, back.move_line_ids.lot_id.name), ('done', 'LAMA-9'))

    def test_skipped_goods_are_listed(self):
        self.begin(outgoing='reason')
        picking = self.transfer([(self.device, 1)])
        entry = self.ask(picking)
        entry.line_ids.skip = 'none'
        entry.action_confirm()
        action = self.env['ir.actions.act_window']._for_xml_id('clickerp_serial.action_serial_skipped')
        from odoo.tools.safe_eval import safe_eval
        self.assertIn(picking.move_line_ids, self.env['stock.move.line'].with_user(self.keeper).search(safe_eval(action['domain'])))

    def test_numbers_survive_when_something_else_holds_the_delivery(self):
        self.begin(outgoing='reason')
        self.env['clickerp.quality.point'].create({'title': 'Uji fungsi', 'picking_type_ids': [(6, 0, self.warehouse.out_type_id.ids)], 'product_ids': [(6, 0, self.device.ids)]})
        picking = self.transfer([(self.device, 1)])
        entry = self.ask(picking)
        entry.line_ids.serials = 'A-1'
        result = entry.action_confirm()
        self.assertEqual(result['tag'], 'display_notification')
        self.assertEqual((picking.state, picking.move_line_ids.lot_name or picking.move_line_ids.lot_id.name), ('assigned', 'A-1'))

    def test_several_deliveries_at_once(self):
        self.begin(outgoing='reason')
        both = self.transfer([(self.device, 1)]) | self.transfer([(self.other, 1)])
        entry = self.ask(both)
        self.assertTrue(entry.many)
        for number, line in enumerate(entry.line_ids):
            line.serials = f'X-{number}'
        entry.action_confirm()
        self.assertEqual(set(both.mapped('state')), {'done'})
