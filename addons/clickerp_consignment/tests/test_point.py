from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import ConsignCase


@tagged('post_install', '-at_install', 'clickerp_consignment')
class TestPoint(ConsignCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Quant = cls.env['stock.quant']
        Quant._update_available_quantity(cls.goods, cls.shelf, 10)
        cls.goods.standard_price = 500
        cls.lots = cls.env['stock.lot'].create([{'name': f'TJ-{n}', 'product_id': cls.serial.id} for n in (1, 2, 3)])
        for lot in cls.lots:
            Quant._update_available_quantity(cls.serial, cls.shelf, 1, lot_id=lot)
        cls.point = cls.env['clickerp.consign.point'].with_user(cls.ani).create({'partner_id': cls.shop.id, 'commission': 20})
        cls.place = cls.point.sudo().location_id
        cls.Note = cls.env['clickerp.consign.note']

    def note(self, kind, *lines, user=None):
        return self.Note.with_user(user or self.ani).create({'point_id': self.point.id, 'kind': kind, 'line_ids': [Command.create({'product_id': p.id, 'qty': qty, **({'lot_id': lot.id} if lot else {})}) for p, qty, lot in lines]})

    def send(self, qty=6, *more):
        note = self.note('send', *([(self.goods, qty, None)] if qty else []), *more)
        note.action_prepare()
        self.validate(note.sudo().picking_ids)
        self.assertEqual(note.state, 'done')
        return note

    def sold(self, qty, user=None):
        note = self.Note.with_user(user or self.ani).browse(self.point.with_user(user or self.ani).action_sold()['res_id'])
        note.line_ids.filtered(lambda l: l.product_id == self.goods).qty = qty
        return note

    # ------------------------------------------------------------------ kirim
    def test_goods_stay_ours_but_are_not_ready(self):
        value = self.own_value()
        ours = self.goods.with_company(self.company)._with_valuation_context().qty_available
        note = self.note('send', (self.goods, 6, None))
        note.action_prepare()
        self.assertEqual((note.state, note.sudo().picking_ids.location_dest_id), ('ready', self.place))
        self.validate(note.sudo().picking_ids)
        self.assertEqual((note.state, self.ready(), self.point.stock_qty), ('done', 4, 6))
        self.assertEqual(self.goods.with_context(sale_ready_only=True).free_qty, 4)
        self.assertEqual((self.own_value(), self.goods.with_company(self.company)._with_valuation_context().qty_available), (value, ours), 'tetap barang dan nilai kita')
        self.assertFalse(self.place.sale_ready)
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 5})]})
        self.assertNotEqual(order.order_line.quote_stock_status, 'Ready')
        order.sudo().action_confirm()
        self.assertEqual(order.picking_ids.move_ids.quantity, 4, 'pesanan lain tidak mengambil barang titipan')

    def test_not_more_than_the_shelf_has(self):
        with self.assertRaisesRegex(UserError, 'tinggal 10'):
            self.note('send', (self.goods, 11, None)).action_prepare()
        with self.assertRaises(UserError):
            self.note('send', (self.goods, 6, None), (self.goods, 6, None)).action_prepare()

    def test_cancelled_transfer_reopens_the_note(self):
        note = self.note('send', (self.goods, 6, None))
        note.action_prepare()
        note.sudo().picking_ids.action_cancel()
        self.assertEqual(note.state, 'draft')
        note.action_prepare()
        note.action_cancel()
        self.assertEqual((note.state, self.ready()), ('cancel', 10))

    # ------------------------------------------------------------------ laku
    def test_one_click_from_count_to_order(self):
        self.send()
        note = self.Note.with_user(self.ani).browse(self.point.action_sold()['res_id'])
        self.assertEqual((note.line_ids.product_id, note.line_ids.stock_qty, note.line_ids.qty, note.line_ids.counted), (self.goods, 6, 0, 6))
        with Form(note) as form, form.line_ids.edit(0) as line:
            line.counted = 4
            self.assertEqual(line.qty, 2)
            line.qty = 3
            self.assertEqual(line.counted, 3)
        action = note.action_sell()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual((order.state, order.partner_id, order.user_id, order.order_line.product_uom_qty, order.order_line.discount), ('sale', self.shop, self.ani, 3, 20))
        self.assertEqual(order.amount_untaxed, 2400, 'harga jual dikurangi komisinya')
        picking = order.sudo().picking_ids
        self.assertEqual((picking.location_id, picking.state, picking.move_ids.quantity, picking.sale_id), (self.place, 'assigned', 3, order))
        self.assertEqual(self.ready(), 4)
        self.validate(picking)
        self.assertEqual((order.order_line.qty_delivered, self.point.stock_qty, note.state, self.point.last_count), (3, 3, 'done', self.today))
        self.assertEqual((note.line_ids.stock_qty, note.line_ids.counted), (6, 3), 'hitungannya tetap terbaca')

    def test_sold_goods_cannot_be_reported_twice(self):
        self.send()
        self.sold(5).action_sell()
        with self.assertRaisesRegex(UserError, 'tinggal 1'):
            again = self.sold(2)
            again.action_sell()

    def test_held_order_keeps_the_reason(self):
        self.send()
        note = self.sold(5)
        Order = self.env.registry['sale.order']
        with patch.object(Order, 'action_confirm', lambda order: (_ for _ in ()).throw(UserError('Perlu persetujuan uji'))):
            action = note.action_sell()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual((order.state, note.state, note.held_note, note.order_open), ('draft', 'done', 'Perlu persetujuan uji', True))
        self.assertEqual(sum(self.point._free().values()), 1, 'yang menunggu pesanan tidak bisa dilaporkan lagi')
        self.assertEqual(order.order_line.quote_stock_status, 'Ready')
        self.confirm(order)
        self.assertEqual((order.picking_ids.location_id, note.held_note), (self.place, False))

    def test_price_limit_still_applies(self):
        """Komisi yang membuat harganya di bawah batas tetap harus disetujui."""
        self.layout.hold_below_limit = True
        self.send()
        note = self.sold(1)
        with patch.object(self.env.registry['sale.order.line'], '_quote_held', lambda lines: lines):
            note.action_sell()
        self.assertEqual(note.order_id.state, 'draft')
        self.assertIn('Harga di bawah batas', note.held_note)

    def test_count_without_sales(self):
        self.send()
        note = self.sold(0)
        note.action_sell()
        self.assertEqual((note.state, note.order_id.id, self.point.last_count, self.point.next_count), ('done', False, self.today, self.today + timedelta(days=30)))

    def test_counting_more_than_recorded(self):
        self.send()
        note = self.sold(0)
        with self.assertRaises(ValidationError):
            note.line_ids.counted = 9

    def test_order_quantity_changed_later(self):
        self.send()
        note = self.sold(3)
        order = self.env['sale.order'].browse(note.action_sell()['res_id'])
        order.sudo().order_line.product_uom_qty = 5
        moves = order.sudo().picking_ids.move_ids.filtered(lambda m: m.state != 'cancel')
        self.assertEqual((set(moves.location_id), sum(moves.mapped('product_uom_qty'))), ({self.place}, 5))
        order.sudo().order_line.product_uom_qty = 2
        moves = order.sudo().picking_ids.move_ids.filtered(lambda m: m.state != 'cancel')
        self.assertEqual((sum(moves.mapped('product_uom_qty')), sum(moves.mapped('quantity'))), (2, 2))
        with self.assertRaisesRegex(UserError, 'tinggal'):
            order.sudo().order_line.product_uom_qty = 9
        order.sudo()._action_cancel()
        self.assertEqual(sum(self.point._free().values()), 6)

    def test_warehouse_in_several_steps(self):
        self.warehouse.delivery_steps = 'pick_ship'
        self.send()
        order = self.env['sale.order'].browse(self.sold(3).action_sell()['res_id']).sudo()
        self.assertEqual((len(order.picking_ids), order.picking_ids.location_id), (1, self.place))
        self.validate(order.picking_ids)
        self.assertEqual(order.order_line.qty_delivered, 3)

    def test_customer_return_goes_back_to_the_consignee(self):
        self.send()
        order = self.env['sale.order'].browse(self.sold(3).action_sell()['res_id']).sudo()
        self.validate(order.picking_ids)
        back = order.picking_ids._create_return()
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        back.action_assign()
        self.validate(back)
        self.assertEqual((back.location_dest_id, self.point.stock_qty, self.ready(), order.order_line.qty_delivered), (self.place, 4, 4, 2), 'menjadi titipan lagi, bukan stok siap jual')
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 1})]})
        self.confirm(order)
        self.validate(order.picking_ids)
        self.assertNotEqual(order.picking_ids._create_return().location_dest_id, self.place, 'pengiriman biasa kembali ke gudang')

    # ------------------------------------------------------------------ konfirmasi pelanggan
    def test_reported_sales_need_no_confirmation(self):
        Control = self.env['clickerp.sale.control']
        control = Control._for(self.company) or Control.create({'company_id': self.company.id})
        control.write({'confirm_mode': 'all'})
        self.send()
        note = self.sold(3)
        note.action_sell()
        self.assertEqual((note.order_id.state, note.held_note), ('sale', False), 'tokonya sendiri yang melapor')
        ordinary = self.env['sale.order'].with_user(self.ani).create({'partner_id': self.shop.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 1})]})
        self.assertTrue(ordinary._order_confirm_needed())
        with patch.object(self.env.registry['sale.order'], '_quote_hold_message', lambda order: 'Tahanan uji'):
            held = self.sold(1)
            held.action_sell()
        order = held.order_id
        self.assertEqual((order.state, held.held_note, order._order_confirm_needed()), ('draft', 'Tahanan uji', False), 'tahanan lain tetap berlaku')
        order.order_line.product_uom_qty = 2
        self.assertTrue(order._order_confirm_needed(), 'melebihi yang dilaporkan')
        order.order_line.product_uom_qty = 1
        order.order_line = [Command.create({'product_id': self.serial.id, 'product_uom_qty': 1})]
        self.assertTrue(order._order_confirm_needed(), 'ada barang yang bukan titipan')

    def test_commission_survives_a_new_quantity(self):
        self.env.ref('base.group_user').sudo()._apply_group(self.env.ref('sale.group_discount_per_so_line').sudo())
        self.point.pricelist_id = self.env['product.pricelist'].create({'name': 'Harga Titip Uji', 'company_id': self.company.id})
        self.send()
        order = self.env['sale.order'].browse(self.sold(3).action_sell()['res_id'])
        self.point.commission = 50
        order.order_line.product_uom_qty = 4
        self.assertEqual((order.order_line.discount, order.amount_untaxed), (20, 3200), 'komisi saat dilaporkan tetap berlaku')

    def test_count_date_cannot_be_ahead(self):
        self.send()
        note = self.sold(1)
        note.date = self.today + timedelta(days=1)
        with self.assertRaisesRegex(UserError, 'paling lambat hari ini'):
            note.action_sell()

    # ------------------------------------------------------------------ satuan dan lot
    def test_order_in_another_unit(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        self.env['stock.quant']._update_available_quantity(self.goods, self.shelf, 30)
        self.send(30)
        with patch.object(self.env.registry['sale.order'], '_quote_hold_message', lambda order: 'Tahanan uji'):
            note = self.sold(24)
            note.action_sell()
        order = note.order_id
        order.order_line.write({'product_uom_id': dozen.id, 'product_uom_qty': 2})
        self.assertTrue(order._consign_reported(), 'dua lusin sama dengan 24 yang dilaporkan')
        self.confirm(order)
        move = order.sudo().picking_ids.move_ids
        self.assertEqual((move.product_qty, move.quantity, move.location_id), (24, 24, self.place))
        self.validate(order.sudo().picking_ids)
        self.assertEqual((order.order_line.qty_delivered, self.point.stock_qty), (2, 6))

    def test_lots_reported_by_quantity(self):
        batch = self.env['product.product'].create({'name': 'Reagen Uji', 'type': 'consu', 'is_storable': True, 'tracking': 'lot', 'list_price': 100, 'taxes_id': [Command.clear()]})
        lots = self.env['stock.lot'].create([{'name': name, 'product_id': batch.id} for name in ('LOT-A', 'LOT-B')])
        for lot in lots:
            self.env['stock.quant']._update_available_quantity(batch, self.shelf, 10, lot_id=lot)
        self.send(0, *[(batch, 10, lot) for lot in lots])
        note = self.Note.with_user(self.ani).browse(self.point.action_sold()['res_id'])
        for lot, qty in zip(lots, (2, 7)):
            note.line_ids.filtered(lambda l, lot=lot: l.lot_id == lot).qty = qty
        order = self.env['sale.order'].browse(note.action_sell()['res_id']).sudo()
        reserved = lambda: {row.lot_id: row.quantity for row in order.picking_ids.move_ids.filtered(lambda m: m.state != 'cancel').move_line_ids}      # noqa: E731
        self.assertEqual(reserved(), {lots[0]: 2, lots[1]: 7})
        order.order_line.product_uom_qty = 11
        self.assertEqual(sum(row.quantity for row in order.picking_ids.move_ids.move_line_ids), 11)
        self.validate(order.picking_ids)
        self.assertEqual(self.point.stock_qty, 9)

    def test_delivery_can_validate_itself(self):
        self.company.consign_out_auto = True
        self.send()
        order = self.env['sale.order'].browse(self.sold(3).action_sell()['res_id'])
        self.assertEqual((order.sudo().picking_ids.state, order.order_line.qty_delivered, self.point.stock_qty), ('done', 3, 3))

    def test_the_reported_serial_leaves(self):
        self.send(0, *[(self.serial, 1, lot) for lot in self.lots[:2]])
        self.assertEqual(self.point.stock_qty, 2)
        note = self.Note.with_user(self.ani).browse(self.point.action_sold()['res_id'])
        self.assertEqual(note.line_ids.lot_id, self.lots[:2])
        note.line_ids.filtered(lambda l: l.lot_id == self.lots[1]).qty = 1
        order = self.env['sale.order'].browse(note.action_sell()['res_id']).sudo()
        self.assertFalse(note.held_note)
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, self.lots[1])
        self.validate(order.picking_ids)
        back = self.Note.with_user(self.ani).browse(self.point.action_back()['res_id'])
        self.assertEqual(back.line_ids.lot_id, self.lots[0])
        with self.assertRaises(ValidationError):
            back.line_ids.qty = 2

    # ------------------------------------------------------------------ tarik kembali
    def test_take_back_the_rest(self):
        self.send()
        note = self.Note.with_user(self.ani).browse(self.point.action_back()['res_id'])
        self.assertEqual(note.line_ids.qty, 6)
        note.action_prepare()
        with self.assertRaisesRegex(UserError, 'Tidak ada barang titipan'):
            self.point.action_sold()
        self.validate(note.sudo().picking_ids)
        self.assertEqual((note.state, self.ready(), self.point.stock_qty), ('done', 10, 0))
        self.point.active = False

    def test_full_point_cannot_be_archived(self):
        self.send()
        with self.assertRaises(UserError):
            self.point.active = False

    # ------------------------------------------------------------------ umur dan pengingat
    def test_age_counts_from_arrival_at_the_shop(self):
        self.send(4)
        lines = self.env['stock.move.line'].search([('location_dest_id', '=', self.place.id)])
        self.env.cr.execute('UPDATE stock_move_line SET date = %s WHERE id IN %s', [fields.Datetime.now() - timedelta(days=100, hours=1), tuple(lines.ids)])
        self.env.cr.execute("UPDATE stock_quant SET in_date = %s WHERE product_id = %s", [fields.Datetime.now() - timedelta(days=700), self.goods.id])
        self.env.invalidate_all()
        row = self.env['clickerp.consign.stock'].with_user(self.ani).search([('point_id', '=', self.point.id)])
        self.assertEqual((row.qty, row.age_days, row.old), (4, 100, True))
        self.send(2)
        self.assertEqual(self.point.oldest_days, 100)
        order = self.env['sale.order'].browse(self.sold(4).action_sell()['res_id']).sudo()
        self.validate(order.picking_ids)
        row = self.env['clickerp.consign.stock'].search([('point_id', '=', self.point.id)])
        self.assertEqual((row.qty, row.age_days, row.old), (2, 0, False), 'yang lebih dulu dikirim dianggap laku lebih dulu')

    def test_reminder_is_single_and_closes_itself(self):
        self.send()
        self.assertEqual(self.point.next_count, self.today + timedelta(days=30))
        Point = self.env['clickerp.consign.point']
        Point._cron_remind()
        self.assertFalse(self.point.sudo().activity_ids)
        day = self.today + timedelta(days=31)
        with patch.object(self.env.registry['res.company'], '_clickerp_local_day', lambda company, moment=None: day):
            Point._cron_remind()
            Point._cron_remind()
        activity = self.point.sudo().activity_ids
        self.assertEqual((len(activity), activity.user_id), (1, self.ani))
        self.sold(0).action_sell()
        self.assertFalse(self.point.sudo().activity_ids)

    def test_reminder_can_be_switched_off_per_point(self):
        self.send()
        self.point.count_days = 0
        self.assertFalse(self.point.next_count)

    # ------------------------------------------------------------------ hak
    def test_rights(self):
        note = self.send()
        self.assertFalse(self.env['clickerp.consign.point'].with_user(self.budi).search([('id', '=', self.point.id)]))
        with self.assertRaises(AccessError):
            self.point.with_user(self.budi).action_sold()
        with self.assertRaises(AccessError):
            note.write({'state': 'draft'})
        with self.assertRaises(UserError):
            note.line_ids = [Command.clear()]
        self.assertIn(self.point, self.env['clickerp.consign.point'].with_user(self.maya).search([]))
        seen = self.point.with_user(self.keeper)
        self.assertEqual(seen.stock_qty, 6)
        with self.assertRaises(AccessError):
            seen.read(['commission'])
        with self.assertRaises(AccessError):
            seen.action_send()
        self.assertNotIn('commission', seen.get_view(view_type='form')['arch'])
        self.assertEqual(self.sold(1, user=self.maya).action_sell()['res_model'], 'sale.order')

    def test_links_cannot_be_written_directly(self):
        note = self.send()
        order = self.env['sale.order'].with_user(self.ani).create({'partner_id': self.shop.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 1})]})
        line = {'product_id': self.goods.id, 'product_uom_qty': 1, 'consign_point_id': self.point.id}
        for work in (lambda: order.order_line.write({'consign_point_id': self.point.id}), lambda: order.write({'consign_note_id': note.id}), lambda: order.write({'order_line': [Command.create(line)]}),
                     lambda: order.order_line.write({'consign_commission': 90}), lambda: note.sudo().picking_ids.with_user(self.ani).sudo(False).write({'consign_note_id': False})):
            with self.assertRaises(AccessError):
                work()
        sneaky = self.env['sale.order'].with_user(self.ani).with_context(default_consign_note_id=note.id, default_consign_point_id=self.point.id).create({'partner_id': self.shop.id, 'order_line': [Command.create({'product_id': self.goods.id})]})
        self.assertFalse(sneaky.consign_note_id or sneaky.order_line.consign_point_id)

    def test_note_lines_follow_their_note(self):
        note = self.send()
        Line, draft = self.env['clickerp.consign.note.line'].with_user(self.ani), self.note('send', (self.goods, 1, None))
        for work in (lambda: Line.create({'note_id': note.id, 'product_id': self.goods.id, 'qty': 1}), lambda: note.line_ids.write({'qty': 1}), lambda: note.line_ids.unlink(), lambda: draft.line_ids.write({'note_id': note.id})):
            with self.assertRaises(UserError), self.env.cr.savepoint():
                work()
        with self.assertRaises(AccessError):
            draft.line_ids.write({'stock_was': 5})
        draft.line_ids.qty = 2

    def test_point_of_another_company_is_refused(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Kirim', 'consign_out': True})
        far = self.env['clickerp.consign.point'].with_company(other).create({'partner_id': self.shop.id, 'company_id': other.id, 'warehouse_id': self.env['stock.warehouse'].search([('company_id', '=', other.id)], limit=1).id})
        order = self.env['sale.order'].create({'partner_id': self.shop.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_uom_qty': 1, 'consign_point_id': far.id})]})
        with self.assertRaisesRegex(UserError, 'perusahaan lain'):
            order.sudo().action_confirm()

    def test_each_step_writes_its_turn(self):
        self.send()
        turn = self.point.turn
        self.sold(1).action_sell()
        self.assertGreater(self.point.turn, turn)

    def test_cannot_switch_off_with_goods_out(self):
        self.send()
        with self.assertRaisesRegex(UserError, '6 barang di Toko Titipan'):
            self.company.consign_out = False
        note = self.Note.with_user(self.ani).browse(self.point.action_back()['res_id'])
        note.action_prepare()
        self.validate(note.sudo().picking_ids)
        self.company.consign_out = False
        self.assertFalse(self.ani.has_group('clickerp_consignment.group_consign_out_sales'))

    def test_other_company(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Titip Jual'})
        with self.assertRaisesRegex(UserError, 'belum dinyalakan'):
            self.env['clickerp.consign.point'].with_company(other).create({'partner_id': self.shop.id, 'company_id': other.id})
        other.consign_out = True
        far = self.env['clickerp.consign.point'].with_company(other).create({'partner_id': self.shop.id, 'company_id': other.id})
        self.assertEqual((far.location_id.company_id, far.location_id.location_id != self.place.location_id), (other, True))
        self.assertFalse(self.env['clickerp.consign.point'].with_user(self.maya).search([('id', '=', far.id)]))

    def test_vendor_goods_passed_on(self):
        """Barang titipan pemasok yang kita titipkan lagi tetap ditagihkan ke pemasoknya setelah laku."""
        vendor = self.env['clickerp.consign.vendor'].create({'partner_id': self.supplier.id, 'line_ids': [Command.create({'product_id': self.goods.id, 'price': 600})]})
        self.env['stock.quant']._update_available_quantity(self.goods, self.shelf, -10)
        self.env['stock.quant']._update_available_quantity(self.goods, self.shelf, 6, owner_id=self.supplier)
        self.send()
        self.assertEqual(vendor.open_qty, 0)
        self.validate(self.env['sale.order'].browse(self.sold(2).action_sell()['res_id']).sudo().picking_ids)
        self.env.invalidate_all()
        self.assertEqual((vendor.open_qty, vendor.stock_qty), (2, 4))

    def test_screens(self):
        note = self.send()
        for user in (self.ani, self.maya, self.keeper):
            Form(self.point.with_user(user))
            Form(note.with_user(user))
            for model in ('clickerp.consign.point', 'clickerp.consign.note', 'clickerp.consign.stock'):
                self.env[model].with_user(user).get_views([(False, 'list'), (False, 'search')])
        with Form(self.Note.with_user(self.ani)) as form:
            form.kind = 'sold'
            form.point_id = self.point
            self.assertEqual(len(form.line_ids), 1)
        Form(self.sold(1).with_user(self.maya))
        Form(self.env['res.config.settings'].with_user(new_test_user(self.env, 'titip_admin', 'base.group_system,stock.group_stock_manager')))
