from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestWarranty(AssetCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        cls.sales = new_test_user(cls.env, 'garansi_sales', 'sales_team.group_sale_salesman,base.group_partner_manager', name='Sales Garansi')
        cls.chief = new_test_user(cls.env, 'garansi_manajer', 'clickerp_helpdesk.group_helpdesk_manager,stock.group_stock_user', name='Manajer Layanan')
        cls.customer.user_id = cls.sales
        cls.policy = cls.env['clickerp.warranty.policy']._for(cls.company)
        cls.service = cls.env['product.product'].create({'name': 'Perpanjangan Garansi', 'type': 'service', 'list_price': 500000, 'invoice_policy': 'order', 'taxes_id': [(5,)]})
        cls.policy.write({'extension_product_id': cls.service.id, 'track': 'all', 'remind_min': 0})
        cls.Unit = cls.env['clickerp.customer.unit']

    def day(self, months, days=0):
        moment = self.today - relativedelta(months=months) + timedelta(days=days)
        return datetime(moment.year, moment.month, moment.day, 3)

    def card(self, serial='KG-1', months=6, days=0, product=None, partner=None, **vals):
        _order, picking = self.deliver(partner or self.customer, product or self.device, serial if (product or self.device) == self.device else None, date=self.day(months, days), **vals)
        self.Unit._sync_deliveries(self.company)
        return self.Unit.search([('picking_id', '=', picking.id)]), picking

    # ------------------------------------------------------------------ pencatatan
    def test_every_warranted_delivery_is_listed(self):
        unit, _picking = self.card()
        start = self.today - relativedelta(months=6)
        self.assertEqual((unit.warranty_start, unit.warranty_months, unit.warranty_end, unit.warranty_state), (start, 12, start + relativedelta(months=12), 'valid'))
        self.assertIn('12 bulan', unit.warranty_source)
        plain, _picking = self.card(product=self.plain, qty=5)
        self.assertEqual((plain.qty, plain.warranty_months), (5, 12))
        none, _picking = self.card(product=self.plain, warranty=False)
        self.assertFalse(none, 'tanpa masa garansi tidak didaftarkan')
        self.Unit._sync_deliveries(self.company)
        self.assertEqual(self.Unit.search_count([('picking_id', '=', unit.picking_id.id)]), 1)

    def test_off_and_serial_only(self):
        self.policy.track = 'serial'
        self.assertFalse(self.card(product=self.plain)[0])
        self.assertTrue(self.card('KG-S')[0])
        self.policy.track = 'off'
        self.assertFalse(self.card('KG-O')[0])

    def test_state_search_matches_the_badge(self):
        units = self.card('KG-V')[0] | self.card('KG-W', 12, 10)[0] | self.card('KG-X', 20)[0]
        self.assertEqual(units.mapped('warranty_state'), ['valid', 'soon', 'expired'])
        for state in ('valid', 'soon', 'expired'):
            self.assertEqual(self.Unit.search([('id', 'in', units.ids), ('warranty_state', 'in', [state])]).mapped('warranty_state'), [state])
        self.assertFalse(self.Unit.search([('id', 'in', units.ids), ('warranty_state', 'not in', ['valid', 'soon', 'expired'])]))

    def test_only_managers_correct_it(self):
        unit, _picking = self.card()
        with self.assertRaises(AccessError):
            unit.with_user(self.agent).warranty_months = 60
        unit.with_user(self.agent).write({'serial': 'KG-1'})
        unit.with_user(self.chief).warranty_months = 24
        self.assertIn('Manajer Layanan', unit.warranty_source)
        self.Unit._sync_deliveries(self.company)
        self.assertEqual(unit.warranty_months, 24, 'koreksi orang tidak ditimpa')

    # ------------------------------------------------------------------ perpanjangan
    def test_sold_extension_moves_the_end(self):
        unit, _picking = self.card(months=12, days=10)
        end = unit.warranty_end
        order = self.env['sale.order'].browse(unit.with_user(self.sales).action_offer_extension()['res_id'])
        self.assertEqual((order.partner_id, order.order_line.product_id, unit.extension_open, unit.warranty_end), (self.customer, self.service, True, end))
        self.assertIn('KG-1', order.order_line.name)
        with self.assertRaises(UserError):
            unit.with_user(self.sales).action_offer_extension()
        order.sudo().with_context(skip_duplicate_check=True).action_confirm()
        self.assertEqual((unit.warranty_end, unit.extension_open), (end + relativedelta(months=12), False))
        ticket = self.ticket(serial='KG-1')
        self.assertEqual((ticket.unit_id, ticket.warranty_end), (unit, unit.warranty_end))
        self.assertIn('Diperpanjang', ticket.warranty_note)
        order.sudo()._action_cancel()
        self.assertEqual(unit.warranty_end, end)

    def test_fewer_extensions_than_tools(self):
        unit = self.card('KG-A', 12, 5)[0]
        self.card('KG-B', 12, 6)
        order = self.env['sale.order'].browse(unit.with_user(self.sales).action_offer_extension()['res_id']).sudo()
        self.assertEqual(order.order_line.product_uom_qty, 2)
        order.order_line.product_uom_qty = 1
        with self.assertRaises(UserError):
            order.with_context(skip_duplicate_check=True).action_confirm()

    def test_expired_offer_reminds_again(self):
        unit = self.card('KG-A', 12, 5)[0]
        order = self.env['sale.order'].browse(unit.with_user(self.sales).action_offer_extension()['res_id']).sudo()
        self.assertNotIn(unit, self.Unit.search(self.Unit._ending_domain()))
        order.validity_date = self.today - timedelta(days=1)
        self.assertIn(unit, self.Unit.search(self.Unit._ending_domain()))
        self.assertNotEqual(unit.with_user(self.sales).action_offer_extension()['res_id'], order.id)

    def give(self, unit, months=12):
        return self.env['clickerp.warranty.extension'].create({'unit_id': unit.id, 'months': months, 'granted_by': self.chief.id, 'reason': 'uji'})

    def test_split_rows_keep_the_extension(self):
        unit, _picking = self.card(product=self.plain, qty=3)
        self.give(unit)
        end = unit.warranty_end
        unit.serial = 'P-1, P-2, P-3'
        units = self.Unit.search([('move_line_id', '=', unit.move_line_id.id)])
        self.assertEqual((len(units), set(units.mapped('warranty_end'))), (3, {end}))

    def test_service_return_keeps_the_extension(self):
        unit, picking = self.card('KG-SV', 6)
        self.give(unit)
        end = unit.warranty_end
        for source in (picking, None):
            source = source or back
            back = source._create_return()
            back.move_ids.product_uom_qty = 1
            back.action_confirm()
            back.action_assign()
            back.move_ids.move_line_ids.lot_id = unit.lot_id
            back.move_ids.picked = True
            back.with_context(skip_backorder=True).button_validate()
            self.Unit._sync_deliveries(self.company)
        now = self.Unit.search([('lot_id', '=', unit.lot_id.id)])
        self.assertNotEqual(now, unit)
        self.assertEqual(now.warranty_end, end)

    def test_strange_serials_do_not_stop_the_rest(self):
        self.deliver(self.customer, self.device, 'AB,1;2', date=self.day(1))
        self.deliver(self.customer, self.device, 'kembar', date=self.day(1))
        self.deliver(self.customer, self.device, 'KEMBAR', date=self.day(1))
        good, _picking = self.card('KG-BAIK')
        self.assertTrue(good)
        self.assertEqual(self.Unit.search_count([('serial', '=', 'AB,1;2')]), 1)
        self.assertEqual(self.Unit.search_count([('serial', '=ilike', 'kembar')]), 1)

    def test_sold_warranty_is_locked_after_delivery(self):
        order, _picking = self.deliver(self.customer, self.device, 'KG-K')
        with self.assertRaises(AccessError):
            order.order_line.with_user(self.sales).quote_warranty = '60 bln'

    def test_late_extension_starts_when_bought(self):
        unit, _picking = self.card(months=20)
        self.env['clickerp.warranty.extension'].create({'unit_id': unit.id, 'months': 6, 'granted_by': self.chief.id, 'reason': 'uji'})
        self.assertEqual(unit.warranty_end, self.today + relativedelta(months=6))

    def test_free_extension_needs_a_manager(self):
        unit, _picking = self.card()
        end = unit.warranty_end
        with self.assertRaises(AccessError):
            self.env['clickerp.warranty.grant'].with_user(self.agent).create({'unit_id': unit.id, 'months': 3, 'reason': 'x'})
        self.env['clickerp.warranty.grant'].with_user(self.chief).create({'unit_id': unit.id, 'months': 3, 'reason': 'Servis terlambat'}).action_confirm()
        self.assertEqual(unit.warranty_end, end + relativedelta(months=3))
        with self.assertRaises(AccessError):
            unit.extension_ids.with_user(self.chief).months = 99

    # ------------------------------------------------------------------ pengingat
    def test_reminder_once_per_customer(self):
        first, second, far = self.card('KG-A', 12, 5)[0], self.card('KG-B', 12, 6)[0], self.card('KG-C', 2)[0]
        rows = self.env['clickerp.my.work'].with_user(self.sales)._ending_warranties(set())
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.Unit.with_user(self.sales).search(self.Unit._ending_domain()) & (first | second | far), first | second)
        first.with_user(self.sales).action_skip_extension()
        self.assertNotIn(first, self.Unit.search(self.Unit._ending_domain()))
        self.policy.remind_min = 9_000_000
        self.assertFalse(self.env['clickerp.my.work'].with_user(self.sales)._ending_warranties(set()))

    # ------------------------------------------------------------------ garansi yang diketik sendiri
    def test_typed_warranty_waits_for_the_manager(self):
        self.deliver(self.customer, self.device, 'KG-T', date=self.day(20))
        ticket = self.ticket(serial='KG-T')
        self.assertEqual((ticket.warranty_state, ticket._warranty_typed()), ('expired', False))
        ticket.with_user(self.agent).warranty_months = 36
        self.assertTrue(ticket._warranty_typed())
        wizard = self.env['clickerp.repair.request'].with_user(self.agent).create({'ticket_id': ticket.id})
        self.assertTrue(wizard.decision_note)
        wizard.action_confirm()
        repair = ticket.sudo().repair_ids
        self.assertEqual((repair.under_warranty, repair.warranty_pending), (False, True))
        self.assertIn(repair.name, ' '.join(ticket.sudo().activity_ids.mapped('summary')))
        decide = self.env['clickerp.repair.warranty'].with_user(self.chief).create({'ticket_id': ticket.id, 'repair_number': repair.id, 'covered': True, 'reason': 'Ada surat garansi khusus'})
        decide.action_confirm()
        self.assertEqual((repair.under_warranty, repair.warranty_pending), (True, False))
        self.assertFalse(ticket.sudo().activity_ids.filtered(lambda a: repair.name in (a.summary or '')))

    def test_true_warranty_is_not_held_up(self):
        self.deliver(self.customer, self.device, 'KG-R', date=self.day(2))
        ticket = self.ticket(serial='KG-R')
        self.env['clickerp.repair.request'].with_user(self.agent).create({'ticket_id': ticket.id}).action_confirm()
        self.assertEqual((ticket.sudo().repair_ids.under_warranty, ticket.sudo().repair_ids.warranty_pending), (True, False))

    def test_repair_without_a_ticket(self):
        keeper = new_test_user(self.env, 'garansi_gudang', 'stock.group_stock_user', name='Gudang Garansi')
        Repair = self.env['repair.order'].with_user(keeper)
        with self.assertRaises(UserError):
            Repair.create({'product_id': self.plain.id, 'partner_id': self.customer.id, 'under_warranty': True})
        Repair.create({'product_id': self.plain.id, 'under_warranty': True})
        self.policy.repair_rule = 'free'
        Repair.create({'product_id': self.plain.id, 'partner_id': self.customer.id, 'under_warranty': True})

    # ------------------------------------------------------------------ unit pengganti
    def replaced(self, rule):
        self.policy.replace_rule = rule
        old, _picking = self.card('KG-LAMA', 10)
        ticket = self.ticket(serial='KG-LAMA')
        ticket.with_user(self.agent).action_return_case()
        case = ticket.sudo().return_case_ids
        judge = new_test_user(self.env, f'garansi_saja_{rule}', 'clickerp_helpdesk.group_helpdesk_manager', name='Manajer Tanpa Hak Gudang')
        mine = self.env['clickerp.quality.alert'].with_user(judge).browse(case.id)
        self.assertTrue(mine.can_send_replacement)
        mine.action_send_replacement()
        self.assertFalse(self.env['clickerp.quality.alert'].with_user(self.agent).browse(case.id).can_send_replacement)
        picking = case.replacement_id
        self.assertEqual(case.action_send_replacement().get('res_id', picking.id), picking.id, 'klik kedua membuka yang sama')
        lot = self.stock_in(self.device, 'KG-BARU')
        picking.action_assign()
        picking.move_ids.move_line_ids.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')
        self.Unit._sync_deliveries(self.company)
        return old, self.Unit.search([('picking_id', '=', picking.id)])

    def test_replacement_keeps_the_rest_of_the_warranty(self):
        old, new = self.replaced('rest')
        self.assertEqual((new.serial, new.replaces_id, new.warranty_end), ('KG-BARU', old, old.warranty_end))
        self.assertFalse(old.active)
        self.assertEqual(self.ticket(serial='KG-BARU').warranty_end, old.warranty_end)

    def test_replacement_with_a_new_warranty(self):
        _old, new = self.replaced('new')
        self.assertEqual((new.warranty_start, new.warranty_months), (self.today, 12))

    def test_replacing_one_of_ten(self):
        """Tanpa nomor seri: sembilan lainnya tetap di daftar, juga bila yang rusak ikut dikembalikan."""
        unit, picking = self.card(product=self.plain, qty=10)
        self.give(unit)
        end = unit.warranty_end
        case = self.env['clickerp.quality.alert'].create({'title': 'Rusak satu', 'product_id': self.plain.id, 'customer_delivery_id': picking.id, 'claim_qty': 1})
        case.action_send_replacement()
        self.stock_in(self.plain, qty=5)
        out = case.replacement_id
        out.action_assign()
        out.move_ids.picked = True
        out.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.company)
        new = self.Unit.search([('picking_id', '=', out.id)])
        self.assertEqual((unit.active, unit.qty, new.qty, new.warranty_end, unit.warranty_end), (True, 9, 1, end, end))
        case.replacement_id = False
        case.claim_qty = 10
        with self.assertRaises(UserError):
            case.action_send_replacement()

    def test_typed_warranty_sends_no_free_unit(self):
        self.deliver(self.customer, self.device, 'KG-TIK', date=self.day(20))
        ticket = self.ticket(serial='KG-TIK')
        ticket.with_user(self.agent).warranty_months = 36
        ticket.with_user(self.agent).action_return_case()
        case = ticket.sudo().return_case_ids.with_user(self.agent)
        with self.assertRaises(UserError):
            type(case).action_send_replacement(case.sudo())

    def test_replacement_outside_the_warranty(self):
        self.card('KG-HABIS', 20)
        ticket = self.ticket(serial='KG-HABIS')
        ticket.with_user(self.agent).action_return_case()
        with self.assertRaises(UserError):
            ticket.sudo().return_case_ids.with_user(self.agent).sudo().action_send_replacement()

    def test_screens(self):
        unit, _picking = self.card()
        Form(unit.with_user(self.chief))
        with Form(self.policy.with_user(self.chief)) as form:
            form.ahead_days = 45
        self.assertTrue(self.env['clickerp.warranty.policy'].with_user(self.chief)._open())
        self.assertTrue(fields.Date.today())
