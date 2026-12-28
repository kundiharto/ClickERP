from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import MatchCommon


@tagged('post_install', '-at_install', 'clickerp_purchase_match', 'clickerp_over_receipt')
class TestOverReceipt(MatchCommon):
    """Barang yang datang melebihi pesanan ditanyakan sebelum masuk stok (RCV-01)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        role = cls.env.ref('clickerp_roles.role_warehouse', raise_if_not_found=False)
        cls.keeper = new_test_user(cls.env, 'gudang_lebih', groups='clickerp_roles.role_warehouse' if role else 'base.group_user,stock.group_stock_user')
        cls.buyer = new_test_user(cls.env, 'pembeli_lebih', groups='base.group_user,purchase.group_purchase_user')

    def _receipt(self, qty, ordered=10, product=None, **ctx):
        """Penerimaan yang jumlahnya diisi Staf Gudang, belum divalidasi."""
        po = self._po((product or self.goods, ordered, 100))
        po.user_id = self.buyer
        picking = po.picking_ids.with_user(self.keeper)
        picking.move_ids.write({'quantity': qty, 'picked': True})
        return po, picking

    def _window(self, action):
        self.assertIsInstance(action, dict)
        self.assertEqual(action['res_model'], 'clickerp.over.receipt')
        return self.env[action['res_model']].with_user(self.keeper).with_context(**action['context']).browse(action['res_id'])

    # ------------------------------------------------------------------ kapan ditanyakan
    def test_excess_asks_before_anything_moves(self):
        _po, picking = self._receipt(12)
        window = self._window(picking.button_validate())
        self.assertNotEqual(picking.state, 'done')
        self.assertEqual([(l.product_id, l.ordered, l.now, l.excess) for l in window.line_ids], [(self.goods, 10, 12, 2)])
        with Form(window) as form:     # jendelanya terbuka bagi Staf Gudang
            self.assertFalse(form.reason)

    def test_exact_and_short_quantities_are_untouched(self):
        _po, exact = self._receipt(10)
        self.assertIs(exact.button_validate(), True)
        self.assertEqual(exact.state, 'done')
        _po, short = self._receipt(7)
        self.assertEqual(short.button_validate()['res_model'], 'stock.backorder.confirmation')

    def test_tolerance_of_the_company_is_respected(self):
        self.company.receipt_qty_tolerance = 20
        _po, inside = self._receipt(12)
        self.assertIs(inside.button_validate(), True)
        _po, outside = self._receipt(12.5)
        self._window(outside.button_validate())
        with self.assertRaises(ValidationError):
            self.company.receipt_qty_tolerance = -1
        self.assertEqual(self.env['res.company'].create({'name': 'Perusahaan Tanpa Atur'}).receipt_qty_tolerance, 0)

    def test_compared_with_the_order_not_with_the_demand(self):
        """Backorder, satuan lain, dan barang yang tidak ada di order."""
        po, first = self._receipt(8)
        action = first.button_validate()
        self.env[action['res_model']].with_user(self.keeper).with_context(**action['context']).create({}).process()
        rest = (po.picking_ids - first).with_user(self.keeper)
        rest.move_ids.write({'quantity': 3, 'picked': True})
        line = self._window(rest.button_validate()).line_ids
        self.assertEqual((line.ordered, line.before, line.excess), (10, 8, 1))

        po = self._po((self.goods, 2, 100, self.dozen))
        dozen = po.picking_ids.with_user(self.keeper)
        dozen.move_ids.write({'quantity': dozen.move_ids.product_uom_qty, 'picked': True})
        self.assertIs(dozen.button_validate(), True)

        _po, other = self._receipt(10)
        stray = self._product('Tidak Dipesan')
        self.env['stock.move.line'].with_user(self.keeper).create({
            'picking_id': other.id, 'product_id': stray.id, 'quantity': 4, 'picked': True, 'uom_id': stray.uom_id.id,
            'location_id': other.location_id.id, 'location_dest_id': other.location_dest_id.id})
        window = self._window(other.button_validate())
        self.assertEqual((window.line_ids.product_id, window.line_ids.ordered, window.line_ids.excess), (stray, 0, 4))
        window.action_take_ordered()
        self.assertEqual((other.state, _po.order_line.product_id), ('done', self.goods), 'yang tidak dipesan tidak masuk dan tidak menambah baris order')
        self.assertFalse(other.move_ids.filtered(lambda m: m.product_id == stray and m.state == 'done' and m.quantity))

    def test_other_transfers_are_left_alone(self):
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        supplier = self.env.ref('stock.stock_location_suppliers')
        for operation, source, dest in ((warehouse.in_type_id, supplier, warehouse.lot_stock_id), (warehouse.int_type_id, warehouse.lot_stock_id, warehouse.lot_stock_id)):
            free = self.env['stock.picking'].create({
                'picking_type_id': operation.id, 'location_id': source.id, 'location_dest_id': dest.id, 'move_ids': [(0, 0, {
                    'product_id': self.goods.id, 'product_uom_qty': 1, 'location_id': source.id, 'location_dest_id': dest.id})]})
            free.action_confirm()
            free.move_ids.write({'quantity': 5, 'picked': True})
            self.assertIs(free.with_user(self.keeper).button_validate(), True, operation.name)
        po, picking = self._receipt(10)
        picking.button_validate()
        back = picking.sudo()._create_return()
        back.move_ids.product_uom_qty = 4
        back.action_confirm()
        back.move_ids.write({'quantity': 4, 'picked': True})
        self.assertIs(back.button_validate(), True)
        again = self.env['stock.picking'].browse(back.action_exchange()['res_id'])
        again.move_ids.write({'quantity': 4, 'picked': True})
        self.assertIs(again.button_validate(), True, 'pengganti barang retur bukan kelebihan')

    # ------------------------------------------------------------------ pilihannya
    def test_take_what_was_ordered(self):
        po, picking = self._receipt(12)
        self._window(picking.button_validate()).action_take_ordered()
        self.assertEqual((picking.state, picking.move_ids.quantity, po.order_line.qty_received), ('done', 10, 10))
        self.assertFalse(picking.over_receipt_reason)
        self.assertIn('diterima 10', str(po.message_ids[0].body) + str(po.message_ids[1].body))
        self.assertFalse(po.activity_ids.filtered(lambda a: a.summary == 'Penerimaan melebihi pesanan'))

    def test_take_everything_needs_a_reason_and_tells_the_buyer(self):
        po, picking = self._receipt(12)
        window = self._window(picking.button_validate())
        for empty in (False, '   '):
            window.reason = empty
            with self.assertRaisesRegex(UserError, 'alasannya'):
                window.action_take_all()
        window.reason = 'Bonus dari vendor'
        window.action_take_all()
        self.assertEqual((picking.state, po.order_line.qty_received, picking.over_receipt_reason), ('done', 12, 'Bonus dari vendor'))
        task = po.activity_ids.filtered(lambda a: a.summary == 'Penerimaan melebihi pesanan')
        self.assertEqual(task.user_id, self.buyer)
        self.assertIn('Bonus dari vendor', task.note)
        self.assertIn('datang 12', task.note)
        self.assertEqual(picking.message_ids.filtered(lambda m: 'Bonus dari vendor' in (m.body or '')).author_id, self.keeper.partner_id)

    def test_decision_survives_the_next_window_but_not_a_bigger_quantity(self):
        """Barang lain kurang: setelah alasan ditulis hanya backorder yang ditanyakan. Jumlah yang bertambah ditanyakan lagi."""
        pen = self._product('Pulpen')
        po = self._po((self.goods, 10, 100), (pen, 5, 10))
        picking = po.picking_ids.with_user(self.keeper)
        for move in picking.move_ids:
            move.write({'quantity': 12 if move.product_id == self.goods else 3, 'picked': True})
        window = self._window(picking.button_validate())
        window.reason = 'Bonus'
        action = window.action_take_all()
        self.assertEqual(action['res_model'], 'stock.backorder.confirmation')
        picking.move_ids.filtered(lambda m: m.product_id == self.goods).quantity = 15
        self._window(picking.button_validate())
        picking.move_ids.filtered(lambda m: m.product_id == self.goods).quantity = 12
        self.env[action['res_model']].with_user(self.keeper).with_context(**action['context']).create({}).process()
        self.assertEqual(picking.state, 'done')
        self.assertFalse(picking.backorder_ids.over_receipt_reason)

    def test_serial_numbers_are_chosen_by_people(self):
        tool = self._product('Mesin Seri', tracking='serial', is_storable=True)
        po = self._po((tool, 2, 100))
        picking = po.picking_ids.with_user(self.keeper)
        move = picking.move_ids
        move.move_line_ids.unlink()
        self.env['stock.move.line'].with_user(self.keeper).create([{
            'move_id': move.id, 'picking_id': picking.id, 'product_id': tool.id, 'uom_id': tool.uom_id.id, 'quantity': 1, 'lot_name': f'SN-{i}', 'picked': True,
            'location_id': move.location_id.id, 'location_dest_id': move.location_dest_id.id} for i in range(3)])
        window = self._window(picking.button_validate())
        with self.assertRaisesRegex(UserError, 'Hapus nomor yang tidak diterima'):
            window.action_take_ordered()
        move.move_line_ids.filtered(lambda l: l.lot_name == 'SN-1').unlink()
        self.assertIs(picking.button_validate(), True)
        self.assertEqual(set(move.move_line_ids.lot_id.mapped('name')), {'SN-0', 'SN-2'})

    # ------------------------------------------------------------------ aplikasi Barcode
    def test_barcode_cannot_slip_past(self):
        if 'clickerp.barcode.service' not in self.env:
            self.skipTest('Aplikasi Barcode tidak terpasang')
        self.keeper.group_ids |= self.env.ref('clickerp_barcode.group_barcode_user')
        self.goods.barcode = 'LEBIH-1'
        po, picking = self._receipt(12)
        service = self.env['clickerp.barcode.service'].with_user(self.keeper)
        for backorder in (None, 'create', 'no'):
            result = service.validate('stock.picking', picking.id, backorder)
            self.assertEqual((result['status'], picking.state), ('warning', 'assigned'))
            self.assertIn('melebihi pesanan', result['message'])
            self.assertIn('Terima Sesuai Pesanan', result['message'])
        result = service.scan('stock.picking', picking.id, 'O-CMD.VALIDATE')
        self.assertEqual((picking.state, result['action']['res_model']), ('assigned', 'clickerp.over.receipt'))
        window = self._window(result['action'])
        window.reason = 'Bonus'
        window.action_take_all()
        self.assertEqual((picking.state, po.order_line.qty_received), ('done', 12))
