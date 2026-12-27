from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_guide.models.guide import eval_domain


class QuarantineCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.keeper = new_test_user(env, 'mutu_gudang', 'stock.group_stock_user,mrp.group_mrp_user')
        cls.manager = new_test_user(env, 'mutu_manajer', 'stock.group_stock_user,mrp.group_mrp_user,clickerp_quality.group_quality_manager')
        cls.warehouse = env['stock.warehouse'].create({'name': 'Gudang Uji Mutu', 'code': 'GUM'})
        cls.stock, cls.supplier = cls.warehouse.lot_stock_id, env.ref('stock.stock_location_suppliers')
        cls.customer = env.ref('stock.stock_location_customers')
        cls.product = env['product.product'].create({'name': 'Alat Uji Mutu', 'type': 'consu', 'is_storable': True})
        types = cls.warehouse.in_type_id | cls.warehouse.out_type_id
        cls.point = env['clickerp.quality.point'].create({
            'title': 'Uji fungsi', 'picking_type_ids': [Command.set(types.ids)], 'product_ids': [Command.set(cls.product.ids)]})

    def transfer(self, qty=5, kind='in_type_id', source=None, dest=None, user=None, product=None):
        operation = self.warehouse[kind]
        source, dest = source or self.supplier, dest or operation.default_location_dest_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': operation.id, 'location_id': source.id, 'location_dest_id': dest.id, 'move_ids': [Command.create({
                'product_id': (product or self.product).id, 'product_uom_qty': qty, 'location_id': source.id, 'location_dest_id': dest.id})]})
        picking.action_confirm()
        return picking.with_user(user or self.keeper)

    def failed(self, **kw):
        picking = self.transfer(**kw)
        picking.quality_check_ids.do_fail()
        return picking

    def window(self, action, user=None):
        self.assertIsInstance(action, dict, 'validasi harus berhenti di jendela barang gagal')
        self.assertEqual(action['res_model'], 'clickerp.quality.fail.wizard')
        return self.env[action['res_model']].with_user(user or self.keeper).with_context(action['context']).browse(action['res_id'])

    def at(self, location, product=None):
        return self.env['stock.quant']._get_available_quantity(product or self.product, location)

    @property
    def quarantine(self):
        return self.warehouse.quality_quarantine_id


@tagged('post_install', '-at_install', 'clickerp_quality')
class TestQuarantine(QuarantineCommon):
    """Barang yang gagal pemeriksaan wajib tidak boleh menjadi stok siap jual."""

    # ------------------------------------------------------------------ penerimaan
    def test_01_failed_receipt_goes_to_quarantine(self):
        picking = self.failed()
        wizard = self.window(picking.button_validate())
        self.assertNotEqual(picking.state, 'done')
        self.assertEqual([(l.product_id, l.qty_done, l.qty) for l in wizard.line_ids], [(self.product, 5, 5)], 'bawaannya semua dianggap gagal')
        wizard.action_quarantine()
        self.assertEqual(picking.state, 'done')
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (0, 5))
        product = self.product.with_context(warehouse_id=self.warehouse.id)
        self.assertEqual((product.qty_available, product.free_qty), (0, 0), 'tidak terhitung siap jual')
        check = picking.quality_check_ids
        self.assertEqual((check.fail_action, check.fail_qty, check.fail_user_id), ('quarantine', 5, self.keeper))
        self.assertIn('karantina', ' '.join(picking.message_ids.mapped('body')))
        self.assertIn('karantina', ' '.join(check.alert_ids.message_ids.mapped('body')))
        picking.button_validate()
        self.assertEqual(self.at(self.quarantine), 5, 'klik ulang tidak menggandakan')

    def test_02_only_the_failed_part_is_kept_apart(self):
        picking = self.failed()
        wizard = self.window(picking.button_validate())
        wizard.line_ids.qty = 2
        wizard.action_quarantine()
        self.assertEqual((picking.state, self.at(self.stock), self.at(self.quarantine)), ('done', 3, 2))
        self.assertEqual(sum(picking.move_ids.mapped('quantity')), 5)

    def test_03_invalid_amounts_are_refused(self):
        wizard = self.window(self.failed().button_validate())
        for qty in (0, 6, -1):
            with self.assertRaises((UserError, ValidationError)), self.cr.savepoint():
                wizard.line_ids.qty = qty
                wizard.action_quarantine()

    def test_04_partial_receipt_keeps_the_backorder(self):
        picking = self.failed()
        picking.move_ids.quantity = 3
        action = picking.button_validate()
        self.assertEqual(action['res_model'], 'stock.backorder.confirmation')
        action = Form.from_action(self.env(user=self.keeper), action).save().process()
        self.window(action).action_quarantine()
        self.assertEqual((picking.state, self.at(self.stock), self.at(self.quarantine)), ('done', 0, 3))
        rest = picking.backorder_ids
        self.assertEqual((rest.move_ids.product_uom_qty, rest.move_ids.location_dest_id), (2, self.stock))
        with self.assertRaisesRegex(UserError, 'Uji fungsi'):
            rest.button_validate()   # sisanya diperiksa sendiri

    def test_05_two_step_receipt_only_forwards_good_items(self):
        self.warehouse.reception_steps = 'two_steps'
        picking = self.failed()
        wizard = self.window(picking.button_validate())
        wizard.line_ids.qty = 2
        wizard.action_quarantine()
        self.assertEqual((self.at(self.warehouse.wh_input_stock_loc_id) + sum(picking.move_ids.move_dest_ids.mapped('quantity')), self.at(self.quarantine)), (3, 2))
        self.assertEqual(sum(picking.move_ids.move_dest_ids.mapped('product_uom_qty')), 3)

    def test_06_lots_are_listed_one_by_one(self):
        self.product.tracking = 'lot'
        picking = self.transfer()
        picking.move_ids.move_line_ids.unlink()
        picking.move_ids.move_line_ids = [Command.create({'product_id': self.product.id, 'lot_name': name, 'quantity': qty, 'location_id': self.supplier.id,
                                                          'location_dest_id': self.stock.id, 'picking_id': picking.id}) for name, qty in (('L-A', 2), ('L-B', 3))]
        picking.quality_check_ids.do_fail()
        wizard = self.window(picking.button_validate())
        self.assertEqual(sorted(wizard.line_ids.mapped('lot_label')), ['L-A', 'L-B'])
        wizard.line_ids.filtered(lambda l: l.lot_label == 'L-A').qty = 0
        wizard.action_quarantine()
        quants = self.env['stock.quant'].search([('location_id', '=', self.quarantine.id), ('product_id', '=', self.product.id)])
        self.assertEqual((quants.lot_id.name, quants.quantity, self.at(self.stock)), ('L-B', 3, 2))

    def test_07_unrelated_product_is_not_held(self):
        other = self.env['product.product'].create({'name': 'Baut Lulus', 'type': 'consu', 'is_storable': True})
        picking = self.transfer()
        picking.sudo().move_ids = [Command.create({'product_id': other.id, 'product_uom_qty': 4, 'location_id': self.supplier.id, 'location_dest_id': self.stock.id})]
        picking.action_confirm()
        picking.quality_check_ids.do_fail()
        wizard = self.window(picking.button_validate())
        self.assertEqual(wizard.line_ids.product_id, self.product)
        wizard.action_quarantine()
        self.assertEqual(self.at(self.stock, other), 4)

    def test_08_optional_check_only_warns(self):
        self.point.required = False
        picking = self.failed()
        self.assertIs(picking.button_validate(), True)
        self.assertEqual(self.at(self.stock), 5)

    def test_09_recheck_that_passes_opens_the_way(self):
        picking = self.failed()
        picking.quality_check_ids.do_reset()
        picking.quality_check_ids.do_pass()
        picking.button_validate()
        self.assertEqual(self.at(self.stock), 5)

    def test_10_other_ways_in_are_held_too(self):
        """Jalur yang tidak lewat tombol Validasi, misalnya kode lain yang langsung menyelesaikan transfer."""
        picking = self.failed()
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, 'gagal pemeriksaan mutu'):
            picking._action_done()

    def test_11_nobody_can_mark_a_failed_check_as_settled(self):
        check = self.failed().quality_check_ids
        for vals in ({'fail_action': 'release'}, {'required': False}):
            with self.assertRaises(AccessError):
                check.write(vals)

    def test_12_waiting_delivery_does_not_take_quarantined_items(self):
        picking = self.transfer()
        delivery = self.transfer(kind='out_type_id', source=self.stock, dest=self.customer)
        delivery.move_ids.sudo().write({'procure_method': 'make_to_order', 'move_orig_ids': [Command.set(picking.move_ids.ids)]})
        picking.quality_check_ids.do_fail()
        wizard = self.window(picking.button_validate())
        wizard.line_ids.qty = 2
        wizard.action_quarantine()
        self.assertEqual((delivery.move_ids.quantity, delivery.move_ids.move_line_ids.location_id), (3, self.stock))

    def test_13_dozen_is_split_by_piece(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        picking = self.transfer(qty=1)
        picking.move_ids.uom_id = dozen
        picking.move_ids.quantity = 1
        picking.quality_check_ids.do_fail()
        wizard = self.window(picking.button_validate())
        self.assertEqual(wizard.line_ids.qty_done, 12)
        wizard.line_ids.qty = 1
        wizard.action_quarantine()
        self.assertEqual((self.at(self.stock), self.at(self.quarantine), picking.move_ids.quantity), (11, 1, 1))

    # ------------------------------------------------------------------ lepas bersyarat
    def test_20_release_needs_the_quality_manager_and_a_reason(self):
        picking = self.failed()
        wizard = self.window(picking.button_validate())
        wizard.reason = 'Hanya kemasan penyok'
        with self.assertRaisesRegex(UserError, 'Manajer Mutu'):
            wizard.action_release()
        picking = picking.with_user(self.manager)
        wizard = self.window(picking.button_validate(), self.manager)
        with self.assertRaisesRegex(UserError, 'alasan'):
            wizard.action_release()
        wizard.reason = 'Hanya kemasan penyok'
        wizard.action_release()
        self.assertEqual((picking.state, self.at(self.stock)), ('done', 5))
        check = picking.quality_check_ids
        self.assertEqual((check.fail_action, check.fail_reason, check.fail_user_id), ('release', 'Hanya kemasan penyok', self.manager))
        self.assertIn('kemasan penyok', ' '.join(picking.message_ids.mapped('body')))

    def test_21_quarantined_items_leave_only_through_the_manager(self):
        picking = self.failed()
        self.window(picking.button_validate()).action_quarantine()
        alert = picking.quality_check_ids.alert_ids
        self.assertEqual(alert.quarantine_qty, 5)
        with self.assertRaisesRegex(UserError, 'Manajer Mutu'):
            alert.with_user(self.keeper).action_release_quarantine()
        wizard = self.window(alert.with_user(self.manager).action_release_quarantine(), self.manager)
        wizard.reason, wizard.line_ids.qty = 'Sudah dikalibrasi ulang', 4
        wizard.action_release()
        alert.invalidate_recordset()
        self.assertEqual((self.at(self.stock), self.at(self.quarantine), alert.quarantine_qty), (4, 1, 1))
        self.assertIn('dikalibrasi ulang', ' '.join(alert.message_ids.mapped('body')))

    def test_22_manual_transfer_out_of_quarantine_is_held(self):
        self.window(self.failed().button_validate()).action_quarantine()
        picking = self.transfer(qty=5, kind='int_type_id', source=self.quarantine, dest=self.stock)
        with self.assertRaisesRegex(UserError, 'karantina'):
            picking.button_validate()
        picking.action_cancel()
        back = self.transfer(qty=5, kind='int_type_id', source=self.quarantine, dest=self.supplier)
        back.button_validate()
        self.assertEqual(self.at(self.quarantine), 0, 'retur ke pemasok tidak ditahan')

    def test_23_quarantine_must_sit_outside_the_sellable_stock(self):
        inside = self.env['stock.location'].create({'name': 'Karantina Dalam', 'location_id': self.stock.id})
        with self.assertRaisesRegex(ValidationError, 'siap jual'):
            self.warehouse.quality_quarantine_id = inside

    # ------------------------------------------------------------------ pengiriman
    def test_30_failed_delivery_is_held(self):
        self.env['stock.quant']._update_available_quantity(self.product, self.stock, 5)
        picking = self.failed(kind='out_type_id', source=self.stock, dest=self.customer)
        with self.assertRaisesRegex(UserError, 'Pengiriman .* ditahan'):
            picking.button_validate()
        picking = picking.with_user(self.manager)
        wizard = self.window(picking.button_validate(), self.manager)
        self.assertFalse(wizard.can_quarantine)
        with self.assertRaises(UserError):
            wizard.action_quarantine()
        wizard.reason = 'Pelanggan menerima apa adanya'
        wizard.action_release()
        self.assertEqual(picking.state, 'done')

    # ------------------------------------------------------------------ produksi
    def production(self, qty=4):
        part = self.env['product.product'].create({'name': 'Rangka', 'type': 'consu'})
        center = self.env['mrp.workcenter'].create({'name': 'Rakit Uji'})
        bom = self.env['mrp.bom'].create({
            'product_tmpl_id': self.product.product_tmpl_id.id, 'product_qty': 1, 'bom_line_ids': [Command.create({'product_id': part.id, 'product_qty': 1})],
            'operation_ids': [Command.create({'name': 'Rakit', 'workcenter_id': center.id, 'time_cycle_manual': 5})]})
        self.env['clickerp.quality.point'].create({'title': 'Uji akhir', 'operation_ids': [Command.set(bom.operation_ids.ids)]})
        order = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': bom.id, 'product_qty': qty, 'picking_type_id': self.warehouse.manu_type_id.id})
        order.action_confirm()
        order.workorder_ids.quality_check_ids.do_fail()
        return order.with_user(self.keeper)

    def test_40_failed_production_goes_to_quarantine(self):
        order = self.production()
        wizard = self.window(order.button_mark_done())
        self.assertEqual((order.state == 'done', wizard.line_ids.qty_done, wizard.line_ids.qty), (False, 4, 4))
        wizard.line_ids.qty = 1
        wizard.action_quarantine()
        self.assertEqual((order.state, order.qty_produced, self.at(self.stock), self.at(self.quarantine)), ('done', 4, 3, 1))
        self.assertIn('karantina', ' '.join(order.message_ids.mapped('body')))

    def test_44_note_appears_only_when_something_failed(self):
        order = self.production()
        self.assertIn('Uji akhir', order.quality_fail_note)
        order.workorder_ids.quality_check_ids.do_reset()
        self.assertFalse(order.quality_fail_note, 'tanpa barang gagal, pitanya tidak tampil')

    def test_41_partial_production_asks_in_order(self):
        order = self.production()
        order.qty_producing = 3
        action = order.with_context(skip_consumption=True).button_mark_done()
        self.assertEqual(action['res_model'], 'mrp.production.backorder')
        action = Form.from_action(self.env(user=self.keeper), action).save().action_backorder()
        self.window(action).action_quarantine()
        self.assertEqual((order.state, self.at(self.stock), self.at(self.quarantine)), ('done', 0, 3))
        rest = order.production_group_id.production_ids - order
        self.assertEqual((rest.product_qty, rest.state in ('done', 'cancel')), (1, False))

    def test_43_production_lot_is_kept_on_both_parts(self):
        self.product.tracking = 'lot'
        order = self.production()
        wizard = self.window(order.button_mark_done())
        wizard.line_ids.qty = 1
        wizard.action_quarantine()
        self.assertEqual((order.state, self.at(self.stock), self.at(self.quarantine)), ('done', 3, 1))
        self.assertEqual(order.move_finished_ids.move_line_ids.lot_id, order.lot_producing_ids)

    def test_42_failed_production_released(self):
        order = self.production().with_user(self.manager)
        wizard = self.window(order.button_mark_done(), self.manager)
        wizard.reason = 'Cat kurang rata, fungsi baik'
        wizard.action_release()
        self.assertEqual((order.state, self.at(self.stock)), ('done', 4))

    # ------------------------------------------------------------------ retur ke pemasok dan pembuangan
    def quarantined(self, failed, qty=5, **kw):
        """Penerimaan selesai: `failed` unit di karantina, sisanya di stok."""
        self.point.picking_type_ids = self.warehouse.in_type_id   # barang yang diretur tidak diperiksa lagi
        picking = self.failed(qty=qty, **kw)
        wizard = self.window(picking.button_validate())
        wizard.line_ids.qty = failed
        wizard.action_quarantine()
        self.assertEqual(picking.state, 'done')
        return picking

    def send_back(self, picking, qty):
        """Klik Retur, isi jumlahnya, lalu Validasi: persis langkah petugas gudang."""
        back = self.env['stock.picking'].with_user(self.keeper).browse(picking.with_user(self.keeper).action_return()['res_id'])
        back.move_ids.product_uom_qty = qty
        self.assertIs(back.button_validate(), True, 'retur tidak boleh berhenti di jendela lain')
        self.assertEqual((back.state, back.move_ids.quantity), ('done', qty))
        return back

    def scrap(self, picking, qty, **vals):
        action = picking.with_user(self.keeper).action_scrap()
        move = self.env['stock.move'].with_user(self.keeper).with_context(action['context']).create(
            {'product_id': picking.move_ids.product_id.id, 'quantity': qty, **vals})
        return move, move.action_scrap()

    def test_50_return_takes_the_quarantined_units_first(self):
        picking = self.quarantined(2)
        self.send_back(picking, 2)
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (3, 0), 'barang bagus tetap di stok')

    def test_51_return_takes_the_rest_from_stock(self):
        picking = self.quarantined(2)
        self.send_back(picking, 4)
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (1, 0))

    def test_52_partial_returns_do_not_take_another_receipt(self):
        other, picking = self.quarantined(3), self.quarantined(2)
        self.send_back(picking, 1)
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (5, 4))
        self.send_back(picking, 3)   # tinggal 1 yang dikarantina dari penerimaan ini, 2 lagi dari stok
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (3, 3))
        alerts = (other | picking).quality_check_ids.alert_ids
        self.assertEqual({a.picking_id: a.quarantine_qty for a in alerts}, {other: 3, picking: 0}, 'sisa di peringatan ikut turun')

    def test_53_return_follows_the_lot_in_quarantine(self):
        product = self.env['product.product'].create({'name': 'Alat Berlot', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        self.point.write({'product_ids': [Command.link(product.id)], 'picking_type_ids': [Command.set(self.warehouse.in_type_id.ids)]})
        good, bad = self.env['stock.lot'].create([{'name': name, 'product_id': product.id} for name in ('BAGUS', 'CACAT')])
        picking = self.transfer(product=product)
        move, base = picking.move_ids, {'product_id': product.id, 'picking_id': picking.id, 'location_id': self.supplier.id, 'location_dest_id': self.stock.id}
        move.move_line_ids.unlink()
        move.move_line_ids = [Command.create({**base, 'lot_id': good.id, 'quantity': 3}), Command.create({**base, 'lot_id': bad.id, 'quantity': 2})]
        picking.quality_check_ids.do_fail()
        wizard = self.window(picking.button_validate())
        for line in wizard.line_ids:
            line.qty = 2 if line.lot_label == 'CACAT' else 0
        wizard.action_quarantine()
        back = self.send_back(picking, 2)
        self.assertEqual(back.move_ids.move_line_ids.lot_id, bad)
        self.assertEqual((self.at(self.stock, product), self.at(self.quarantine, product)), (3, 0))

    def test_54_released_units_are_returned_from_stock(self):
        picking, other = self.quarantined(2), self.quarantined(3)
        alert = picking.quality_check_ids.alert_ids
        wizard = self.window(alert.with_user(self.manager).action_release_quarantine(), self.manager)
        wizard.reason = 'Hanya kemasan penyok'
        wizard.action_release()
        self.send_back(picking, 5)
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (2, 3), 'karantina penerimaan lain tidak tersentuh')
        self.assertEqual(other.quality_check_ids.alert_ids.quarantine_qty, 3)

    def test_55_return_is_noted_on_the_alert(self):
        picking = self.quarantined(2)
        back = self.send_back(picking, 3)
        notes = ' '.join(picking.quality_check_ids.alert_ids.message_ids.mapped('body'))
        self.assertIn(back.name, notes)
        self.assertIn('2 Units', notes)
        self.assertIn('karantina', ' '.join(back.message_ids.mapped('body')))

    def test_61_banner_goes_away_once_quarantine_is_empty(self):
        rule = self.env.ref('clickerp_quality.guide_qalert_quarantine')
        picking = self.quarantined(2)
        alert = picking.quality_check_ids.alert_ids
        self.assertTrue(alert.filtered_domain(eval_domain(self.env, rule.domain)))
        self.send_back(picking, 2)
        alert.invalidate_recordset()
        self.assertFalse(alert.filtered_domain(eval_domain(self.env, rule.domain)))

    def test_56_receipt_without_quarantine_returns_from_stock(self):
        self.quarantined(3)
        picking = self.transfer()
        picking.quality_check_ids.do_pass()
        picking.button_validate()
        self.send_back(picking, 2)
        self.assertEqual((self.at(self.stock), self.at(self.quarantine)), (5, 3))

    def test_57_scrap_from_the_receipt_takes_quarantine_first(self):
        picking = self.quarantined(2)
        move, _action = self.scrap(picking, 3)
        self.assertEqual((move.state, self.at(self.stock), self.at(self.quarantine)), ('done', 2, 0))
        self.assertEqual(picking.quality_check_ids.alert_ids.quarantine_qty, 0)
        self.assertIn(move.reference, ' '.join(picking.quality_check_ids.alert_ids.message_ids.mapped('body')))

    def test_58_scrap_is_not_short_when_everything_is_in_quarantine(self):
        picking = self.quarantined(5)
        move, action = self.scrap(picking, 5)
        self.assertEqual((move.state, self.at(self.stock), self.at(self.quarantine)), ('done', 0, 0), action)

    def test_59_scrap_elsewhere_leaves_quarantine_alone(self):
        self.quarantined(2)
        move = self.env['stock.move'].with_user(self.keeper).with_context(default_is_scrap=True).create({
            'product_id': self.product.id, 'quantity': 1, 'location_id': self.stock.id})
        move.action_scrap()
        self.assertEqual((move.state, self.at(self.stock), self.at(self.quarantine)), ('done', 2, 2))

    def test_60_failed_production_is_scrapped_from_quarantine(self):
        order = self.production()
        self.window(order.button_mark_done()).action_quarantine()
        action = order.with_user(self.keeper).action_scrap()
        move = self.env['stock.move'].with_user(self.keeper).with_context(action['context']).create({'product_id': order.product_id.id, 'quantity': 4})
        move.action_scrap()
        self.assertEqual((move.state, self.at(self.stock), self.at(self.quarantine)), ('done', 0, 0))
