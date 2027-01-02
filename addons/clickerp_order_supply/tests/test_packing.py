from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .common import SupplyCase


class PackingCase(SupplyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.buyer = cls.person('Pembeli Murni', 'role_supply')
        cls.picker = cls.person('Gudang Murni', 'role_warehouse')
        cls.seller = cls.person('Sales Murni', 'role_sales')

    def wizard(self, purchases, quantities=None, user=None, **vals):
        Build = self.env['clickerp.packing.build'].with_user(user or self.buyer)
        wizard = Build.browse(purchases.with_user(user or self.buyer).action_packing_build()['res_id'])
        for line in wizard.line_ids:
            if quantities is not None:
                line.qty = quantities.get(line.product_id, 0)
        wizard.write(vals)
        return wizard

    def pack(self, purchases, quantities=None, user=None, **vals):
        wizard = self.wizard(purchases, quantities, user, **{'list_ref': 'PL-UJI', **vals})
        return self.env['stock.picking.batch'].browse(wizard.action_apply()['res_id'])

    def content(self, packing):
        self.env.invalidate_all()
        totals = {}
        for move in packing.sudo().list_move_ids:
            totals[move.product_id] = totals.get(move.product_id, 0) + move.product_uom_qty
        return totals

    def rest(self, purchase):
        """Yang masih menunggu di PO, di luar packing list."""
        self.env.invalidate_all()
        moves = purchase.sudo().order_line.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and not m.picking_id.packing_list_id)
        return {product: sum(group.mapped('product_uom_qty')) for product, group in moves.grouped('product_id').items()}


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPackingContent(PackingCase):
    """Isi packing list, dan jumlah yang tidak pernah hilang atau ganda."""

    def test_two_orders_in_one_shipment(self):
        first, second = self.buy({self.goods: 9, self.cable: 4}), self.buy({self.cable: 3})
        packing = self.pack(first | second, {self.goods: 5, self.cable: 3}, waybill_ref='AWB-1')
        self.assertEqual(self.content(packing), {self.goods: 5, self.cable: 6})
        self.assertEqual((self.rest(first), self.rest(second)), ({self.goods: 4, self.cable: 1}, {}))
        self.assertEqual((packing.list_ref, packing.waybill_ref, packing.state, packing.list_stage), ('PL-UJI', 'AWB-1', 'in_progress', 'preparing'))
        self.assertEqual(packing.sudo().list_purchase_ids, first | second)

    def test_import_steps(self):
        purchase = self.buy({self.goods: 9})
        packing = self.pack(purchase, {self.goods: 9})
        today = self.env.company._clickerp_local_day()
        with self.assertRaises(AccessError):
            self.env['clickerp.expedition'].with_user(self.buyer).create({'name': 'Forwarder Uji'})     # daftarnya dijaga manajernya
        forwarder = self.env['clickerp.expedition'].create({'name': 'Forwarder Uji'})
        packing.with_user(self.buyer).write({'forwarder_id': forwarder.id, 'etd': today, 'eta': today})
        self.assertEqual(packing.list_stage, 'shipped')
        packing.with_user(self.buyer).transit_step = 'customs'
        self.assertEqual((packing.list_stage, packing.list_late), ('customs', False))
        with self.assertRaises(AccessError):
            packing.with_user(self.picker).transit_step = 'released'

    def test_everything_left_is_the_default(self):
        purchase = self.buy({self.goods: 9})
        self.pack(purchase, {self.goods: 5})
        wizard = self.wizard(purchase)
        self.assertEqual([(line.left, line.qty) for line in wizard.line_ids], [(4, 4)])
        second = self.env['stock.picking.batch'].browse(wizard.action_apply()['res_id'])
        self.assertEqual((self.content(second), self.rest(purchase)), ({self.goods: 4}, {}))

    def test_more_than_left_is_refused(self):
        purchase = self.buy({self.goods: 9})
        with self.assertRaises(UserError):
            self.pack(purchase, {self.goods: 10})
        with self.assertRaises(UserError):
            self.pack(purchase, {self.goods: 0})
        # dua pembeli membuka layar yang sama; yang kedua tidak boleh memakai jumlah yang sudah dipakai
        first, late = self.wizard(purchase, {self.goods: 6}), self.wizard(purchase, {self.goods: 6})
        first.action_apply()
        with self.assertRaises(UserError):
            late.action_apply()
        self.assertEqual(self.rest(purchase), {self.goods: 3})

    def test_content_can_be_corrected(self):
        purchase = self.buy({self.goods: 9, self.cable: 4})
        packing = self.pack(purchase, {self.goods: 5, self.cable: 4})
        for wanted in ({self.goods: 7, self.cable: 1}, {self.goods: 2, self.cable: 0}, {self.goods: 9, self.cable: 4}):
            wizard = self.env['clickerp.packing.build'].with_user(self.buyer).browse(packing.with_user(self.buyer).action_packing_edit()['res_id'])
            for line in wizard.line_ids:
                line.qty = wanted[line.product_id]
            wizard.action_apply()
            self.assertEqual(self.content(packing), {product: qty for product, qty in wanted.items() if qty})
            left = {self.goods: 9 - wanted[self.goods], self.cable: 4 - wanted[self.cable]}
            self.assertEqual(self.rest(purchase), {product: qty for product, qty in left.items() if qty})
        self.assertEqual(len(purchase.picking_ids.filtered(lambda p: p.state != 'cancel')), 1, 'tidak ada penerimaan kosong yang tertinggal')

    def test_cancelled_list_gives_everything_back(self):
        purchase = self.buy({self.goods: 9})
        packing = self.pack(purchase, {self.goods: 5}, eta=self.day(40))
        packing.with_user(self.buyer).action_packing_cancel()
        self.assertEqual((packing.state, self.content(packing), self.rest(purchase)), ('cancel', {}, {self.goods: 9}))
        moves = purchase.order_line.move_ids.filtered(lambda m: m.state != 'cancel')
        self.assertEqual({self.company._clickerp_local_day(m.date) for m in moves}, {self.day(5)}, 'kembali ke jadwal PO')

    def test_units_and_whole_receipt(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        purchase = self.buy({self.goods: 2}, confirm=False)
        purchase.order_line.uom_id = dozen
        purchase.order_line.product_qty = 2
        purchase.button_confirm()
        packing = self.pack(purchase, {self.goods: 1})
        moves = packing.sudo().list_move_ids
        self.assertEqual((sum(moves.mapped('product_qty')), sum(self.rest(purchase).values())), (12, 12))

    def test_one_warehouse_and_one_company(self):
        other = self.env['stock.warehouse'].create({'name': 'Gudang Kedua', 'code': 'GD2', 'company_id': self.company.id})
        first = self.buy({self.goods: 2})
        second = self.buy({self.goods: 2}, confirm=False)
        second.picking_type_id = other.in_type_id
        second.button_confirm()
        with self.assertRaises(UserError):
            self.pack(first | second)

    def test_nothing_left(self):
        purchase = self.buy({self.goods: 2})
        self.receive(purchase)
        with self.assertRaises(UserError):
            purchase.with_user(self.buyer).action_packing_build()
        with self.assertRaises(UserError):
            self.buy({self.goods: 2}, confirm=False).with_user(self.buyer).action_packing_build()

    def test_receipt_already_being_counted_is_left_alone(self):
        purchase = self.buy({self.goods: 5})
        purchase.picking_ids.move_ids.picked = True
        with self.assertRaises(UserError):
            self.pack(purchase, {self.goods: 2})

    def test_same_reference_is_mentioned(self):
        self.pack(self.buy({self.goods: 2}), waybill_ref='AWB-9')
        wizard = self.wizard(self.buy({self.goods: 2}), list_ref='PL-LAIN', waybill_ref='awb-9')
        self.assertIn('AWB-9', wizard.same_note)
        wizard.write({'waybill_ref': 'AWB-10'})
        self.assertFalse(wizard.same_note)

    def test_filled_on_the_form(self):
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        with Form(self.env['clickerp.packing.build'].with_user(self.buyer)) as form:
            form.purchase_ids.add(first)
            with form.line_ids.edit(0) as line:
                line.qty = 5
            form.purchase_ids.add(second)
            self.assertEqual([(line['left'], line['qty']) for line in form.line_ids._records], [(9, 5), (3, 3)], 'yang sudah diketik tidak hilang')
            form.list_ref = 'PL-778'
        packing = self.env['stock.picking.batch'].browse(form.record.action_apply()['res_id'])
        self.assertEqual(self.content(packing), {self.goods: 5, self.cable: 3})


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPackingDates(PackingCase):
    """Tanggal per kiriman, dan yang dilihat sales."""

    def arrivals(self, purchase):
        self.env.invalidate_all()
        return sorted((self.company._clickerp_local_day(m.date), m.product_uom_qty) for m in purchase.sudo().order_line.move_ids if m.state not in ('done', 'cancel'))

    def test_each_shipment_has_its_own_date(self):
        purchase = self.buy({self.goods: 9})
        self.pack(purchase, {self.goods: 5}, eta=self.day(20))
        self.pack(purchase, {self.goods: 3}, eta=self.day(30))
        self.assertEqual(self.arrivals(purchase), [(self.day(5), 1), (self.day(20), 5), (self.day(30), 3)])
        self.assertEqual(self.company._clickerp_local_day(purchase.order_line.date_planned), self.day(5), 'janji pemasok di PO tidak ikut berubah')
        purchase.order_line.date_planned = self.moment(8)
        self.assertEqual(self.arrivals(purchase), [(self.day(8), 1), (self.day(20), 5), (self.day(30), 3)])

    def test_sales_sees_the_shipment(self):
        sale = self.sell({self.goods: 9})
        purchase = self.buy({self.goods: 9}, origin=sale.name)
        self.assertEqual(self.state(sale), 'ordered')
        packing = self.pack(purchase, eta=self.day(20))
        self.assertEqual(self.state(sale), 'ordered', 'belum berangkat')
        packing.with_user(self.buyer).etd = self.day(1)
        self.assertEqual((packing.list_stage, self.state(sale)), ('preparing', 'ordered'))
        packing.with_user(self.buyer).etd = self.day()
        self.assertEqual((packing.list_stage, self.state(sale)), ('shipped', 'shipped'))
        self.assertEqual(sale.order_line.supply_text, f'Dalam pengiriman · tiba {self.short(20)}')

    def test_partly_shipped(self):
        sale = self.sell({self.goods: 9})
        self.pack(self.buy({self.goods: 9}, origin=sale.name), {self.goods: 5}, etd=self.day(), eta=self.day(3))
        self.assertEqual(self.state(sale), 'ordered', 'mengikuti bagian yang paling tertinggal')
        self.assertIn('5 dalam pengiriman, 4 dipesan', sale.order_line.supply_text)

    def test_new_arrival_date_reaches_the_order(self):
        sale = self.sell({self.goods: 9}, days=10)
        packing = self.pack(self.buy({self.goods: 9}, origin=sale.name), etd=self.day(), eta=self.day(8))
        self.sync()
        self.assertFalse(sale.ready_late_days)
        packing.with_user(self.buyer).eta = self.day(17)
        self.assertEqual((sale.order_line.supply_date, sale.ready_late_days), (self.day(17), 7), 'langsung, tanpa menunggu penjadwal')
        packing.with_user(self.buyer).eta = False
        self.assertEqual(sale.order_line.supply_date, self.day(5), 'tanpa perkiraan tiba, jadwal PO yang dipakai')

    def test_dates_must_make_sense(self):
        with self.assertRaises(ValidationError):
            self.pack(self.buy({self.goods: 1}), etd=self.day(5), eta=self.day(4))


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPackingReceipt(PackingCase):
    """Penerimaan oleh Gudang, dan PO yang berubah di tengah jalan."""

    def take(self, packing, quantities=None):
        packing = packing.with_user(self.picker)
        for move in packing.picking_ids.move_ids:
            move.quantity = move.product_uom_qty if quantities is None else quantities.get(move.product_id, 0)
            move.picked = move.quantity > 0
        out = packing.with_context(skip_backorder=True).action_done()
        self.sync()
        return out

    def test_received_at_once(self):
        sale = self.sell({self.goods: 9})
        first, second = self.buy({self.goods: 9}, origin=sale.name), self.buy({self.cable: 3})
        packing = self.pack(first | second, etd=self.day(), eta=self.day())
        self.take(packing)
        self.assertEqual((packing.state, packing.list_stage, self.content(packing)), ('done', 'arrived', {self.goods: 9, self.cable: 3}))
        self.assertEqual((first.order_line.qty_received, second.order_line.qty_received, self.state(sale)), (9, 3, 'ready'))

    def test_short_shipment_goes_back_to_the_order(self):
        sale = self.sell({self.goods: 9})
        purchase = self.buy({self.goods: 9}, origin=sale.name)
        packing = self.pack(purchase, etd=self.day(), eta=self.day())
        self.take(packing, {self.goods: 5})
        self.assertEqual((packing.list_stage, self.rest(purchase)), ('arrived', {self.goods: 4}))
        self.assertEqual(self.state(sale), 'ordered')
        self.assertIn('5 siap, 4 dipesan', sale.order_line.supply_text)

    def test_received_one_by_one_stays_on_the_list(self):
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        packing = self.pack(first | second, etd=self.day())
        self.receive(first)
        self.assertEqual((packing.list_stage, self.content(packing)), ('shipped', {self.goods: 9, self.cable: 3}))
        self.receive(second)
        self.assertEqual((packing.list_stage, self.content(packing)), ('arrived', {self.goods: 9, self.cable: 3}))

    def test_changed_order_quantity_keeps_the_shipment(self):
        purchase = self.buy({self.goods: 9})
        purchase.order_line.price_unit = 60000      # sama dengan daftar harga pemasok: harga yang ikut berubah membuat inti memisahkan barangnya
        packing = self.pack(purchase, {self.goods: 5}, eta=self.day(20))
        for total, packed, left in ((12, 5, 7), (6, 5, 1), (5, 5, 0), (3, 3, 0), (9, 3, 6)):
            purchase.order_line.product_qty = total
            self.assertEqual((self.content(packing).get(self.goods, 0), self.rest(purchase).get(self.goods, 0)), (packed, left), total)
            self.assertFalse(purchase.order_line.move_ids.filtered(lambda m: m.location_dest_id.usage == 'supplier' and m.state not in ('done', 'cancel')), 'tanpa retur yang menunggu')

    def test_whole_order_packed_then_added(self):
        sale = self.sell({self.goods: 9})
        purchase = self.buy({self.goods: 9}, origin=sale.name)
        packing = self.pack(purchase, eta=self.day(20))
        purchase.write({'order_line': [(0, 0, {'product_id': self.cable.id, 'product_qty': 4, 'price_unit': 1000, 'date_planned': self.moment(5)})]})
        self.assertEqual((self.content(packing), self.rest(purchase)), ({self.goods: 9}, {self.cable: 4}), 'barang tambahan tidak ikut kiriman yang sudah disusun')
        self.assertEqual(purchase.order_line[0].supply_for, f'{sale.name} (9)')

    def test_cancelled_order_leaves_the_list(self):
        sale = self.sell({self.goods: 9})
        first, second = self.buy({self.goods: 9}, origin=sale.name), self.buy({self.cable: 3})
        packing = self.pack(first | second)
        first.button_cancel()
        self.assertEqual(self.content(packing), {self.cable: 3})
        self.assertNotEqual(sale.picking_ids.state, 'cancel')
        self.assertEqual(self.state(sale), 'open')
        second.button_cancel()
        self.assertEqual((packing.state, packing.list_stage), ('cancel', 'cancel'))

    def test_two_orders_served_by_one_shipment(self):
        late, soon = self.sell({self.goods: 5}, days=40), self.sell({self.goods: 4}, days=10)
        purchase = self.buy({self.goods: 9}, origin=f'{late.name}, {soon.name}')
        packing = self.pack(purchase, {self.goods: 4}, etd=self.day(), eta=self.day(2))
        self.sync()
        self.assertEqual((soon.order_line.supply_state, late.order_line.supply_state), ('shipped', 'ordered'), 'yang jadwalnya terdekat didahulukan')
        self.take(packing)
        self.assertEqual((soon.order_line.supply_state, late.order_line.supply_state), ('ready', 'ordered'))

    def test_quality_checks_follow_the_goods(self):
        point = self.env['clickerp.quality.point'].create({'title': 'Periksa kabel', 'picking_type_ids': [(6, 0, self.warehouse.in_type_id.ids)], 'product_ids': [(6, 0, self.cable.ids)]})
        purchase = self.buy({self.goods: 9, self.cable: 4})
        purchase.picking_ids._create_quality_checks()
        packing = self.pack(purchase, {self.cable: 4})
        packed = packing.sudo().list_picking_ids
        self.assertEqual(packed.quality_check_ids.point_id, point)
        self.assertFalse((purchase.picking_ids - packed).quality_check_ids)

    def test_one_import_cost_document(self):
        self.company.write({'landed_cost_active': True})
        first, second = self.buy({self.goods: 9}), self.buy({self.cable: 3})
        packing = self.pack(first | second)
        with self.assertRaises(UserError):
            packing.with_user(self.buyer).action_packing_landed_cost()
        self.take(packing)
        cost = self.env['stock.landed.cost'].browse(packing.with_user(self.buyer).action_packing_landed_cost()['res_id'])
        self.assertEqual(cost.sudo().picking_ids, packing.sudo().list_picking_ids)
        self.assertEqual(packing.with_user(self.buyer).action_packing_landed_cost()['res_id'], cost.id)

    def test_found_by_scanning(self):
        packing = self.pack(self.buy({self.goods: 9}), list_ref='PL-SCAN', waybill_ref='AWB-SCAN')
        service = self.env['clickerp.barcode.service'].with_user(self.picker)
        for code in ('PL-SCAN', 'awb-scan', packing.name):
            found = service.resolve(code)
            self.assertEqual((found['type'], found.get('id')), ('document', packing.id), code)
        rows = service.list_documents('batch', search='AWB-SCAN')
        self.assertEqual([(row['id'], row['name']) for row in rows], [(packing.id, f'PL-SCAN · {packing.name}')])
        self.assertIn(self.vendor.name, rows[0]['partner'])


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPackingRoles(PackingCase):

    def test_who_does_what(self):
        purchase = self.buy({self.goods: 9})
        packing = self.pack(purchase, {self.goods: 5})
        director = self.person('Direktur Uji', 'role_director')
        packing.with_user(self.buyer).write({'eta': self.day(20), 'waybill_ref': 'AWB-2'})
        for user in (self.picker, director):
            self.assertEqual(packing.with_user(user).read(['list_ref'])[0]['list_ref'], 'PL-UJI')
            for call in (lambda p: p.write({'eta': self.day(9)}), lambda p: p.action_packing_edit(), lambda p: p.action_packing_cancel()):
                with self.assertRaises(AccessError), self.cr.savepoint():
                    call(packing.with_user(user))
            with self.assertRaises(AccessError):
                purchase.with_user(user).action_packing_build()
        with self.assertRaises(AccessError):
            packing.with_user(self.buyer).action_done()     # barang masuk stok hanya oleh Gudang
        for values in ({'state': 'done'}, {'picking_ids': [(5, 0, 0)]}, {'packing_list': False}):
            with self.assertRaises(AccessError), self.cr.savepoint():
                packing.with_user(self.buyer).write(values)
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            packing.with_user(self.picker).unlink()

    def test_ordinary_batches_are_not_touched(self):
        batch = self.env['stock.picking.batch'].with_user(self.picker).create({'picking_type_id': self.warehouse.in_type_id.id})
        self.assertFalse(batch.packing_list)
        with self.assertRaises(AccessError):
            batch.with_user(self.buyer).read(['name'])
        with self.assertRaises(AccessError):
            batch.write({'packing_list': True})
        batch.unlink()

    def test_sales_never_reaches_it(self):
        sale = self.sell({self.goods: 9})
        packing = self.pack(self.buy({self.goods: 9}, origin=sale.name), etd=self.day(), eta=self.day(3), waybill_ref='AWB-RAHASIA')
        self.sync()
        with self.assertRaises(AccessError):
            packing.with_user(self.seller).read(['list_ref'])
        with self.assertRaises(AccessError):
            self.env['stock.picking.batch'].with_user(self.seller).search_read([], ['waybill_ref'])
        text = str(sale.with_user(self.seller).order_line.read(['supply_text', 'supply_state', 'supply_date']))
        for secret in ('AWB', 'PL-UJI', packing.name, self.vendor.name):
            self.assertNotIn(secret, text)
        with self.assertRaises(AccessError):
            sale.picking_ids.with_user(self.seller).read(['packing_list_id'])

    def test_content_field_is_written_by_the_system_only(self):
        purchase, other = self.buy({self.goods: 9}), self.buy({self.goods: 2})
        packing = self.pack(purchase)
        for user in (self.buyer, self.picker):
            with self.assertRaises(AccessError), self.cr.savepoint():
                other.picking_ids.with_user(user).write({'packing_list_id': packing.id})
