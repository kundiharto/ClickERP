"""Kasus dari tinjauan terpisah: jumlah, tanggal, dan catatan yang dulu bisa hilang."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_packing import PackingCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPackingReview(PackingCase):

    def edit(self, packing, quantities=None, **vals):
        wizard = self.env['clickerp.packing.build'].with_user(self.buyer).browse(packing.with_user(self.buyer).action_packing_edit()['res_id'])
        for line in wizard.line_ids:
            if quantities is not None:
                line.qty = quantities.get(line.product_id, 0)
        wizard.write(vals)
        wizard.action_apply()
        self.env.invalidate_all()

    def planned(self, purchase):
        self.env.invalidate_all()
        return self.company._clickerp_local_day(purchase.sudo().order_line[:1].date_planned)

    def free_dates(self, purchase):
        self.env.invalidate_all()
        return {self.company._clickerp_local_day(m.date) for m in purchase.sudo().order_line.move_ids if m.state not in ('done', 'cancel') and not m.picking_id.packing_list_id}

    # ------------------------------------------------------------------ penerimaan
    def test_scanning_one_order_does_not_receive_the_other(self):
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        packing = self.pack(first | second, etd=self.day())
        for move in packing.picking_ids.move_ids.filtered(lambda m: m.product_id == self.goods):
            move.picked = True
        out = self.env['clickerp.barcode.service'].with_user(self.picker).validate('stock.picking.batch', packing.id)
        self.assertEqual(out['status'], 'ok', out['message'])
        self.assertEqual((first.order_line.qty_received, second.order_line.qty_received), (9, 0))
        self.assertEqual((packing.list_stage, self.content(packing), self.rest(second)), ('arrived', {self.goods: 9}, {self.cable: 3}))

    def test_order_that_did_not_arrive_is_free_again(self):
        sale = self.sell({self.cable: 3})
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3}, origin=sale.name)
        packing = self.pack(first | second, etd=self.day(), eta=self.day(2))
        packing.picking_ids.move_ids.filtered(lambda m: m.product_id == self.goods).picked = True
        packing.with_user(self.picker).action_done()
        self.assertEqual((packing.state, self.rest(second), self.state(sale)), ('done', {self.cable: 3}, 'ordered'))
        second.order_line.product_qty = 4
        self.assertEqual(self.content(self.pack(second)), {self.cable: 4})

    def test_sales_sees_the_receipt_at_once(self):
        sale = self.sell({self.goods: 5})
        packing = self.pack(self.buy({self.goods: 5}, origin=sale.name), etd=self.day())
        self.assertEqual(self.state(sale), 'shipped')
        packing.with_user(self.picker).action_done()
        self.assertEqual(sale.order_line.supply_state, 'ready', 'tanpa menunggu penjadwal')

    def test_list_ends_with_what_was_received(self):
        for leave in ('edit', 'cancel'):
            with self.subTest(leave=leave):
                first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
                packing = self.pack(first | second, etd=self.day())
                self.receive(first)
                if leave == 'edit':
                    self.edit(packing, {})
                else:
                    second.button_cancel()
                self.env.invalidate_all()
                packing.with_user(self.buyer).waybill_ref = 'AWB-SUSUL'
                self.assertEqual((packing.state, packing.list_stage, self.content(packing)), ('done', 'arrived', {self.goods: 9}))

    def test_partly_received_list_survives_a_changed_order(self):
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        packing = self.pack(first | second, etd=self.day())
        self.receive(first)
        second.order_line.product_qty = 5
        self.assertEqual((packing.state, self.content(packing), self.rest(second)), ('in_progress', {self.goods: 9, self.cable: 3}, {self.cable: 2}))

    def test_typed_numbers_are_not_thrown_away(self):
        purchase = self.buy({self.goods: 9})
        purchase.picking_ids.move_ids.move_line_ids.lot_name = 'SN-1'
        with self.assertRaises(UserError):
            self.pack(purchase, {self.goods: 5})
        packing = self.pack(purchase)       # seluruhnya: rinciannya ikut utuh
        self.assertEqual(packing.sudo().list_move_ids.move_line_ids.mapped('lot_name'), ['SN-1'])

    def test_photos_and_results_are_kept(self):
        self.env['clickerp.quality.point'].create({'title': 'Periksa barang', 'picking_type_ids': [(6, 0, self.warehouse.in_type_id.ids)], 'product_ids': [(6, 0, self.goods.ids)]})
        purchase = self.buy({self.goods: 9})
        packing = self.pack(purchase, {self.goods: 5})
        packed = packing.sudo().list_picking_ids
        packed.message_post(body='Dus penyok', message_type='comment')
        check = packed.quality_check_ids
        check.quality_state = 'fail'
        packing.with_user(self.buyer).action_packing_cancel()
        self.assertTrue(packed.exists())
        self.assertEqual((packed.state, check.exists().quality_state), ('cancel', 'fail'))
        self.assertEqual(check.picking_id.move_ids.product_id, self.goods, 'hasilnya ikut barangnya')

    # ------------------------------------------------------------------ jumlah
    def test_odd_quantities_in_another_unit(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        purchase = self.buy({self.goods: 1}, confirm=False)
        purchase.order_line.write({'uom_id': dozen.id, 'product_qty': 2})
        purchase.button_confirm()
        move = purchase.picking_ids.move_ids
        move.quantity, move.picked = 17, True
        purchase.picking_ids.with_context(skip_backorder=True).button_validate()
        packing = self.pack(purchase)       # sisa 7 buah = 0,58 lusin
        self.assertEqual((sum(packing.sudo().list_move_ids.mapped('product_qty')), self.rest(purchase)), (7, {}))
        self.edit(packing)
        self.assertEqual(sum(packing.sudo().list_move_ids.mapped('product_qty')), 7, 'dibuka lalu disimpan tanpa perubahan')

    def test_removed_order_leaves_the_list(self):
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        packing = self.pack(first | second)
        wizard = self.env['clickerp.packing.build'].with_user(self.buyer).browse(packing.with_user(self.buyer).action_packing_edit()['res_id'])
        wizard.purchase_ids = [(3, second.id)]
        wizard._onchange_purchase_ids()
        wizard.action_apply()
        self.assertEqual((self.content(packing), self.rest(second)), ({self.goods: 9}, {self.cable: 3}))

    def test_added_quantity_does_not_slip_into_another_line(self):
        purchase = self.buy({self.goods: 9, self.cable: 3})
        packing = self.pack(purchase, {self.cable: 3})
        rest = purchase.picking_ids.filtered(lambda p: not p.sudo().packing_list_id)
        rest.move_ids.picked = True
        rest.button_validate()
        purchase.order_line.filtered(lambda l: l.product_id == self.goods).product_qty = 11
        self.assertEqual((self.content(packing), self.rest(purchase)), ({self.cable: 3}, {self.goods: 2}))

    # ------------------------------------------------------------------ tanggal
    def test_earlier_arrival_never_moves_the_order_date(self):
        steps = {'kurangi': lambda p, o: self.edit(p, {self.goods: 2}), 'batalkan': lambda p, o: p.with_user(self.buyer).action_packing_cancel(),
                 'ubah PO': lambda p, o: o.order_line.write({'product_qty': 8})}
        for name, step in steps.items():
            for qty in (5, 9):
                with self.subTest(step=name, qty=qty):
                    purchase = self.buy({self.goods: 9}, days=30)
                    purchase.order_line.price_unit = 60000
                    packing = self.pack(purchase, {self.goods: qty}, eta=self.day(20))
                    step(packing, purchase)
                    self.assertEqual(self.planned(purchase), self.day(30))
                    self.assertLessEqual(self.free_dates(purchase), {self.day(30)})

    def test_goods_on_the_way_are_promised_first(self):
        sale = self.sell({self.goods: 5})
        self.pack(self.buy({self.goods: 9}, origin=sale.name, days=12), {self.goods: 5}, etd=self.day(), eta=self.day(20))
        self.assertEqual((self.state(sale), sale.order_line.supply_text), ('shipped', f'Dalam pengiriman · tiba {self.short(20)}'), 'sisa di PO berjadwal lebih dekat, tetapi belum berangkat')

    # ------------------------------------------------------------------ hak
    def test_cancelling_checks_the_record(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Sebelah'})
        packing = self.pack(self.buy({self.goods: 9}))
        stranger = self.person('Pembeli Sebelah', 'role_supply')
        stranger.sudo().write({'company_ids': [(6, 0, other.ids)], 'company_id': other.id})
        with self.assertRaises(AccessError):
            packing.with_user(stranger).action_cancel()
        batch = self.env['stock.picking.batch'].create({'picking_type_id': self.warehouse.in_type_id.id, 'picking_ids': [(6, 0, self.buy({self.cable: 1}).picking_ids.ids)]})
        with self.assertRaises(AccessError):
            (packing | batch).with_user(self.buyer).action_cancel()
        self.receive(packing.sudo().list_purchase_ids)
        for call in ('action_cancel', 'action_packing_cancel'):
            with self.assertRaises(UserError):
                getattr(packing.with_user(self.buyer), call)()
        self.assertEqual(packing.state, 'done')

    def test_goods_cannot_be_slipped_in_or_out(self):
        packing, other = self.pack(self.buy({self.goods: 9}), etd=self.day()), self.buy({self.cable: 3})
        for user in (self.buyer, self.picker):
            with self.assertRaises(AccessError), self.cr.savepoint():
                other.picking_ids.with_user(user).write({'batch_id': packing.id})
        with self.assertRaises(AccessError), self.cr.savepoint():
            packing.with_user(self.picker).write({'state': 'cancel'})
        packing.sudo().list_picking_ids.with_user(self.picker).write({'batch_id': False})
        packing.with_user(self.picker).action_done()
        self.assertEqual(packing.sudo().list_picking_ids.state, 'done', 'yang terlepas dari batch tetap ikut diterima')

    def test_sales_does_not_read_the_number_through_the_batch(self):
        packing = self.pack(self.buy({self.goods: 9}), list_ref='PL-RAHASIA')
        self.env.invalidate_all()
        self.assertNotIn('PL-RAHASIA', packing.with_user(self.seller).sudo().display_name)
        self.assertIn('PL-RAHASIA', packing.with_user(self.picker).display_name)

    def test_ordinary_batch_of_the_warehouse_is_kept(self):
        purchase = self.buy({self.goods: 9})
        packing = self.pack(purchase, {self.goods: 5})
        rest = purchase.picking_ids.filtered(lambda p: not p.packing_list_id)
        batch = self.env['stock.picking.batch'].create({'picking_type_id': self.warehouse.in_type_id.id, 'picking_ids': [(6, 0, rest.ids)]})
        self.edit(packing, {self.goods: 3})
        self.assertEqual((rest.batch_id, self.rest(purchase)), (batch, {self.goods: 6}))

    def test_orders_are_recalculated_once(self):
        sales = [self.sell({self.goods: 1, self.cable: 1}) for _index in range(2)]
        purchase = self.buy({self.goods: 5, self.cable: 5}, origin=', '.join(s.name for s in sales))
        self.pack(purchase, eta=self.day(20))
        calls = []
        self.patch(type(self.env['stock.picking.batch']), '_packing_sync', lambda batch, orders=None: batch.env.context.get('packing_later') or calls.append(1))
        purchase.write({'order_line': [(1, line.id, {'product_qty': 6}) for line in purchase.order_line]})
        self.assertEqual(len(calls), 1)
