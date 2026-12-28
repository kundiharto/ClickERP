from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import Form, tagged

from .common import RentalCase


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestPlan(RentalCase):

    def test_01_price_and_deposit_fill_themselves(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        line = order.order_line
        self.assertEqual((len(line), line.product_uom_qty, line.price_unit), (1, 1, 500000))
        self.assertEqual((line.rental_equipment_id, line.rental_date_out, line.rental_date_back), (self.gauge, self.day(1), self.day(5)))
        self.assertIn('UJI-TB-01', line.name)
        self.assertIn('5 hari', line.name)
        self.assertIn('500.000', line.name)
        self.assertEqual(order.rental_deposit_total, 500000)

    def test_02_week_price_is_used_when_cheaper(self):
        price = lambda days: self.gauge._rental_price(self.day(1), self.day(days), self.company)      # noqa: E731
        self.assertEqual([price(6), price(7), price(9), price(13), price(14)], [600000, 600000, 800000, 1200000, 1200000])
        self.assertEqual(self.meter._rental_price(self.day(1), self.day(9), self.company), 450000)

    def test_03_days_follow_the_setting(self):
        self.rule.count_mode = 'nights'
        self.assertEqual(self.meter._rental_price(self.day(1), self.day(5), self.company), 200000)
        self.assertEqual(self.meter._rental_price(self.day(1), self.day(1), self.company), 50000)

    def test_04_return_before_departure_is_refused(self):
        with self.assertRaises(ValidationError):
            self.plan(self.order(), 5, 1).action_confirm()

    def test_05_tool_without_a_rate_is_refused(self):
        with self.assertRaises(ValidationError):
            self.meter.rental_day_price = 0

    def test_05b_typing_a_rate_marks_the_tool(self):
        tool = self.env['maintenance.equipment'].create({'name': 'Alat Baru Uji'})
        with Form(tool, 'clickerp_rental.view_equipment_list_rental') as form:
            form.rental_day_price = 75000
        self.assertTrue(tool.rental_ok)

    def test_06_deposit_never_counts_as_sales(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        self.assertEqual(order.amount_untaxed, 500000)
        self.assertNotIn('Deposit', order.order_line.mapped('product_id.name'))

    def test_07_updating_prices_keeps_the_rental_price(self):
        order = self.order()
        self.plan(order, 1, 9).action_confirm()
        order.sudo()._recompute_prices()
        self.assertEqual(order.order_line.price_unit, 800000)

    def test_08_editing_the_line_changes_dates_and_price(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        action = order.order_line.action_rental_edit()
        wizard = order.env['clickerp.rental.plan'].browse(action['res_id'])
        self.assertEqual((wizard.equipment_id, wizard.date_back), (self.gauge, self.day(5)))
        with Form(wizard) as form:
            form.date_back = self.day(2)
        wizard.action_confirm()
        self.assertEqual((len(order.order_line), order.order_line.rental_date_back, order.order_line.price_unit), (1, self.day(2), 200000))

    def test_09_calibration_ending_during_the_rental_is_shown(self):
        category = self.env['maintenance.equipment.category'].create({'name': 'Alat Standar Uji', 'needs_calibration': True})
        self.gauge.category_id = category
        self.env['maintenance.request'].create({'name': 'Kalibrasi uji', 'equipment_id': self.gauge.id, 'maintenance_type': 'preventive', 'schedule_date': f'{self.day(3)} 03:00:00'})
        self.assertIn('kalibrasi', self.plan(self.order(), 1, 5).calibration_text)
        self.assertFalse(self.plan(self.order(), 1, 2).calibration_text)

    def test_09b_button_under_the_lines_opens_the_window(self):
        """Dipanggil seperti dari layar: daftar barisnya kosong, pesanannya di konteks."""
        order = self.order()
        action = call_kw(order.order_line.with_context(order_id=order.id), 'action_rental_add', [[]], {'context': {'order_id': order.id}})
        self.assertEqual((action['res_model'], action['context']['default_order_id']), ('clickerp.rental.plan', order.id))

    def test_10_duplicated_order_keeps_the_dates(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        self.assertEqual(order.copy().order_line.rental_date_back, self.day(5))


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestClash(RentalCase):

    def test_01_confirming_reserves_the_tool(self):
        rental = self.book(1, 5)
        self.assertEqual((rental.state, rental.equipment_id, rental.date_out, rental.date_back, rental.partner_id), ('reserved', self.gauge, self.day(1), self.day(5), self.partner))
        self.assertEqual((rental.deposit, rental.user_id), (500000, self.sales))

    def test_02_second_order_on_the_same_day_is_refused(self):
        self.book(1, 5)
        order = self.order(self.other)
        self.plan(order, 5, 8).action_confirm()
        with self.assertRaises(UserError):
            order.sudo().action_confirm()
        self.assertFalse(order.rental_ids)

    def test_03_the_clash_and_next_free_date_are_shown_early(self):
        self.book(1, 5)
        self.book(7, 9)
        wizard = self.plan(self.order(self.other), 3, 5)
        self.assertTrue(wizard.clash_text)
        self.assertEqual(wizard.free_date, self.day(10))      # tiga hari tidak muat di tanggal 6
        self.assertEqual(self.plan(self.order(), 3, 3).free_date, self.day(6))
        self.assertFalse(self.plan(self.order(), 10, 12).clash_text)

    def test_04_two_lines_of_one_order_also_clash(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        self.plan(order, 4, 6).action_confirm()
        with self.assertRaises(UserError):
            order.sudo().action_confirm()

    def test_05_gap_between_rentals_is_kept(self):
        self.rule.gap_days = 1
        self.book(1, 5)
        self.assertTrue(self.plan(self.order(), 6, 7).clash_text)
        self.assertFalse(self.plan(self.order(), 7, 8).clash_text)

    def test_06_tool_not_returned_yet_stays_taken(self):
        rental = self.book(0, 1)
        self.step(rental, 'out')
        self.move_dates(rental, -5, -2)
        self.assertTrue(self.plan(self.order(), 0, 2).clash_text)

    def test_07_other_tool_is_free(self):
        self.book(1, 5)
        self.assertEqual(self.book(1, 5, self.meter).state, 'reserved')

    def test_08_cancelled_order_frees_the_dates(self):
        rental = self.book(1, 5)
        rental.order_id.sudo()._action_cancel()
        self.assertEqual(rental.state, 'cancelled')
        self.assertEqual(self.book(1, 5).state, 'reserved')

    def test_09_order_with_the_tool_outside_cannot_be_cancelled(self):
        rental = self.book(0, 5)
        self.step(rental, 'out')
        with self.assertRaises(UserError):
            rental.order_id.sudo()._action_cancel()

    def test_10_rental_added_to_a_confirmed_order_is_reserved(self):
        rental = self.book(1, 5)
        order = rental.order_id.with_user(self.sales)
        self.plan(order, 1, 5, self.meter).action_confirm()
        self.assertEqual(order.rental_ids.equipment_id, self.gauge | self.meter)
        with self.assertRaises(UserError):
            self.plan(order, 2, 3, self.meter).action_confirm()

    def test_11_dates_of_a_confirmed_line_are_locked(self):
        rental = self.book(1, 5)
        with self.assertRaises(UserError):
            rental.order_line_id.with_user(self.sales).write({'rental_date_back': self.day(9)})

    def test_13_one_rental_is_cancelled_without_the_order(self):
        rental = self.book(1, 5)
        with self.assertRaises(AccessError):
            rental.with_user(self.keeper).action_cancel_rental()
        rental.with_user(self.sales).action_cancel_rental()
        self.assertEqual((rental.state, rental.order_line_id.product_uom_qty, rental.order_id.state), ('cancelled', 0, 'sale'))

    def test_14_one_line_is_one_tool(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        with self.assertRaises(ValidationError):
            order.order_line.product_uom_qty = 2

    def test_12_scrapped_or_untagged_tool_is_refused(self):
        order = self.order()
        self.plan(order, 1, 5).action_confirm()
        self.gauge.rental_ok = False
        with self.assertRaises(UserError):
            order.sudo().action_confirm()


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestHandover(RentalCase):

    def test_01_out_and_back_with_photo_and_note(self):
        rental = self.book(0, 2)
        self.step(rental, 'out')
        self.assertEqual((rental.state, rental.out_by_id, rental.out_note, len(rental.out_photo_ids)), ('out', self.keeper, 'Lengkap dengan tasnya', 1))
        self.assertEqual((rental.out_photo_ids.res_model, rental.out_photo_ids.res_id), ('clickerp.rental', rental.id))
        self.step(rental, 'back')
        self.assertEqual((rental.state, rental.back_by_id, rental.back_day, len(rental.back_photo_ids)), ('returned', self.keeper, self.today, 1))
        self.assertEqual((rental.late_days, rental.late_state), (0, False))

    def test_02_photo_follows_the_setting(self):
        rental = self.book(0, 2)
        with self.assertRaises(UserError):
            self.step(rental, 'out', photo=False)
        self.rule.photo_required = False
        self.step(rental, 'out', photo=False)
        self.assertEqual(rental.state, 'out')

    def test_03_sales_does_not_hand_over(self):
        with self.assertRaises(AccessError):
            self.step(self.book(0, 2), 'out', user=self.sales)

    def test_04_state_is_not_written_by_hand(self):
        rental = self.book(0, 2)
        for user in (self.sales, self.keeper, self.finance):
            with self.assertRaises(AccessError):
                rental.with_user(user).write({'state': 'returned'})

    def test_05_damage_needs_a_note_and_reaches_sales(self):
        rental = self.book(0, 2)
        self.step(rental, 'out')
        with self.assertRaises(UserError):
            self.step(rental, 'back', damaged=True, note=False)
        self.step(rental, 'back', damaged=True, note='Layarnya retak')
        self.assertTrue(rental.damaged)
        self.assertIn('Layarnya retak', rental.activity_ids.filtered(lambda a: a.user_id == self.sales).mapped('note')[0])

    def test_06_deposit_hold_follows_the_setting(self):
        self.rule.deposit_hold = True
        with self.assertRaises(UserError):
            self.step(self.book(0, 2), 'out')
        self.assertEqual(self.step(self.book(0, 2, self.meter), 'out')['type'], 'ir.actions.act_window_close')      # tanpa deposit tidak ditahan

    def test_07_the_same_step_is_not_done_twice(self):
        rental = self.book(0, 2)
        self.step(rental, 'out')
        with self.assertRaises(UserError):
            self.step(rental, 'out')

    def test_08_early_handover_that_clashes_is_refused(self):
        self.step(self.book(0, 2), 'out')
        later = self.book(4, 6)
        with self.assertRaises(UserError):
            self.step(later, 'out')


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestLate(RentalCase):

    def late(self, days, tool=None):
        rental = self.book(0, 2, tool)
        self.step(rental, 'out')
        self.move_dates(rental, -days - 2, -days)
        return rental

    def test_01_extra_days_are_proposed_and_billed_by_sales(self):
        rental = self.late(3)
        self.step(rental, 'back')
        self.assertEqual((rental.late_days, rental.late_fee, rental.late_state), (3, 300000, 'ask'))
        self.assertEqual(len(rental.order_id.order_line), 1)      # belum ditagih sebelum sales memutuskan
        rental.with_user(self.sales).action_bill_late()
        self.assertEqual((rental.late_state, rental.late_line_id.price_unit, rental.order_id.order_line.mapped('price_unit')), ('billed', 300000, [300000, 300000]))
        self.assertFalse(rental.late_line_id.rental_equipment_id)
        self.assertFalse(rental.activity_ids)

    def test_02_waiving_needs_a_reason(self):
        rental = self.late(1)
        self.step(rental, 'back')
        mine = rental.with_user(self.sales)
        wizard = mine.env['clickerp.rental.step'].browse(mine.action_waive_late()['res_id'])
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.note = 'Hujan, kurir tidak bisa jalan'
        wizard.action_confirm()
        self.assertEqual((rental.late_state, rental.late_note, len(rental.order_id.order_line)), ('waived', 'Hujan, kurir tidak bisa jalan', 1))

    def test_03_grace_and_percentage_follow_the_setting(self):
        self.rule.write({'late_grace': 1, 'late_percent': 150})
        rental = self.late(3)
        self.step(rental, 'back')
        self.assertEqual((rental.late_days, rental.late_fee), (2, 300000))
        self.rule.late_percent = 0
        free = self.late(3, self.meter)
        self.step(free, 'back')
        self.assertFalse(free.late_state)

    def test_04_reminder_comes_the_day_before_and_every_late_day(self):
        soon, far = self.book(0, 1), self.book(0, 5, self.meter)
        self.step(soon, 'out')
        self.step(far, 'out')
        self.env['clickerp.rental']._cron_remind()
        self.assertEqual((soon.activity_ids.user_id, soon.activity_ids.date_deadline), (self.sales, self.day(1)))
        self.assertFalse(far.activity_ids)
        self.move_dates(soon, -5, -2)
        self.env['clickerp.rental']._cron_remind()
        self.env['clickerp.rental']._cron_remind()
        self.assertEqual((len(soon.activity_ids), soon.activity_ids.date_deadline), (1, self.today))
        self.assertIn('2 hari', soon.activity_ids.summary)
        self.step(soon, 'back')
        self.assertFalse(soon.activity_ids.filtered(lambda a: 'belum kembali' in a.summary))

    def test_05_extension_charges_the_difference_and_moves_the_date(self):
        rental = self.book(0, 4)
        self.step(rental, 'out')
        mine = rental.with_user(self.sales)
        wizard = mine.env['clickerp.rental.extend'].browse(mine.action_extend()['res_id'])
        wizard.date_back = self.day(6)
        self.assertEqual(wizard.price, 100000)      # lima hari 500.000 menjadi satu minggu 600.000
        wizard.action_confirm()
        self.assertEqual((rental.date_back, rental.order_line_id.rental_date_back), (self.day(6), self.day(6)))
        self.assertEqual(rental.order_id.order_line.mapped('price_unit'), [500000, 100000])

    def test_06_extension_into_another_rental_is_refused(self):
        rental = self.book(0, 4)
        self.book(6, 8)
        mine = rental.with_user(self.sales)
        wizard = mine.env['clickerp.rental.extend'].browse(mine.action_extend()['res_id'])
        wizard.date_back = self.day(6)
        with self.assertRaises(UserError):
            wizard.action_confirm()

    def test_07_only_the_owner_or_manager_decides(self):
        rental = self.late(1)
        self.step(rental, 'back')
        with self.assertRaises(AccessError):
            rental.with_user(self.keeper).action_bill_late()


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestDeposit(RentalCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.held = cls.env['account.account'].create({'code': '998811', 'name': 'Titipan Sewa Uji', 'account_type': 'liability_payable', 'reconcile': True, 'non_trade': True})
        cls.company.money_deposit_account_id = cls.held
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)

    def receive(self, rental, user=None):
        rental = rental.with_user(user or self.finance)
        wizard = rental.env['clickerp.rental.deposit'].browse(rental.action_receive_deposit()['res_id'])
        self.assertEqual(wizard.amount, rental.deposit)
        wizard.journal_id = self.bank
        return wizard.action_confirm()

    def test_01_receiving_books_a_debt_not_income(self):
        rental = self.book(0, 2)
        self.assertEqual(rental.deposit_state, 'waiting')
        self.receive(rental)
        line = rental.deposit_payment_id.move_id.line_ids.filtered(lambda aml: aml.account_id == self.held)
        self.assertEqual((line.balance, line.partner_id), (-500000, self.partner))
        self.assertFalse(rental.deposit_payment_id.move_id.line_ids.filtered(lambda aml: aml.account_id.internal_group == 'income'))
        self.assertEqual(rental.deposit_state, 'held')

    def test_02_deposit_must_go_back_after_the_return(self):
        rental = self.book(0, 2)
        self.receive(rental)
        self.step(rental, 'out')
        self.step(rental, 'back')
        self.assertEqual(rental.deposit_state, 'due')
        with self.assertRaisesRegex(UserError, 'mutasi bank'):      # belum terbukti di bank, jadi belum bisa diajukan
            rental.with_user(self.finance).action_return_deposit()

    def test_03_missing_account_says_where_to_fill_it(self):
        rental = self.book(0, 2)
        self.company.money_deposit_account_id = False
        with self.assertRaisesRegex(UserError, 'Akun titipan'):
            rental.with_user(self.finance).action_receive_deposit()

    def test_04_only_finance_records_money(self):
        with self.assertRaises(AccessError):
            self.receive(self.book(0, 2), user=self.sales)

    def test_05_deposit_is_received_once(self):
        rental = self.book(0, 2)
        self.receive(rental)
        with self.assertRaises(UserError):
            rental.with_user(self.finance).action_receive_deposit()

    def test_06_cancelled_rental_also_gives_it_back(self):
        rental = self.book(0, 2)
        self.receive(rental)
        rental.order_id.sudo()._action_cancel()
        self.assertEqual(rental.deposit_state, 'due')

    def test_07_deposit_proven_at_the_bank_can_be_refunded(self):
        rental = self.book(0, 2)
        self.receive(rental)
        payment = rental.deposit_payment_id
        line = self.env['account.bank.statement.line'].create({'journal_id': self.bank.id, 'date': self.today, 'payment_ref': 'DEPOSIT', 'amount': 500000})
        _liquidity, suspense, _other = line._seek_for_lines()
        waiting = payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.outstanding_account_id)
        self.assertTrue(waiting)
        suspense.account_id = waiting.account_id
        (suspense | waiting).reconcile()
        self.step(rental, 'out')
        self.step(rental, 'back')
        action = rental.with_user(self.finance).action_return_deposit()
        self.assertEqual(action['res_model'], 'clickerp.refund.new')
        wizard = self.env['clickerp.refund.new'].with_user(self.finance).with_context(action['context']).create({})
        self.assertIn(payment.move_id, wizard.source_ids)
        self.assertEqual((wizard.partner_id, wizard.source_move_id, wizard.kind, wizard.type_id.source), (self.partner, payment.move_id, 'deposit', 'deposit'))

    def test_08_cash_deposit_goes_back_as_a_cash_payment(self):
        self.bank = self.env['account.journal'].create({'name': 'Kas Sewa Uji', 'type': 'cash', 'code': 'KSU'})
        rental = self.book(0, 2)
        self.receive(rental)
        self.step(rental, 'out')
        self.step(rental, 'back')
        action = rental.with_user(self.finance).action_return_deposit()
        out = self.env['account.payment'].browse(action['res_id'])
        self.assertEqual((out.state, out.payment_type, out.amount, out.journal_id, out.destination_account_id), ('draft', 'outbound', 500000, self.bank, self.held))
        self.assertEqual(rental.with_user(self.finance).action_return_deposit()['res_id'], out.id)      # tidak dibuat dua kali
        out.action_post()
        self.assertEqual(rental.deposit_state, 'done')


@tagged('post_install', '-at_install', 'clickerp_rental')
class TestAccess(RentalCase):

    def test_01_warehouse_sees_the_schedule_without_prices(self):
        rental = self.book(0, 2).with_user(self.keeper)
        self.assertEqual(rental.partner_id.display_name, 'PT Penyewa Uji')
        self.assertFalse(set(rental.fields_get()) & {'price', 'deposit', 'late_fee'})

    def test_02_sales_manager_sets_rates_but_not_the_tool(self):
        boss = self.env['res.users'].create({'name': 'Manajer Sewa Uji', 'login': 'sewa_manajer', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('sales_team.group_sale_manager').id])]})
        self.gauge.with_user(boss).rental_day_price = 125000
        self.assertEqual(self.gauge.rental_day_price, 125000)
        with self.assertRaises(AccessError):
            self.gauge.with_user(boss).name = 'Ganti Nama'
        with self.assertRaises(AccessError):
            self.gauge.with_user(self.sales).rental_day_price = 1

    def test_03_other_company_schedule_is_hidden(self):
        rental = self.book(0, 2)
        far = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        self.sales.write({'company_ids': [(4, far.id)]})
        found = self.env['clickerp.rental'].with_user(self.sales).with_context(allowed_company_ids=far.ids).search([('id', '=', rental.id)])
        self.assertFalse(found)

    def test_04_rule_is_only_for_managers(self):
        with self.assertRaises(AccessError):
            self.rule.with_user(self.sales).late_percent = 0

    def test_05_equipment_shows_its_rentals(self):
        self.book(1, 5)
        self.assertEqual((self.gauge.rental_count, self.gauge.with_user(self.sales).action_open_rentals()['res_model']), (1, 'clickerp.rental'))
