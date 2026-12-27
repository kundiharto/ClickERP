from unittest.mock import patch
"""Daftar Alat Pelanggan: terisi dari pengiriman, jatuh temponya dihitung, dan nomor seri boleh menyusul."""
from dateutil.relativedelta import relativedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import UnitCommon


@tagged('post_install', '-at_install', 'clickerp_customer_calibration')
class TestUnits(UnitCommon):

    def test_interval_follows_the_nearest_setting(self):
        device, other = self.device.product_tmpl_id, self.bulk.product_tmpl_id
        self.assertEqual((device.recal_effective, other.recal_effective), (12, 12), 'ikut kategori induk')
        self.categ.recal_months = 6
        device.recal_months = 24
        self.assertEqual((device.recal_effective, other.recal_effective), (24, 6))
        self.categ.recal_skip = True
        self.assertEqual((device.recal_effective, other.recal_effective), (24, 0))
        self.assertEqual(self.service.product_tmpl_id.recal_effective, 0, 'jasa bukan alat')
        with self.assertRaises(ValidationError):
            self.categ.recal_months = -1

    def test_delivery_fills_the_list(self):
        unit = self.sold(serial='SN-1')
        self.assertEqual((unit.partner_id, unit.product_id, unit.serial, unit.qty, unit.user_id), (self.customer, self.device, 'SN-1', 1, self.sales))
        self.assertEqual(unit.due_date, unit.delivered_on + relativedelta(months=12))
        self.assertTrue(unit.order_name)

    def test_two_serials_have_two_due_dates_and_sync_is_repeatable(self):
        first, second = self.sold(serial='SN-1', months_ago=11), self.sold(serial='SN-2', months_ago=3)
        self.assertNotEqual(first.due_date, second.due_date)
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual(self.Unit.search_count([('partner_id', '=', self.customer.id)]), 2)

    def test_skipped_products_are_left_out(self):
        self.assertFalse(self.sold(self.plain, qty=5))

    def test_old_deliveries_follow_the_setting(self):
        self.policy.history_months = 6
        self.assertFalse(self.sold(serial='SN-1', months_ago=8))
        self.policy.history_months = 12
        self.assertEqual(self.policy.with_user(self.boss).action_fetch()['params']['type'], 'success')
        self.assertEqual(self.Unit.search([]).serial, 'SN-1')

    def test_category_switched_on_later_reaches_back(self):
        self.root_categ.recal_months = 0
        self.assertFalse(self.sold(serial='SN-1'))
        self.root_categ.recal_months = 12
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual(self.Unit.search([]).serial, 'SN-1')
        self.root_categ.recal_months = 6
        unit = self.Unit.search([])
        self.assertEqual(unit.due_date, unit.delivered_on + relativedelta(months=6), 'aturan baru langsung berlaku')
        unit.own_months = 3
        self.assertEqual(unit.due_date, unit.delivered_on + relativedelta(months=3))

    def test_returned_serial_leaves_the_list(self):
        unit = self.sold(serial='SN-1')
        self.give_back(unit.picking_id)
        self.Unit._sync_deliveries(self.env.company)
        self.assertFalse(unit.active)
        self.assertEqual(self.Unit.with_context(active_test=False).search_count([('partner_id', '=', self.customer.id)]), 1, 'tidak dibuat lagi')

    def test_partial_return_without_serial(self):
        unit = self.sold(self.bulk, qty=3)
        self.assertEqual((unit.qty, unit.serial), (3, False))
        self.give_back(unit.picking_id, 1)
        self.Unit._sync_deliveries(self.env.company)
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual((unit.qty, unit.active), (2, True))

    def test_return_of_an_unknown_serial_asks_for_a_check(self):
        unit = self.sold(self.bulk, qty=2)
        unit.serial = 'A1, A2'
        self.give_back(unit.picking_id, 1)
        self.Unit._sync_deliveries(self.env.company)
        units = self.Unit.search([('picking_id', '=', unit.picking_id.id)])
        self.assertEqual(len(units), 2, 'sistem tidak menebak mana yang diretur')
        self.assertTrue(all(units.mapped('return_check')))
        units[0].active = False
        self.Unit._sync_deliveries(self.env.company)
        self.assertFalse(units[1].return_check)

    def test_typing_serials_splits_the_row(self):
        unit = self.sold(self.bulk, qty=4)
        unit.with_user(self.sales).serial = ' T-1; T-2 '
        units = self.Unit.search([('picking_id', '=', unit.picking_id.id)])
        self.assertEqual(sorted((u.serial or '', u.qty) for u in units), [('', 2), ('T-1', 1), ('T-2', 1)])
        self.assertEqual(len(set(units.mapped('due_date'))), 1)
        with self.assertRaises(UserError):
            units.filtered(lambda u: not u.serial).serial = 'X1, X2, X3'
        with self.assertRaises(ValidationError):
            units.filtered(lambda u: not u.serial).serial = 'T-1'
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual(sum(self.Unit.search([('picking_id', '=', unit.picking_id.id)]).mapped('qty')), 4)

    def test_resold_serial_moves_to_the_new_customer(self):
        unit = self.sold(serial='SN-1')
        self.give_back(unit.picking_id)
        lot = unit.lot_id
        order = self.env['sale.order'].create({'partner_id': self.other.id, 'order_line': [(0, 0, {'product_id': self.device.id, 'product_uom_qty': 1})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.move_line_ids.lot_id = lot
        order.picking_ids.move_ids.picked = True
        order.picking_ids.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual(self.Unit.search([('serial', '=', 'SN-1')]).partner_id, self.other)

    def test_hand_added_unit(self):
        """Alat yang dibeli di tempat lain tetap bisa didaftarkan."""
        unit = self.Unit.with_user(self.sales).create({'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'LUAR-1', 'last_calibrated': self.today - relativedelta(months=11)})
        self.assertEqual(unit.due_date, unit.last_calibrated + relativedelta(months=12))

    def test_who_sees_and_changes(self):
        unit = self.sold(serial='SN-1')
        self.assertEqual(self.Unit.with_user(self.sales).search([]), unit)
        self.assertFalse(self.Unit.with_user(self.mate).search([]), 'bukan pelanggannya')
        self.assertEqual(self.Unit.with_user(self.boss).search([]), unit)
        self.assertEqual(self.Unit.with_user(self.agent).search([]), unit)
        with self.assertRaises(AccessError):
            unit.with_user(self.mate).own_months = 1
        with self.assertRaises(AccessError):
            self.policy.with_user(self.sales).ahead_days = 5
        self.customer.user_id = self.mate
        self.assertEqual(self.Unit.with_user(self.mate).search([]), unit, 'ikut penanggung jawab pelanggan')

    def test_manager_sets_categories_but_not_their_names(self):
        categ = self.categ.with_user(self.boss)
        categ.recal_months = 18
        self.assertEqual(self.device.product_tmpl_id.recal_effective, 18)
        with self.assertRaises(AccessError):
            categ.name = 'Nama Lain'

    def test_batch_numbers_are_not_serials(self):
        """Satu nomor lot dipakai banyak alat, jadi tidak dianggap nomor seri dan pelanggan kedua tetap tercatat."""
        product = self.env['product.product'].create({'name': 'Termometer Lot', 'type': 'consu', 'is_storable': True, 'tracking': 'lot', 'categ_id': self.categ.id})
        first = self.sold(product, serial='LOT-A', qty=2)
        lot = first.lot_id
        order = self.env['sale.order'].create({'partner_id': self.other.id, 'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 3})]})
        self.env['stock.quant']._update_available_quantity(product, first.picking_id.location_id, 3, lot_id=lot)
        order.with_context(skip_duplicate_check=True).action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.picked = True
        order.picking_ids.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.env.company)
        self.assertEqual(sorted((u.partner_id.name, u.qty, u.serial) for u in self.Unit.search([('product_id', '=', product.id)])), [('CV Lembah Sagu', 3, False), ('PT Batu Rijang', 2, False)])

    def test_unit_typed_before_the_delivery_is_completed_not_doubled(self):
        typed = self.Unit.create({'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'sn-1'})
        self.sold(serial='SN-1')
        self.assertEqual(self.Unit.search([('product_id', '=', self.device.id)]), typed)
        self.assertTrue(typed.delivered_on)

    def test_documents_open_for_people_without_access_to_units(self):
        unit = self.sold(serial='SN-1')
        order = self.env['sale.order'].browse(unit.action_quote()['res_id'])
        clerk = new_test_user(self.env, 'staf_faktur', 'base.group_user,account.group_account_invoice')
        keeper = new_test_user(self.env, 'staf_gudang', 'base.group_user,stock.group_stock_user')
        self.assertEqual(order.with_user(clerk).recal_unit_count, 1)
        self.assertEqual(self.customer.with_user(clerk).recal_unit_count, 0)
        self.assertTrue(unit.picking_id.with_user(keeper).recal_possible)
        self.assertEqual(self.customer.with_user(self.sales).recal_unit_count, 1)

    def test_contact_person_counts_for_the_company(self):
        person = self.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Rina', 'parent_id': self.customer.id})
        unit = self.sold(serial='SN-1', partner=person)
        self.assertEqual((unit.partner_id, unit.contact_id), (self.customer, person))
        self.assertEqual(self.env['sale.order'].browse(unit.action_quote()['res_id']).partner_id, person, 'ditawarkan ke orang yang memesan')

    def test_only_categories_with_goods_are_offered_for_setup(self):
        empty = self.env['product.category'].create({'name': 'Kategori Kosong Uji'})
        service = self.env['product.category'].create({'name': 'Kategori Jasa Uji'})
        self.service.categ_id = service
        action = self.policy.with_user(self.boss).action_open_categories()
        shown = self.env['product.category'].search(action['domain'])
        self.assertIn(self.categ, shown)
        self.assertIn(self.root_categ, shown, 'induknya ikut, karena jaraknya cukup diisi di sana')
        self.assertFalse(shown & (empty | service))
        self.assertEqual(self.policy.display_name, 'Kalibrasi Ulang')

    def test_splitting_a_row_tells_the_user(self):
        """Baris barunya baru tampil setelah daftar dimuat ulang, jadi orangnya diberi tahu."""
        unit, other = self.sold(self.bulk, qty=4), self.sold(serial='SN-9')
        with patch.object(type(self.env['res.users']), '_bus_send', autospec=True) as sent:
            other.with_user(self.sales).serial = 'SN-10'
            self.assertFalse(sent.called, 'tanpa pemecahan tidak perlu pemberitahuan')
            unit.with_user(self.sales).serial = 'A1, A2'
        self.assertEqual(sent.call_count, 1)
        self.assertEqual(sent.call_args.args[1], 'simple_notification')
        self.assertIn('4 alat', sent.call_args.args[2]['message'])
