"""Temuan peninjauan: tiap tes di sini gagal sebelum perbaikannya."""
from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, HttpCase, new_test_user, tagged

from .common import WarrantyCommon

T, COST_VIEW = 'clickerp.helpdesk.ticket', 'clickerp.warranty.cost'


class ReviewCommon(WarrantyCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.viewer = new_test_user(cls.env, 'tinjau_biaya', 'purchase.group_purchase_user,clickerp_pi_core.group_pi_cost', name='Staf Pembelian')
        cls.vendor = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Pemasok Tinjauan', 'is_company': True})
        cls.device.standard_price, cls.plain.standard_price = 700_000, 50_000
        cls.batch = cls.env['product.product'].create({'name': 'Larutan Uji', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})

    def row(self, ticket):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env[COST_VIEW].with_user(self.viewer).search([('kind', '=', 'claim'), ('source', '=', 'ticket'), ('source_id', '=', ticket.id)])

    def expense(self, ticket, amount=100_000):
        return self.env['clickerp.warranty.expense'].with_user(self.viewer).create({'ticket_id': ticket.id, 'note': 'Bengkel luar', 'amount': amount})

    def replaced(self, unit, serial, **vals):
        """Unit pengganti sampai terkirim. Yang tanpa nomor seri memakai `delivery_line_id`."""
        ticket = self.ticket(serial=serial, **vals)
        ticket.with_user(self.agent).action_return_case()
        case = ticket.sudo().return_case_ids
        case.with_user(self.chief).action_send_replacement()
        picking = case.replacement_id
        lot = self.stock_in(unit.product_id, f'{serial}-B' if serial else None, qty=1)
        picking.action_assign()
        if lot:
            picking.move_ids.move_line_ids.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.company)
        return ticket, case, picking


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestReviewClaims(ReviewCommon):

    def claims(self, unit, count, **vals):
        tickets = self.Ticket
        for _i in range(count):
            ticket = self.ticket(delivery_line_id=unit.sudo().move_line_id.id, **vals)
            self.ask_repair(ticket)
            tickets |= ticket
        return tickets

    # ---------------------------------------------------------------- 2
    def test_many_pieces_are_not_one_broken_tool(self):
        unit = self.card(product=self.plain, qty=10)
        tickets = self.claims(unit, 2)
        self.assertEqual(tickets.unit_id, unit)
        self.assertFalse(unit.repeat_failure, 'dua dari sepuluh barang yang rusak bukan kerusakan berulang')
        self.assertFalse(self.claims(unit, 1).repeat_failure)
        self.assertFalse(self.Unit.search([('repeat_failure', '=', True), ('id', '=', unit.id)]))
        single = self.card(product=self.plain, qty=1)
        self.claims(single, 2)
        self.assertTrue(single.repeat_failure)

    def test_one_batch_at_two_customers(self):
        lot = self.env['stock.lot'].create({'name': 'LOT-2026', 'product_id': self.batch.id})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        cards = self.Unit
        for partner in (self.customer, self.other):
            self.env['stock.quant']._update_available_quantity(self.batch, warehouse.lot_stock_id, 1, lot_id=lot)
            order = self.env['sale.order'].create({'partner_id': partner.id, 'order_line': [Command.create({'product_id': self.batch.id, 'product_uom_qty': 1, 'price_unit': 1, 'quote_warranty': '12 bln'})]})
            order.with_context(skip_duplicate_check=True).action_confirm()
            order.picking_ids.action_assign()
            order.picking_ids.move_ids.move_line_ids.lot_id = lot
            order.picking_ids.move_ids.picked = True
            order.picking_ids.with_context(skip_backorder=True).button_validate()
            self.Unit._sync_deliveries(self.company)
            cards |= self.Unit.search([('picking_id', '=', order.picking_ids.id)])
        mine, theirs = cards
        for partner in (self.customer, self.customer):
            self.env['repair.order'].create({'product_id': self.batch.id, 'lot_id': lot.id, 'partner_id': partner.id, 'under_warranty': True})
        self.assertFalse(theirs.repeat_failure, 'lot yang sama di pelanggan lain')
        self.assertEqual(theirs.with_user(self.chief).repair_count, 0)
        self.assertTrue(mine.repeat_failure)
        first = self.ticket(serial='LOT-2026', product_id=self.batch.id, partner_id=self.customer.id)
        self.assertEqual((first.unit_id, first.asset_warning), (mine, False), 'pengiriman ke pelanggan tiketnya, bukan yang paling baru')
        self.assertFalse(self.ticket(serial='LOT-2026').partner_id, 'pelanggannya tidak ditebak')
        self.assertFalse(self.ticket(serial='LOT-2026', product_id=self.batch.id, partner_id=self.other.id).history_note)

    # ---------------------------------------------------------------- 3
    def test_expense_never_disappears(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        repair = self.ask_repair(ticket)
        self.expense(ticket)
        self.refuse(ticket)
        self.assertEqual((self.row(ticket).other_cost, self.row(ticket).net_cost), (100_000, 100_000), 'garansinya ditolak, ongkosnya tetap keluar')
        repair.action_repair_cancel()
        self.assertEqual(self.row(ticket).net_cost, 100_000)
        self.assertEqual((self.row(ticket).product_id, self.row(ticket).partner_id), (self.device, self.customer))

    def test_claim_done_by_an_outside_workshop(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        self.assertFalse(self.row(ticket))
        both = new_test_user(self.env, 'tinjau_dua_hak', 'clickerp_helpdesk.group_helpdesk_manager,clickerp_pi_core.group_pi_cost')
        action = ticket.with_user(both).action_add_warranty_expense()
        with Form(self.env[action['res_model']].with_user(both).with_context(**action['context'])) as form:
            form.note, form.amount = 'Servis pabrik', 300_000
        self.assertEqual((self.row(ticket).net_cost, self.row(ticket).cost_status), (300_000, 'known'))
        self.assertEqual(ticket.claim_result, 'accepted')
        self.assertEqual(ticket.with_user(self.agent).own_expense_ids, self.env['clickerp.warranty.expense'], 'ongkos orang lain tidak tampil')

    def test_agent_records_the_costs_they_paid(self):
        """Yang membayar ongkos kirimnya mencatatnya sendiri, tanpa melihat harga pokok atau ongkos orang lain."""
        self.card()
        ticket = self.ticket(serial='KL-1')
        theirs = self.expense(ticket)
        mine = ticket.with_user(self.agent)
        self.assertTrue(mine.can_add_expense)
        action = mine.action_add_warranty_expense()
        with Form(self.env[action['res_model']].with_user(self.agent).with_context(**action['context'])) as form:
            form.note, form.amount = 'Ongkos kirim', 75_000
        own = mine.own_expense_ids
        self.assertEqual(own.mapped('amount'), [75_000])
        self.assertEqual(self.env['clickerp.warranty.expense'].with_user(self.agent).search([('ticket_id', '=', ticket.id)]), own)
        own.amount = 80_000
        self.assertEqual(self.row(ticket).other_cost, 180_000)
        for change in (lambda: own.write({'ticket_id': self.ticket(serial='KL-1').id}), lambda: theirs.with_user(self.agent).read(['amount']), lambda: theirs.with_user(self.agent).write({'amount': 1}), lambda: own.unlink(),
                       lambda: self.env[COST_VIEW].with_user(self.agent).search([])):
            with self.assertRaises(AccessError):
                change()
        self.assertFalse(ticket.with_user(self.chief).own_expense_ids, 'manajer tanpa hak harga pokok juga hanya melihat miliknya')

    def test_agent_costs_can_be_switched_off(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        self.policy.agent_expense = False
        self.assertFalse(ticket.with_user(self.agent).can_add_expense)
        with self.assertRaisesRegex(UserError, 'Aturan Garansi'):
            self.env['clickerp.warranty.expense'].with_user(self.agent).create({'ticket_id': ticket.id, 'note': 'x', 'amount': 1})
        self.assertTrue(self.expense(ticket), 'yang berhak melihat harga pokok tidak terpengaruh')

    def test_agent_costs_do_not_decide_the_warranty(self):
        """Ongkos di tiket tanpa perbaikan membuat klaimnya tercatat ditanggung. Jadi agen hanya mencatatnya bila garansinya memang berlaku."""
        Expense = self.env['clickerp.warranty.expense'].with_user(self.agent)
        self.card('KL-9', months=20)
        expired = self.ticket(serial='KL-9')
        self.assertEqual(expired.warranty_state, 'expired')
        typed = self.ticket(product_id=self.plain.id, partner_id=self.customer.id, delivered_on=self.today, warranty_months=12)
        self.assertEqual(typed.warranty_state, 'valid')
        for ticket in (expired, typed):
            self.assertFalse(ticket.with_user(self.agent).can_add_expense)
            with self.assertRaises(UserError):
                Expense.create({'ticket_id': ticket.id, 'note': 'x', 'amount': 1})
        self.ask_repair(typed)
        self.assertTrue(typed.with_user(self.agent).can_add_expense, 'perbaikannya sudah menunggu keputusan manajer')
        with self.assertRaises(AccessError):
            Expense.create({'repair_id': typed.sudo().repair_ids.id, 'note': 'x', 'amount': 1})

    # ---------------------------------------------------------------- 4
    def test_placeholder_numbers_do_not_connect_tickets(self):
        for serial in ('-', 'tidak tahu'):
            self.ticket(serial=serial, partner_id=self.customer.id, name='Rahasia dagang')
            for partner in (self.customer, self.other):
                self.assertFalse(self.ticket(serial=serial, partner_id=partner.id).history_note, serial)
        self.ticket(serial='SN-77', partner_id=self.customer.id)
        self.assertFalse(self.ticket(serial='SN-77', partner_id=self.other.id).history_note, 'nomor yang tidak dikenal, pelanggan lain')
        self.assertTrue(self.ticket(serial='SN-77', partner_id=self.customer.id).history_note)

    # ---------------------------------------------------------------- 5
    def test_card_and_ticket_agree(self):
        unit = self.card()
        first = self.aged(self.ticket(serial='KL-1'), 60)
        self.ask_repair(first)
        self.env['repair.order'].create({'product_id': self.device.id, 'lot_id': unit.lot_id.id, 'partner_id': self.customer.id, 'under_warranty': True})
        asked = self.ticket(serial='KL-1', name='Hanya bertanya')
        asked.action_close()
        self.assertIn('2 klaim', unit.repeat_note)
        self.assertNotIn('ke-3', asked.history_note, 'yang ditutup tanpa klaim tidak menghitung dirinya')
        last = self.ticket(serial='KL-1')
        self.ask_repair(last)
        self.assertTrue(last.repeat_failure)
        self.env.invalidate_all()
        self.assertIn('ke-3', last.history_note, 'perbaikan tanpa tiket ikut dihitung, seperti di kartunya')
        self.assertIn('3 klaim', unit.repeat_note)

    # ---------------------------------------------------------------- 6 dan 7
    def credit(self, qty, price=500_000):
        move = self.env['account.move'].create({'move_type': 'in_refund', 'partner_id': self.vendor.id, 'invoice_date': self.today, 'ref': f'NK-T-{qty}',
                                                'invoice_line_ids': [Command.create({'product_id': self.device.id, 'quantity': qty, 'price_unit': price, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def test_vendor_credit_follows_the_quantity_of_the_case(self):
        unit = self.card()
        ticket, case, _picking = self.replaced(unit, 'KL-1')
        case.sudo().vendor_refund_id = self.credit(4)
        self.assertEqual(self.row(ticket).vendor_refund, 500_000, 'empat barang di nota kredit, satu yang milik kasus ini')
        case.sudo().vendor_refund_id = self.credit(1)
        self.assertEqual(self.row(ticket).vendor_refund, 500_000)

    def test_vendor_sends_goods_instead_of_a_credit(self):
        unit = self.card()
        ticket, case, _picking = self.replaced(unit, 'KL-1')
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.device.id, 'product_qty': 1, 'price_unit': 700_000})]})
        order.button_confirm()

        def receive(picking, serial):
            picking.action_assign()
            picking.move_ids.move_line_ids.lot_id = self.env['stock.lot'].search([('name', '=', serial), ('product_id', '=', self.device.id)]) or \
                self.env['stock.lot'].create({'name': serial, 'product_id': self.device.id})
            picking.move_ids.write({'picked': True})
            picking.with_context(skip_backorder=True).button_validate()
            self.assertEqual(picking.state, 'done')
        receipt = order.picking_ids
        receive(receipt, 'KL-VEN-1')
        back = receipt._create_return()
        back.move_ids.product_uom_qty = 1
        back.action_confirm()
        receive(back, 'KL-VEN-1')
        case.sudo().write({'vendor_receipt_id': receipt.id, 'vendor_return_id': back.id, 'claim_state': 'accepted'})
        self.assertTrue(self.row(ticket).refund_waiting)
        swap = self.env['stock.picking'].browse(back.action_exchange()['res_id'])
        self.assertTrue(self.row(ticket).refund_waiting, 'barangnya belum datang')
        receive(swap, 'KL-VEN-2')
        row = self.row(ticket)
        self.assertFalse(row.refund_waiting)
        self.assertEqual(row.vendor_refund, abs(swap.move_ids.value))

    def test_closed_case_stops_waiting(self):
        unit = self.card()
        ticket, case, _picking = self.replaced(unit, 'KL-1')
        case.sudo().claim_state = 'accepted'
        self.assertTrue(self.row(ticket).refund_waiting)
        case.sudo().stage_id = self.env['clickerp.quality.alert.stage'].search([('done', '=', True)], limit=1) or self.env['clickerp.quality.alert.stage'].create({'name': 'Selesai', 'done': True})
        self.assertFalse(self.row(ticket).refund_waiting)

    # ---------------------------------------------------------------- 8
    def sold(self, product):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env[COST_VIEW].search([('kind', '=', 'sold'), ('product_id', '=', product.id)])

    def test_what_was_sold_stays_the_same(self):
        many = self.card(product=self.plain, qty=10)
        one = self.card()
        day = one.delivered_on
        self.replaced(many, False, delivery_line_id=many.sudo().move_line_id.id)
        self.replaced(one, 'KL-1')
        self.assertEqual(sum(self.sold(self.plain).mapped('sold_qty')), 10)
        self.assertEqual((sum(self.sold(self.device).mapped('sold_qty')), self.sold(self.device).date), (1, day))

    def test_service_return_is_not_a_new_sale(self):
        unit = self.card()
        day, source = unit.delivered_on, unit.sudo().picking_id
        for _i in range(2):
            source = source._create_return()
            source.move_ids.product_uom_qty = 1
            source.action_confirm()
            source.action_assign()
            source.move_ids.move_line_ids.lot_id = unit.lot_id
            source.move_ids.picked = True
            source.with_context(skip_backorder=True).button_validate()
            self.Unit._sync_deliveries(self.company)
        self.assertEqual((self.sold(self.device).sold_qty, self.sold(self.device).date), (1, day))

    # ---------------------------------------------------------------- 10
    def test_nobody_decided_is_not_rejected(self):
        ticket = self.ticket(serial='KL-BELUM', product_id=self.device.id, partner_id=self.customer.id)
        repair = self.ask_repair(ticket)
        self.assertEqual((ticket.warranty_state, repair.under_warranty, ticket.claim_result), ('unknown', False, False))
        ticket.with_user(self.chief).write({'delivered_on': self.today - timedelta(days=30), 'warranty_months': 12})
        self.assertEqual((ticket.warranty_state, ticket.claim_result), ('valid', 'review'))
        self.refuse(ticket)
        self.assertEqual(ticket.claim_result, 'rejected')
        other = self.ticket(serial='KL-BELUM-2', product_id=self.device.id, partner_id=self.customer.id)
        self.ask_repair(other)
        other.with_user(self.chief).write({'delivered_on': self.today - timedelta(days=30), 'warranty_months': 12})
        other.action_close()
        self.assertFalse(other.claim_result, 'tidak ada lagi yang perlu diputuskan')

    # ---------------------------------------------------------------- 11
    def test_new_reason_leaves_a_trace(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        repair = self.ask_repair(ticket)
        self.refuse(ticket)
        action = ticket.with_user(self.chief).action_change_repair_warranty()
        wizard = self.env[action['res_model']].with_user(self.chief).browse(action['res_id'])
        wizard.write({'covered': False, 'reject_id': self.env.ref('clickerp_warranty.reason_physical').id, 'reason': 'Casing pecah'})
        wizard.action_confirm()
        self.assertEqual(ticket.claim_reject_id, self.env.ref('clickerp_warranty.reason_physical'))
        self.assertIn('Kerusakan fisik. Casing pecah', repair.warranty_basis)
        for record in (repair, ticket):
            self.assertIn('Kerusakan fisik. Casing pecah', ' '.join(record.sudo().message_ids.mapped('body')))

    # ---------------------------------------------------------------- 15
    def test_reader_does_not_change_the_costs(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        expense = self.expense(ticket)
        reader = new_test_user(self.env, 'tinjau_direktur', 'clickerp_helpdesk.group_helpdesk_user,clickerp_pi_core.group_pi_cost')
        self.assertEqual(expense.with_user(reader).amount, 100_000)
        for change in (lambda e: e.write({'amount': 1}), lambda e: e.unlink(), lambda e: e.create({'ticket_id': ticket.id, 'note': 'x', 'amount': 1})):
            with self.assertRaises(AccessError):
                change(expense.with_user(reader))
        self.assertFalse(self.row(ticket).with_user(reader).can_add_expense)
        expense.amount = 150_000
        self.env.flush_all()
        self.env.cr.precommit.run()
        history = ' '.join(str(m.body) for m in expense.sudo().message_ids if m.message_type == 'tracking')
        self.assertIn('150', history, history)
        expense.active = False
        self.assertFalse(self.row(ticket), 'ongkos yang diarsipkan tidak dihitung')
        with self.assertRaises(AccessError):
            expense.unlink()
        self.assertIn(self.env.ref('clickerp_warranty.menu_cost_purchase').id, self.env['ir.ui.menu'].with_user(self.viewer)._visible_menu_ids())


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestReviewPortal(ReviewCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.contact = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Siti Pembaca', 'parent_id': cls.customer.id, 'email': 'siti.pembaca@example.com'})
        cls.buyer = new_test_user(cls.env, 'pembaca_portal', 'base.group_portal', partner_id=cls.contact.id, email='siti.pembaca@example.com')
        cls.team.write({'visibility': 'portal', 'use_website_form': True, 'sequence': -10})
        cls.policy.portal = True

    def open(self, url):
        self.env.flush_all()
        self.authenticate('pembaca_portal', 'pembaca_portal')
        page = self.url_open(url)
        self.env.invalidate_all()
        return page

    # ---------------------------------------------------------------- 1
    def test_the_button_in_the_email(self):
        ticket = self.ticket(partner_id=self.contact.id, name='Dari tombol email')
        page = self.open(f'/mail/view?model={T}&res_id={ticket.id}')
        self.assertEqual((page.status_code, f'/my/tickets/{ticket.id}' in page.url), (200, True), page.url)
        self.assertIn('Dari tombol email', page.text)
        self.env.flush_all()
        self.authenticate(None, None)
        token = ticket.sudo()._portal_ensure_token()
        self.env.flush_all()
        page = self.url_open(f'/mail/view?model={T}&res_id={ticket.id}&access_token={token}')
        self.assertEqual((page.status_code, '/web/login' in page.url), (200, True), page.url)

    def test_reply_through_the_chatter(self):
        ticket = self.ticket(partner_id=self.contact.id)
        ticket.sudo()._portal_ensure_token()
        sign = ticket.with_user(self.buyer)._sign_token(self.contact.id)
        self.assertTrue(sign)
        self.assertTrue(ticket.with_user(self.buyer)._get_share_url())
        self.env.flush_all()
        self.authenticate('pembaca_portal', 'pembaca_portal')
        reply = self.make_jsonrpc_request('/mail/message/post', {'thread_model': T, 'thread_id': ticket.id, 'pid': self.contact.id, 'hash': sign, 'post_data': {'body': 'Balasan pelanggan', 'message_type': 'comment', 'subtype_xmlid': 'mail.mt_comment'}})
        self.assertTrue(reply)
        self.env.invalidate_all()
        self.assertIn('Balasan pelanggan', ' '.join(ticket.sudo().message_ids.mapped('body')))

    # ---------------------------------------------------------------- 13
    def test_number_typed_by_the_agent_stays_inside(self):
        self.card('KL-ORANG', partner=self.other)
        ticket = self.ticket(partner_id=self.contact.id, name='Tanpa nomor')
        ticket.write({'serial': 'KL-ORANG'})
        page = self.open(f'/my/tickets/{ticket.id}').text
        self.assertNotIn('KL-ORANG', page)
        typed = self.env[T]._clickerp_public_ticket(self.team, self.contact, self.contact.email, 'Dengan nomor', 'x', same={'customer_serial': 'KETIKAN-9'})
        self.assertEqual(typed.serial, 'KETIKAN-9')
        typed.serial = 'KL-ORANG'
        page = self.open(f'/my/tickets/{typed.id}').text
        self.assertIn('KETIKAN-9', page)
        self.assertNotIn('KL-ORANG', page)
        self.assertIn('Sedang kami periksa', page)
        typed.action_close()
        self.assertNotIn('Sedang kami periksa', self.open(f'/my/tickets/{typed.id}').text)

    def test_strange_page_numbers(self):
        self.card('KL-SAYA')
        for page in ('²', '99999999999999999999', '-1', 'abc', '1' * 5000):
            self.assertEqual(self.open(f'/my/units?page={page}').status_code, 200, page[:20])

    # ---------------------------------------------------------------- 14
    def test_customer_reads_own_contact(self):
        self.assertEqual(self.customer.with_user(self.buyer).warranty_claim_count, 0)

    # ---------------------------------------------------------------- dua perusahaan
    def test_two_companies_one_switched_on(self):
        self.policy.manual_rule = 'free'
        mine = self.card('KL-SAYA')
        closed = self.env['res.company'].create({'name': 'Perusahaan Tertutup'})
        self.assertFalse(self.env['clickerp.warranty.policy']._for(closed).portal)
        hidden = self.Unit.create({'company_id': closed.id, 'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'KL-TUTUP', 'warranty_start': self.today, 'warranty_months': 6})
        team = self.env['clickerp.helpdesk.team'].create({'name': 'Tim Tertutup', 'company_id': closed.id, 'visibility': 'portal', 'use_website_form': True})
        page = self.open('/my/units').text
        self.assertIn('KL-SAYA', page)
        self.assertNotIn('KL-TUTUP', page)
        self.assertEqual(self.open(f'/my/units/{hidden.id}/complaint').status_code, 404)
        self.assertEqual(self.open(f'/my/units/{mine.id}/complaint').status_code, 200)
        self.env['clickerp.warranty.policy']._for(closed).manual_rule = 'free'
        tickets = [self.env[T].create({'name': 'Dua perusahaan', 'team_id': t.id, 'partner_id': self.contact.id, 'product_id': self.device.id, 'delivered_on': self.today, 'warranty_months': 6}) for t in (self.team, team)]
        self.assertIn('Masih berlaku sampai', self.open(f'/my/tickets/{tickets[0].id}').text)
        self.assertNotIn('Masih berlaku sampai', self.open(f'/my/tickets/{tickets[1].id}').text)


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestReviewTerms(ReviewCommon):

    # ---------------------------------------------------------------- 12
    def test_sent_quotation_keeps_its_terms(self):
        self.policy.write({'quote_terms': 'short', 'excluded_text': 'Salah pakai'})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': p.id, 'product_uom_qty': 1, 'price_unit': 10, 'quote_warranty': '12 bln'}) for p in (self.device, self.plain)]})
        texts = lambda: [part[1] for block in order._quotation_data()['warranty_terms'] for part in block['parts']]
        self.assertEqual(texts(), [('Salah pakai',)])
        order.action_quotation_sent()
        self.policy.excluded_text = 'Terkena air'
        self.assertEqual(texts(), [('Salah pakai',)], 'yang sudah dikirim ke pelanggan tidak berubah')
        self.policy.quote_terms = 'none'
        self.assertEqual(texts(), [('Salah pakai',)])
        fresh = order.copy()
        self.assertFalse(fresh._quotation_data()['warranty_terms'])
        self.policy.quote_terms = 'full'
        old = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': self.device.id, 'price_unit': 10, 'quote_warranty': '12 bln'})]})
        self.env.flush_all()
        self.env.cr.execute("UPDATE sale_order SET state = 'sent' WHERE id = %s", [old.id])
        old.invalidate_recordset()
        self.assertFalse(old._quotation_data()['warranty_terms'], 'penawaran lama yang dikirim tanpa ketentuan tetap tanpa ketentuan')

    def test_short_print_of_product_terms_keeps_the_exceptions(self):
        from odoo.addons.clickerp_pi_core.models.util import internal  # noqa: PLC0415
        self.policy.quote_terms = 'short'
        offer = self.env['pi.offer'].search([('product_tmpl_id', '=', self.device.product_tmpl_id.id), ('company_id', '=', self.company.id), ('scope', '=', 'default')]) or \
            self.env['pi.offer'].create({'product_tmpl_id': self.device.product_tmpl_id.id})
        internal(offer.version_ids).write({'state': 'superseded'})
        internal(self.env['pi.offer.version'].create({'offer_id': offer.id, 'selling_price': 5, 'warranty_terms': 'Garansi pabrik\nTidak termasuk sensor'})).write({'state': 'active'})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': self.device.id, 'price_unit': 10, 'quote_warranty': '12 bln'})]})
        self.assertIn('Tidak termasuk sensor', str(order._quotation_data()['warranty_terms']))
