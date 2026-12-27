from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_shopfloor')
class TestComponentLots(TransactionCase):
    """Nomor yang dicatat operator menggantikan nomor yang dipesankan; stok berkurang tepat sebanyak yang dipasang."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Product = env['product.product']
        cls.panel = Product.create({'name': 'Panel Uji Lot', 'type': 'consu', 'is_storable': True})
        cls.sensor = Product.create({'name': 'Sensor Uji Lot', 'type': 'consu', 'is_storable': True, 'tracking': 'serial'})
        cls.cable = Product.create({'name': 'Kabel Uji Lot', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        cls.wc = env['mrp.workcenter'].create({'name': 'Perakitan Uji Lot'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.panel.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.sensor.id, 'product_qty': 1}), (0, 0, {'product_id': cls.cable.id, 'product_qty': 5})],
            'operation_ids': [(0, 0, {'name': 'Rakit', 'workcenter_id': cls.wc.id, 'time_cycle_manual': 5})]})
        cls.stock = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1).lot_stock_id
        cls.shelf = env['stock.location'].create({'name': 'Rak Uji Lot', 'location_id': cls.stock.id, 'usage': 'internal'})
        for name in ('S-1', 'S-2', 'S-3', 'S-4'):
            cls._put(cls.sensor, name, 1)
        cls._put(cls.sensor, 'S-RAK', 1, cls.shelf)
        cls._put(cls.cable, 'K-1', 50)
        cls._put(cls.cable, 'K-2', 50)

    @classmethod
    def _put(cls, product, name, qty, location=None):
        lot = cls.env['stock.lot'].create({'name': name, 'product_id': product.id, 'company_id': cls.env.company.id})
        cls.env['stock.quant']._update_available_quantity(product, location or cls.stock, qty, lot_id=lot)
        return lot

    def _mo(self, qty=1, start=True):
        mo = self.env['mrp.production'].create({'product_id': self.panel.id, 'bom_id': self.bom.id, 'product_qty': qty})
        mo.action_confirm()
        mo.action_assign()
        if start:
            mo.workorder_ids.sf_start()
        return mo, mo.workorder_ids, self._move(mo, self.sensor)

    def _move(self, mo, product):
        return mo.move_raw_ids.filtered(lambda m: m.product_id == product)

    def _names(self, move):
        return sorted(move.move_line_ids.filtered('quantity').lot_id.mapped('name'))

    def _on_hand(self, product):
        return sum(self.env['stock.quant'].search([('product_id', '=', product.id), ('location_id', 'child_of', self.stock.id)]).mapped('quantity'))

    def _left(self, name):
        return sum(self.env['stock.quant'].search([('lot_id.name', '=', name), ('product_id', 'in', (self.sensor + self.cable).ids), ('location_id', 'child_of', self.stock.id)]).mapped('quantity'))

    def _close(self, mo):
        mo.workorder_ids.sf_finish()
        mo.workorder_ids[:1].sf_close_mo()
        self.assertEqual(mo.state, 'done')

    # ------------------------------------------------------------------ nomor seri
    def test_other_serial_replaces_the_reserved_one(self):
        mo, wo, move = self._mo()
        reserved = self._names(move)
        self.assertEqual(len(reserved), 1)
        other = next(n for n in ('S-1', 'S-2', 'S-3') if n not in reserved)
        wo.sf_register_component(move.id, other, 1)
        self.assertEqual((self._names(move), move.quantity), ([other], 1))
        before = self._on_hand(self.sensor)
        self._close(mo)
        self.assertEqual(self._on_hand(self.sensor), before - 1, 'stok berkurang tepat satu')
        self.assertEqual((self._left(other), self._left(reserved[0])), (0, 1))

    def test_replacing_before_start_also_consumes_one(self):
        mo, wo, move = self._mo(start=False)
        other = next(n for n in ('S-1', 'S-2') if n not in self._names(move))
        wo.sf_register_component(move.id, other, 1)
        wo.sf_start()
        self.assertEqual((self._names(move), move.quantity), ([other], 1))

    def test_reserved_serial_recorded_again_stays_one(self):
        _mo, wo, move = self._mo()
        name = self._names(move)[0]
        wo.sf_register_component(move.id, name, 1)
        wo.sf_register_component(move.id, name, 1)
        self.assertEqual((self._names(move), move.quantity), ([name], 1))

    def test_each_unit_keeps_its_own_recorded_serial(self):
        mo, wo, move = self._mo(qty=2)
        wo.sf_register_component(move.id, 'S-3', 1)
        self.assertEqual(move.quantity, 2)
        self.assertIn('S-3', self._names(move))
        wo.sf_register_component(move.id, 'S-4', 1)
        self.assertEqual(self._names(move), ['S-3', 'S-4'])
        self._close(mo)
        self.assertEqual((self._left('S-1'), self._left('S-2'), self._left('S-3'), self._left('S-4')), (1, 1, 0, 0))

    def test_more_than_needed_is_refused(self):
        _mo, wo, move = self._mo()
        wo.sf_register_component(move.id, 'S-3', 1)
        with self.assertRaisesRegex(UserError, 'S-3'):
            wo.sf_register_component(move.id, 'S-4', 1)
        self.assertEqual(self._names(move), ['S-3'])

    def test_wrong_number_can_be_released_and_corrected(self):
        mo, wo, move = self._mo()
        wo.sf_register_component(move.id, 'S-3', 1)
        wo.sf_release_component(move.id, 'S-3')
        self.assertEqual(move.quantity, 1, 'kembali ke nomor yang dipesankan')
        wo.sf_register_component(move.id, 'S-4', 1)
        self.assertEqual(self._names(move), ['S-4'])
        with self.assertRaises(UserError):
            wo.sf_release_component(move.id, 'S-1')
        self._close(mo)
        self.assertEqual((self._left('S-3'), self._left('S-4')), (1, 0))

    def test_serial_is_taken_from_the_shelf_it_lies_on(self):
        mo, wo, move = self._mo()
        wo.sf_register_component(move.id, 'S-RAK', 1)
        self.assertEqual(move.move_line_ids.location_id, self.shelf)
        self._close(mo)
        self.assertEqual(self._left('S-RAK'), 0)
        self.assertFalse(self.env['stock.quant'].search([('product_id', '=', self.sensor.id), ('location_id', 'child_of', self.stock.id), ('quantity', '<', 0)]))

    def test_lower_working_quantity_lets_go_of_the_rest(self):
        mo, wo, move = self._mo(qty=3)
        wo.sf_register_component(move.id, 'S-4', 1)
        self.assertEqual(move.quantity, 3)
        wo.sf_set_qty(1)
        self.assertEqual((self._names(move), move.quantity), (['S-4'], 1))
        wo.sf_set_qty(2)
        self.assertEqual(move.quantity, 2)
        wo.sf_register_component(move.id, 'S-3', 1)
        with self.assertRaises(UserError):
            wo.sf_set_qty(1)

    def test_closed_order_is_not_touched(self):
        mo, wo, move = self._mo()
        self._close(mo)
        with self.assertRaises(UserError):
            wo.sf_register_component(move.id, 'S-4', 1)

    def test_replacement_is_logged_on_the_order(self):
        mo, wo, move = self._mo()
        reserved = self._names(move)[0]
        wo.sf_register_component(move.id, 'S-4', 1)
        body = mo.message_ids[0].body
        self.assertIn('S-4', body)
        self.assertIn(reserved, body)

    def test_extra_written_by_hand_is_asked_not_dropped(self):
        """Tambahan yang ditulis di Perincian (sensor pertama rusak) tidak boleh hilang diam-diam saat ditutup."""
        mo, wo, move = self._mo()
        wo.sf_register_component(move.id, 'S-3', 1)
        extra = self.env['stock.lot'].search([('name', '=', 'S-4'), ('product_id', '=', self.sensor.id)])
        move.write({'move_line_ids': [(0, 0, {'product_id': self.sensor.id, 'lot_id': extra.id, 'quantity': 1, 'picked': True, 'location_id': self.stock.id,
                                              'location_dest_id': move.location_dest_id.id})]})
        wo.sf_finish()
        action = wo.sf_close_mo()
        self.assertEqual(self._names(move), ['S-3', 'S-4'])
        self.assertEqual(action['res_model'], 'mrp.consumption.warning')
        self.assertNotEqual(mo.state, 'done')
        self.env['mrp.consumption.warning'].with_context(**action['context']).create({}).action_confirm()
        self.assertEqual(mo.state, 'done')
        self.assertEqual((self._left('S-3'), self._left('S-4')), (0, 0))

    # ------------------------------------------------------------------ lot
    def test_lot_quantity_is_set_not_added(self):
        mo, wo, _move = self._mo()
        move = self._move(mo, self.cable)
        wo.sf_register_component(move.id, 'K-2', 5)
        wo.sf_register_component(move.id, 'K-2', 5)
        self.assertEqual((self._names(move), move.quantity), (['K-2'], 5))

    def test_two_lots_share_the_need(self):
        mo, wo, _move = self._mo()
        move = self._move(mo, self.cable)
        wo.sf_register_component(move.id, 'K-1', 3)
        self.assertEqual(move.quantity, 5, 'sisanya tetap dipesankan')
        wo.sf_register_component(move.id, 'K-2', 2)
        with self.assertRaises(UserError):
            wo.sf_register_component(move.id, 'K-2', 3)
        self._close(mo)
        self.assertEqual((self._left('K-1'), self._left('K-2')), (47, 48))

    # ------------------------------------------------------------------ layar
    def test_board_separates_recorded_from_reserved(self):
        _mo, wo, move = self._mo(qty=2)
        wo.sf_register_component(move.id, 'S-3', 1)
        comp = next(c for c in wo._sf_components() if c['id'] == move.id)
        self.assertEqual(comp['recorded'], [{'lot': 'S-3', 'qty': 1}])
        self.assertEqual(len(comp['reserved']), 1)
        self.assertNotIn('S-3', comp['reserved'])
        self.assertEqual((comp['need'], comp['open']), (2, 1))

    # ------------------------------------------------------------------ nomor yang tidak ada di stok
    def _user(self, *groups):
        name = 'uji-nomor-%s' % len(groups)
        return self.env['res.users'].search([('login', '=', name)]) or self.env['res.users'].create({'name': name, 'login': name, 'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', *groups)])]})

    def _as_operator(self, wo):
        return wo.with_user(self._user('mrp.group_mrp_user', 'stock.group_stock_user'))

    def _as_manager(self, wo):
        return wo.with_user(self._user('mrp.group_mrp_manager', 'stock.group_stock_user', 'mrp.group_mrp_user'))

    def _exists(self, name):
        return self.env['stock.lot'].search_count([('name', '=', name), ('product_id', '=', self.sensor.id)])

    def _assert_rejected(self, res, move, names, text):
        self.assertIn(text, res.get('rejected') or '')
        self.assertEqual((self._names(move), move.quantity), (names, sum(move.move_line_ids.mapped('quantity'))))
        self.assertFalse(move._sf_recorded_lines())

    def test_mistyped_number_is_rejected_with_close_matches(self):
        _mo, wo, move = self._mo()
        reserved = self._names(move)
        res = self._as_operator(wo).sf_register_component(move.id, 'S-RAX', 1)
        self._assert_rejected(res, move, reserved, 'S-RAX')
        self.assertEqual(res['similar'][0], 'S-RAK')
        self.assertFalse(res['can_create'])
        self.assertTrue(res['ask_manager'])
        self.assertFalse(self._exists('S-RAX'), 'nomor salah ketik tidak menjadi nomor baru')

    def test_available_number_is_accepted_without_remark(self):
        _mo, wo, move = self._mo()
        res = self._as_operator(wo).sf_register_component(move.id, 'S-3', 1)
        self.assertFalse(res.get('rejected') or res.get('warning'))

    def test_number_in_another_warehouse_is_rejected(self):
        _mo, wo, move = self._mo()
        far = self.env['stock.warehouse'].create({'name': 'Gudang Jauh Uji', 'code': 'GJU'}).lot_stock_id
        self._put(self.sensor, 'S-JAUH', 1, far)
        res = self._as_manager(wo).sf_register_component(move.id, 'S-JAUH', 1, 'dipaksa')
        self._assert_rejected(res, move, self._names(move), far.display_name)

    def test_number_already_used_is_rejected(self):
        first, wo1, move1 = self._mo()
        wo1.sf_register_component(move1.id, 'S-4', 1)
        _mo, wo2, move2 = self._mo()
        self._assert_rejected(self._as_manager(wo2).sf_register_component(move2.id, 'S-4', 1, 'dipaksa'), move2, self._names(move2), first.name)
        self._close(first)
        res = self._as_manager(wo2).sf_register_component(move2.id, 'S-4', 1, 'dipaksa')
        self._assert_rejected(res, move2, self._names(move2), 'S-4')
        self.assertNotIn('S-4', res['similar'])

    def test_manager_may_add_a_number_with_a_reason(self):
        mo, wo, move = self._mo()
        manager = self._as_manager(wo)
        res = manager.sf_register_component(move.id, 'S-BARU', 1)
        self._assert_rejected(res, move, self._names(move), 'S-BARU')
        self.assertTrue(res['can_create'])
        self.assertTrue(manager.sf_register_component(move.id, 'S-BARU', 1, '   ').get('rejected'), 'alasan kosong tidak cukup')
        self.assertFalse(manager.sf_register_component(move.id, 'S-BARU', 1, 'Penerimaan menyusul').get('rejected'))
        self.assertEqual(self._names(move), ['S-BARU'])
        self.assertIn('Penerimaan menyusul', mo.message_ids[0].body)

    def test_operator_reason_is_not_enough_unless_the_setting_allows(self):
        mo, wo, move = self._mo()
        operator = self._as_operator(wo)
        self.assertTrue(operator.sf_register_component(move.id, 'S-BARU', 1, 'coba')['rejected'])
        self.assertFalse(self._exists('S-BARU'))
        mo.picking_type_id.use_create_components_lots = True
        self.assertFalse(operator.sf_register_component(move.id, 'S-BARU', 1, 'coba').get('rejected'))

    def test_stock_received_before_tracking_can_be_numbered(self):
        """Barang yang diterima sebelum pelacakan menyala belum punya nomor; nomornya lahir saat dipasang."""
        self.env['stock.quant'].search([('product_id', '=', self.sensor.id)]).sudo().unlink()
        self.env['stock.quant']._update_available_quantity(self.sensor, self.stock, 3)
        mo, wo, move = self._mo()
        res = self._as_operator(wo).sf_register_component(move.id, 'S-LAMA', 1)
        self.assertFalse(res.get('rejected'))
        self.assertTrue(res['warning'])
        self._close(mo)
        self.assertEqual(self._on_hand(self.sensor), 2)

    def test_lot_cannot_exceed_what_is_left(self):
        self._put(self.cable, 'K-SISA', 2)
        mo, wo, _move = self._mo()
        move = self._move(mo, self.cable)
        res = self._as_operator(wo).sf_register_component(move.id, 'K-SISA', 5)
        self._assert_rejected(res, move, self._names(move), 'K-SISA')
        self.assertFalse(wo.sf_register_component(move.id, 'K-SISA', 2).get('rejected'))

    def test_lot_spread_over_two_shelves_is_taken_from_both(self):
        lot = self._put(self.cable, 'K-DUA', 3)
        self.env['stock.quant']._update_available_quantity(self.cable, self.shelf, 2, lot_id=lot)
        mo, wo, _move = self._mo()
        move = self._move(mo, self.cable)
        self.assertFalse(wo.sf_register_component(move.id, 'K-DUA', 5).get('rejected'))
        self.assertEqual((self._names(move), move.quantity), (['K-DUA'], 5))
        comp = next(c for c in wo._sf_components() if c['id'] == move.id)
        self.assertEqual(comp['recorded'], [{'lot': 'K-DUA', 'qty': 5}])
        self._close(mo)
        self.assertFalse(self.env['stock.quant'].search([('lot_id', '=', lot.id), ('location_id', 'child_of', self.stock.id), ('quantity', '!=', 0)]))
