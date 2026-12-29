from odoo.tests import Form, new_test_user, tagged

from .common import WarrantyCommon


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestClaimHistory(WarrantyCommon):

    def claimed(self, serial, days, parts=None):
        ticket = self.ticket(serial=serial, name=f'Rusak {days} hari lalu')
        self.finish(self.ask_repair(ticket), parts)
        return self.aged(ticket, days)

    def test_counts_on_the_card(self):
        unit = self.card()
        self.claimed('KL-1', 200)
        self.ticket(serial='KL-1', name='Hanya bertanya')
        mine = unit.with_user(self.chief)
        self.assertEqual((mine.ticket_count, mine.repair_count, mine.claim_count), (2, 1, 1))
        for action in (mine.action_unit_tickets(), mine.action_unit_claims(), mine.action_unit_repairs()):
            self.assertTrue(self.env[action['res_model']].with_user(self.chief).search(action['domain']))
        self.assertEqual(unit.with_user(self.agent).repair_count, 0, 'agen tanpa hak Gudang tidak melihat order perbaikan')
        self.assertFalse(unit.repeat_failure)

    def test_typing_the_serial_shows_the_past(self):
        self.card()
        self.claimed('KL-1', 100)
        form = Form(self.Ticket.with_user(self.agent))
        form.name, form.team_id = 'Rusak lagi', self.team
        self.assertFalse(form.history_note)
        form.serial = 'KL-1'
        self.assertIn('Alat ini sudah 1 kali dikeluhkan', form.history_note)
        self.assertIn('Rusak 100 hari lalu', form.history_note)
        self.assertIn('diperbaiki, ditanggung garansi', form.history_note)
        self.assertTrue(form.repeat_failure, 'klaim kedua dalam 12 bulan')
        ticket = form.save()
        self.assertTrue(self.Ticket.search(ticket.action_open_history()['domain']))

    def test_repeat_follows_the_setting(self):
        unit, other = self.card(), self.card('KL-LAIN')
        first = self.claimed('KL-1', 300)
        self.claimed('KL-1', 10)
        self.assertTrue(unit.repeat_failure)
        self.assertIn('2 klaim', unit.repeat_note)
        self.assertEqual(self.Unit.search([('repeat_failure', '=', True), ('id', 'in', (unit | other).ids)]), unit)
        self.assertEqual(self.Unit.search([('repeat_failure', '=', False), ('id', 'in', (unit | other).ids)]), other)
        self.policy.repeat_months = 6
        unit.invalidate_recordset()
        self.assertFalse(unit.repeat_failure, 'klaim yang lama di luar masanya')
        self.policy.write({'repeat_months': 24, 'repeat_count': 0})
        unit.invalidate_recordset()
        self.assertFalse(unit.repeat_failure or self.Unit.search([('repeat_failure', '=', True)]))
        self.assertTrue(first)

    def test_rejected_claims_are_not_counted_as_failures(self):
        unit = self.card()
        for days in (30, 20):
            ticket = self.ticket(serial='KL-1')
            repair = self.ask_repair(ticket)
            self.refuse(ticket)
            repair.action_repair_cancel() if days == 99 else self.finish(repair)
            self.aged(ticket, days)
        self.assertFalse(unit.repeat_failure)
        self.assertEqual(unit.with_user(self.chief).claim_count, 2)
        self.assertIn('garansinya ditolak (Segel rusak)', self.ticket(serial='KL-1').history_note)

    def test_repair_without_a_ticket_counts(self):
        unit = self.card()
        self.claimed('KL-1', 30)
        self.env['repair.order'].create({'product_id': self.device.id, 'lot_id': unit.lot_id.id, 'partner_id': self.customer.id, 'under_warranty': True})
        self.assertTrue(unit.repeat_failure)
        self.assertEqual(unit.with_user(self.chief).repair_count, 2)

    def test_replacement_continues_the_count(self):
        old = self.card('KL-LAMA')
        self.claimed('KL-LAMA', 60)
        ticket = self.ticket(serial='KL-LAMA')
        ticket.with_user(self.agent).action_return_case()
        case = ticket.sudo().return_case_ids
        case.with_user(self.chief).action_send_replacement()
        self.assertEqual(ticket.claim_result, 'accepted')
        lot, picking = self.stock_in(self.device, 'KL-BARU'), case.replacement_id
        picking.action_assign()
        picking.move_ids.move_line_ids.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.company)
        new = self.Unit.search([('picking_id', '=', picking.id)])
        self.assertEqual((new.replaces_id, new.repeat_failure, new.with_user(self.chief).claim_count), (old, True, 2))
        self.assertIn('diganti unit lain', self.ticket(serial='KL-BARU').history_note)

    def test_private_tickets_stay_private(self):
        self.card()
        hidden = self.env['clickerp.helpdesk.team'].create({'name': 'Tim Tertutup', 'visibility': 'invited'})
        self.Ticket.create({'name': 'Rahasia', 'team_id': hidden.id, 'serial': 'KL-1', 'partner_id': self.customer.id})
        self.assertFalse(self.ticket(serial='KL-1').history_note)

    def test_history_per_customer_and_product(self):
        self.card()
        self.claimed('KL-1', 5)
        for record in (self.customer, self.device.product_tmpl_id, self.device):
            mine = record.with_user(self.agent)
            self.assertEqual(mine.warranty_claim_count, 1)
            self.assertEqual(self.Ticket.with_user(self.agent).search_count(mine.action_warranty_claims()['domain']), 1)
        seller = new_test_user(self.env, 'klaim_sales', 'sales_team.group_sale_salesman')
        self.assertEqual(self.customer.with_user(seller).warranty_claim_count, 0)
        self.customer.user_id = seller
        Form(self.Unit.search([('serial', '=', 'KL-1')]).with_user(seller))

    def test_list_does_not_grow_with_the_rows(self):
        """Daftar kartu menghitung kerusakan berulang sekali untuk semua baris."""
        units = self.card() | self.card('KL-2') | self.card('KL-3')
        self.claimed('KL-1', 5)
        self.env.flush_all()
        counts = []
        for rows in (units[:1], units):
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            rows.mapped('repeat_failure')
            counts.append(self.env.cr.sql_log_count - before)
        self.assertLessEqual(counts[1], counts[0] + 1)
