from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from .common import ProtectionCase


@tagged('post_install', '-at_install', 'clickerp_customer_protection')
class TestTransfer(ProtectionCase):

    def ask(self, user, new, partner=None, **vals):
        wizard = self.env['clickerp.customer.owner.wizard'].with_user(user).create({'partner_ids': [(6, 0, (partner or self.partner).ids)], 'new_owner_id': new.id, 'reason_code': 'sales', 'reason_note': 'Satu wilayah', **vals})
        wizard.action_confirm()
        return self.env['clickerp.customer.transfer'].search([('partner_id', 'in', (partner or self.partner).ids)], order='id desc', limit=1)

    def test_owner_is_not_changed_directly(self):
        for user in (self.budi, self.ani, self.maya):
            with self.assertRaises(AccessError):
                self.partner.with_user(user).user_id = self.budi
        self.env['res.partner'].create({'name': 'Tanpa PJ', 'customer_rank': 1}).with_user(self.budi).user_id = self.budi

    def test_request_and_approval(self):
        self.invoice()
        quote, done = self.quote(), self.quote()
        done.action_confirm()
        transfer = self.ask(self.budi, self.budi)
        self.assertEqual((transfer.state, transfer.advice, self.partner.user_id), ('pending', 'protected', self.ani))
        self.assertIn('Terlindungi', transfer.evidence)
        with self.assertRaises(AccessError):
            transfer.with_user(self.budi).action_approve()
        with self.assertRaises(AccessError):
            transfer.with_user(self.budi).ok_owner_id = self.citra
        transfer.with_user(self.maya).ok_owner_id = self.citra        # penyetuju boleh memilih orang lain
        transfer.with_user(self.maya).action_approve()
        self.assertEqual((transfer.state, self.partner.user_id, quote.user_id, done.user_id), ('approved', self.citra, self.citra, self.ani))
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', self.partner.id), ('kind', '=', 'owner')], limit=1)
        self.assertIn('Satu wilayah', history.change_reason)
        self.assertTrue(self.live(), 'perlindungannya tetap tercatat')

    def test_refusal_needs_a_reason(self):
        transfer = self.ask(self.budi, self.budi)
        with self.assertRaises(UserError):
            transfer.with_user(self.maya).action_reject()
        transfer.with_user(self.maya).decision_note = 'Ani masih mengurusnya'
        transfer.with_user(self.maya).action_reject()
        self.assertEqual((transfer.state, self.partner.user_id), ('rejected', self.ani))

    def test_manager_changes_it_with_a_reason(self):
        transfer = self.ask(self.maya, self.budi, reason_code='management')
        self.assertEqual((transfer.state, transfer.direct, self.partner.user_id), ('approved', True, self.budi))

    def test_a_manager_with_an_interest_needs_someone_else(self):
        self.partner.sudo().user_id = self.maya
        transfer = self.ask(self.maya, self.budi)
        self.assertEqual(transfer.state, 'pending')
        self.assertEqual(transfer.approval_request_id.approver_ids.user_id & (self.maya | self.doni), self.doni)
        to_self = self.ask(self.doni, self.doni, partner=self.env['res.partner'].create({'name': 'PT Untuk Diri', 'user_id': self.ani.id, 'customer_rank': 1}))
        self.assertEqual(to_self.state, 'pending')
        transfer.with_user(self.doni).ok_owner_id = self.doni
        with self.assertRaises(UserError):
            transfer.with_user(self.doni).action_approve()

    def test_customer_asks_for_someone_else(self):
        self.invoice()
        transfer = self.ask(self.budi, self.budi, reason_code='customer', refuse_old=True)
        self.assertEqual((transfer.advice, self.partner.owner_refused_ids), ('priority', self.ani))
        self.assertIn('tidak dilayani', self.quote(self.ani, sent=False).owner_note)
        self.assertEqual(self.partner.user_id, self.ani, 'tetap menunggu keputusan')

    def test_two_claims_are_shown_as_a_conflict(self):
        self.ask(self.budi, self.budi)
        second = self.ask(self.citra, self.citra)
        self.assertEqual(second.advice, 'conflict')
        first = self.env['clickerp.customer.transfer'].search([('partner_id', '=', self.partner.id), ('new_owner_id', '=', self.budi.id)])
        second.with_user(self.maya).action_approve()
        with self.assertRaises(UserError):
            first.with_user(self.maya).action_approve()
        with self.assertRaises(UserError):
            self.ask(self.budi, self.budi)

    # ------------------------------------------------------------------ jalan pintas yang ditutup
    def test_changing_the_parent_is_changing_the_owner(self):
        mine = self.env['res.partner'].create({'name': 'PT Milik Budi', 'is_company': True, 'user_id': self.budi.id, 'customer_rank': 1})
        with self.assertRaises(AccessError):
            self.partner.with_user(self.budi).parent_id = mine
        self.partner.with_user(self.maya).parent_id = mine
        self.assertIn('PT Milik Budi', self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', self.partner.id), ('kind', '=', 'company')]).summary)

    def test_a_prospect_being_worked_on_is_not_free(self):
        prospect = self.env['res.partner'].create({'name': 'PT Calon', 'is_company': True, 'user_id': self.ani.id})
        self.assertEqual(self.ask(self.budi, self.budi, partner=prospect).state, 'approved', 'belum digarap siapa pun')
        prospect = self.env['res.partner'].create({'name': 'PT Calon Dua', 'is_company': True, 'user_id': self.ani.id})
        lead = self.env['crm.lead'].create({'name': 'Peluang', 'type': 'opportunity', 'partner_id': prospect.id, 'user_id': self.ani.id})
        self.assertEqual((self.ask(self.budi, self.budi, partner=prospect).state, lead.user_id), ('pending', self.ani))
        with self.assertRaises(AccessError):
            prospect.with_user(self.budi).user_id = self.budi

    def test_refusal_mark_goes_with_the_request(self):
        for how in ('reject', 'withdraw'):
            transfer = self.ask(self.budi, self.budi, reason_code='customer', refuse_old=True)
            self.assertEqual(self.partner.owner_refused_ids, self.ani)
            if how == 'reject':
                transfer.with_user(self.maya).decision_note = 'Sudah dikonfirmasi ke pelanggan'
                transfer.with_user(self.maya).action_reject()
            else:
                transfer.with_user(self.budi).action_cancel_request()
            self.assertFalse(self.partner.owner_refused_ids, how)
        self.partner.owner_refused_ids = self.ani
        with self.assertRaises(AccessError):
            self.partner.with_user(self.ani).action_clear_refused()
        self.partner.with_user(self.maya).action_clear_refused()
        self.assertFalse(self.partner.owner_refused_ids)

    def test_system_marks_cannot_be_written(self):
        self.invoice()
        order = self.quote(self.budi)
        for record, vals in ((self.partner, {'owner_refused_ids': [(5,)]}), (self.partner, {'owner_interim': False}), (self.partner, {'customer_rank': 0}), (order, {'crossed_owner_id': False})):
            with self.assertRaises(AccessError):
                record.with_user(self.budi).write(vals)
        accountant = new_test_user(self.env, 'lindung_keu', 'account.group_account_manager')
        with self.assertRaises(AccessError):
            self.invoice().with_user(accountant).write({'sold_by_user_id': self.budi.id})

    def test_manager_may_decide_over_a_waiting_request(self):
        waiting = self.ask(self.budi, self.budi)
        self.ask(self.maya, self.citra, reason_code='management')
        self.assertEqual((waiting.state, waiting.approval_request_id.state, self.partner.user_id), ('cancelled', 'cancel', self.citra))

    def test_merging_is_not_a_shortcut(self):
        twin = self.env['res.partner'].create({'name': 'PT Kembar', 'is_company': True, 'user_id': self.budi.id, 'email': self.partner.email})
        with self.assertRaises(AccessError):
            self.env['base.partner.merge.automatic.wizard'].with_user(self.budi)._merge((self.partner | twin).ids, twin)
        wizard = self.env['partner.safe.merge.wizard'].create({'partner_a_id': self.partner.id, 'partner_b_id': twin.id, 'survivor_id': twin.id})
        with self.assertRaises(AccessError):
            wizard.with_user(self.budi)._validate(twin.with_user(self.budi).sudo(), self.partner.with_user(self.budi).sudo())

    def test_strictest_company_decides(self):
        self.invoice()
        other = self.env['res.company'].create({'name': 'PT Bebas'})
        self.env['clickerp.sale.control'].create({'company_id': other.id, 'owner_change': 'free'})
        self.budi.write({'company_ids': [(4, other.id)]})
        with self.assertRaises(AccessError):
            self.partner.with_user(self.budi).with_company(other).with_context(allowed_company_ids=[other.id, self.company.id]).user_id = self.budi

    def test_insights_follows_the_same_rules(self):
        self.partner.owner_interim = True
        self.partner.with_user(self.maya)._clickerp_assign(self.budi, 'Dialihkan dari Insights')
        self.assertEqual((self.partner.user_id, self.partner.owner_interim), (self.budi, False))

    def test_withdraw(self):
        transfer = self.ask(self.budi, self.budi)
        with self.assertRaises(AccessError):
            transfer.with_user(self.citra).action_cancel_request()
        transfer.with_user(self.budi).action_cancel_request()
        self.assertEqual(transfer.state, 'cancelled')

    def test_leader_decides_first(self):
        self.control.owner_by_leader = True
        team = self.env['crm.team'].create({'name': 'Tim Lindung', 'user_id': self.doni.id, 'member_ids': [(6, 0, self.ani.ids)]})
        self.assertEqual(self.ani.sale_team_id, team)
        self.assertEqual(self.ask(self.budi, self.budi).approval_request_id.approver_ids.user_id, self.doni)

    def test_free_policy(self):
        self.control.owner_change = 'free'
        self.partner.with_user(self.budi).user_id = self.budi
        self.assertEqual(self.partner.user_id, self.budi)

    def test_interim_owner_is_settled(self):
        self.partner.owner_interim = True
        with self.assertRaises(AccessError):
            self.partner.with_user(self.budi).action_keep_owner()
        self.partner.with_user(self.maya).action_keep_owner()
        self.assertFalse(self.partner.owner_interim)

    def test_screens(self):
        transfer = self.ask(self.budi, self.budi)
        Form(transfer.with_user(self.maya))
        Form(transfer.with_user(self.budi))
        self.env['clickerp.customer.transfer'].with_user(self.citra).search([])
        self.assertNotIn(transfer, self.env['clickerp.customer.transfer'].with_user(self.citra).search([]))
