from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


@tagged('post_install', '-at_install', 'clickerp_helpdesk_repair')
class TestTicketRepair(AssetCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.keeper = new_test_user(cls.env, 'gudang_perbaikan', 'base.group_user,stock.group_stock_user')
        cls.manager = new_test_user(cls.env, 'manajer_garansi', 'base.group_user,clickerp_helpdesk.group_helpdesk_manager')
        cls.team.stage_ids = [(0, 0, {'name': 'Dikerjakan', 'sequence': 10}), (0, 0, {'name': 'Tutup Uji', 'sequence': 90, 'fold': True})]
        cls.deliver(cls.customer, cls.device, 'RPR-001')

    def ask(self, ticket, **vals):
        action = ticket.action_request_repair()
        self.assertEqual(action['res_model'], 'clickerp.repair.request')
        wizard = self.env[action['res_model']].with_user(self.agent).browse(action['res_id'])
        wizard.write(vals)
        return wizard, wizard.action_confirm()

    def repairs(self, ticket):
        return self.env['repair.order'].search([('ticket_id', '=', ticket.id)])

    def test_everything_is_filled(self):
        ticket = self.ticket(serial='RPR-001', description='<p>Jarum macet</p>', user_id=self.agent.id)
        self.env['ir.attachment'].create({'name': 'foto.txt', 'res_model': ticket._name, 'res_id': ticket.id, 'raw': b'x'})
        wizard, action = self.ask(ticket)
        self.assertEqual((wizard.attachment_count, action['tag']), (1, 'display_notification'))
        repair = self.repairs(ticket)
        self.assertEqual((repair.partner_id, repair.product_id, repair.lot_id.name, repair.under_warranty, repair.state), (self.customer, self.device, 'RPR-001', True, 'draft'))
        self.assertIn('Jarum macet', repair.internal_notes)
        self.assertIn('12 bulan', repair.warranty_basis)
        self.assertEqual(self.env['ir.attachment'].search_count([('res_model', '=', 'repair.order'), ('res_id', '=', repair.id), ('name', '=', 'foto.txt')]), 1)
        self.assertIn(repair.name, ticket.repair_summary)
        with self.assertRaises(AccessError):
            repair.with_user(self.agent).action_validate()

    def test_double_click_opens_the_same(self):
        ticket = self.ticket(serial='RPR-001')
        first, second = ticket.action_request_repair()['res_id'], ticket.action_request_repair()['res_id']
        for number in (first, second):
            self.env['clickerp.repair.request'].with_user(self.agent).browse(number).action_confirm()
        self.assertEqual(len(self.repairs(ticket)), 1)
        self.assertEqual(ticket.action_request_repair()['tag'], 'display_notification')

    def test_expired_and_unknown_are_paid(self):
        self.deliver(self.customer, self.device, 'RPR-OLD', date='2020-01-01 03:00:00')
        old = self.ticket(serial='RPR-OLD')
        self.ask(old)
        self.assertEqual((old.warranty_state, self.repairs(old).under_warranty), ('expired', False))
        unknown = self.ticket(product_id=self.plain.id, partner_id=self.customer.id)
        self.ask(unknown)
        self.assertEqual((unknown.warranty_state, self.repairs(unknown).under_warranty), ('unknown', False))
        with self.assertRaises(UserError):
            self.ticket().action_request_repair()

    def test_unknown_serial_is_still_told(self):
        ticket = self.ticket(serial='TIDAK-ADA-9', product_id=self.device.id, partner_id=self.customer.id)
        self.ask(ticket)
        self.assertFalse(self.repairs(ticket).lot_id)
        self.assertIn('TIDAK-ADA-9', self.repairs(ticket).internal_notes)

    def test_only_manager_changes_warranty(self):
        ticket = self.ticket(serial='RPR-001')
        self.ask(ticket)
        repair = self.repairs(ticket)
        with self.assertRaises(UserError):
            repair.with_user(self.keeper).under_warranty = False
        with self.assertRaises(UserError):
            repair.with_user(self.keeper).ticket_id = False
        repair.with_user(self.keeper).schedule_date = '2035-03-05 03:00:00'
        with self.assertRaises(AccessError):
            ticket.action_change_repair_warranty()
        action = ticket.with_user(self.manager).action_change_repair_warranty()
        wizard = self.env[action['res_model']].with_user(self.manager).browse(action['res_id'])
        self.assertFalse(wizard.covered)
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.reason = 'Segel rusak'
        wizard.action_confirm()
        self.assertFalse(repair.under_warranty)
        for record in (repair, ticket):
            self.assertIn('Segel rusak', ' '.join(record.sudo().message_ids.mapped('body')))

    def test_own_repairs_are_not_restricted(self):
        repair = self.env['repair.order'].with_user(self.keeper).create({'product_id': self.plain.id})
        repair.under_warranty = True
        with self.assertRaises(UserError):
            self.env['repair.order'].with_user(self.keeper).create({'product_id': self.plain.id, 'ticket_id': self.ticket().id})

    def test_agent_hears_back_once(self):
        ticket = self.ticket(serial='RPR-001', user_id=self.agent.id)
        self.ask(ticket)
        mails = self.env['mail.mail'].search_count([('recipient_ids', 'in', self.customer.ids)])
        repair = self.repairs(ticket).with_user(self.keeper)
        repair.action_validate()
        repair.action_repair_start() if hasattr(repair, 'action_repair_start') else None
        repair.action_repair_end()
        self.assertEqual(repair.state, 'done')
        self.assertTrue(ticket.repair_done)
        activity = ticket.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_helpdesk_repair.activity_repair_finished'))
        self.assertEqual((len(activity), activity.user_id), (1, self.agent))
        self.assertEqual(self.env['mail.mail'].search_count([('recipient_ids', 'in', self.customer.ids)]), mails, 'pelanggan tidak dikabari otomatis')
        ticket.action_close()
        self.assertFalse(activity.exists().filtered('active'))
