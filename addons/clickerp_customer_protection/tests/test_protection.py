from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .common import ProtectionCase


@tagged('post_install', '-at_install', 'clickerp_customer_protection')
class TestProtection(ProtectionCase):

    # ------------------------------------------------------------------ penawaran
    def test_quotation_protects_from_the_first_sending(self):
        order = self.quote(sent=False)
        self.assertFalse(self.live(), 'draf tidak melindungi')
        order.action_quotation_sent()
        row = self.live()
        self.assertEqual((row.basis, row.order_id, row.date_from, row.date_to), ('quote', order, self.today, self.today + timedelta(days=14)))

    def test_revision_does_not_start_again(self):
        order = self.quote()
        self.sent_on(order, 10)
        before = self.live()
        order.action_quote_revise()
        self.assertEqual(self.live(), before, 'saat direvisi tetap terlindungi')
        order.action_quotation_sent()
        self.assertEqual((self.live(), self.live().date_to), (before, self.today + timedelta(days=4)))

    def test_cancelled_quotation_stops_protecting(self):
        order = self.quote()
        row = self.live()
        order.action_cancel()
        self.assertFalse(self.live())
        self.assertTrue(row.exists() and row.end_reason, 'riwayatnya tetap ada')

    def test_quotations_cannot_follow_each_other_forever(self):
        for days in (50, 38, 26, 14, 2):
            self.sent_on(self.quote(), days)
        self.Protection._sync(self.partner, self.company)
        self.assertFalse(self.live(), 'rangkaiannya sudah lewat 42 hari')
        self.invoice(months_ago=1)
        self.Protection._sync(self.partner, self.company)
        self.assertIn('quote', self.live().mapped('basis'), 'pembelian di antaranya memulai rangkaian baru')

    # ------------------------------------------------------------------ pembelian
    def test_purchase_protects_a_year_and_renews(self):
        old = self.invoice(months_ago=6)
        self.assertEqual((self.live().move_id, self.live().date_to), (old, old.invoice_date + relativedelta(months=12)))
        new = self.invoice()
        self.assertEqual(self.live().move_id, new)
        self.assertEqual(self.Protection.search_count([('partner_id', '=', self.partner.id), ('basis', '=', 'buy')]), 2)

    def test_leap_day_ends_on_the_last_of_february(self):
        rules = self.control
        self.assertEqual((self.today.replace(year=2028, month=2, day=29) + relativedelta(months=rules.protect_buy_months)).isoformat(), '2029-02-28')

    def test_returned_and_draft_invoices_do_not_count(self):
        move = self.invoice()
        refund = move._reverse_moves([{'invoice_date': move.invoice_date}])
        self.assertTrue(self.live(), 'nota kredit draf belum mengembalikan apa pun')
        refund.action_post()
        self.assertFalse(self.live())

    def test_old_purchase_expires_with_its_history(self):
        self.invoice(months_ago=6)
        row = self.live()
        self.control.protect_buy_months = 3
        self.assertFalse(self.live())
        self.assertTrue(row.end_reason)

    def test_open_order_protects_until_billed(self):
        order = self.quote()
        order.action_confirm()
        self.assertEqual(self.live().mapped('basis'), ['order'])
        order.sudo()._create_invoices().action_post()
        self.assertEqual(self.live().mapped('basis'), ['buy'])

    def test_two_reasons_at_once(self):
        self.invoice()
        self.quote()
        self.assertEqual(set(self.live().mapped('basis')), {'buy', 'quote'})
        self.assertIn('pembelian', self.partner.protection_note, 'yang paling lama yang disebut')

    def test_off_means_nothing_is_protected(self):
        self.invoice()
        self.control.protect_mode = 'off'
        self.assertFalse(self.live())
        self.assertIsNone(self.partner._owner_conflict(self.budi, self.company))

    # ------------------------------------------------------------------ sales lain
    def test_other_sales_is_warned_but_not_stopped(self):
        self.invoice()
        order = self.quote(self.budi, sent=False)
        self.assertIn('Ani', order.owner_note)
        order.action_quotation_sent()
        self.assertEqual((order.state, order.crossed_owner_id), ('sent', self.ani))
        self.assertFalse(self.quote(self.ani).owner_note, 'PJ-nya sendiri tidak melihat apa pun')

    def test_hold_until_approved(self):
        self.control.protect_mode = 'hold'
        self.control.approver_ids = self.maya
        self.invoice()
        order = self.quote(self.budi, sent=False)
        self.assertIn('Ani', order.control_note)
        with self.assertRaises(UserError):
            order.action_quotation_sent()
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.budi).browse(order.action_request_exception()['res_id'])
        wizard.reason_note = 'Pelanggan minta ke saya'
        wizard.action_submit()
        order.sudo().exception_ids.with_user(self.maya).action_approve()
        order.invalidate_recordset()
        order.action_quotation_sent()
        self.assertEqual(order.state, 'sent')

    def test_unprotected_customer_is_open_to_all(self):
        order = self.quote(self.budi, sent=False)
        self.assertFalse(order.owner_note)
        order.action_quotation_sent()
        self.assertFalse(self.live(), 'penawaran sales lain tidak melindungi pelanggan untuk PJ-nya')
        order.invalidate_recordset()
        self.assertFalse(order.owner_note)

    def test_confirming_straight_from_the_draft_is_recorded(self):
        self.invoice()
        order = self.quote(self.budi, sent=False)
        order.action_confirm()
        self.assertEqual(order.crossed_owner_id, self.ani)

    def test_returned_order_does_not_come_back_as_open(self):
        order = self.quote()
        order.action_confirm()
        invoice = order.sudo()._create_invoices()
        invoice.action_post()
        invoice._reverse_moves([{'invoice_date': invoice.invoice_date}], cancel=True)
        self.Protection._sync(self.partner, self.company)
        self.assertFalse(self.live())

    def test_fully_prepaid_order_counts_as_a_purchase(self):
        order = self.quote()
        order.action_confirm()
        wizard = self.env['sale.advance.payment.inv'].with_context(active_model='sale.order', active_ids=order.ids).create({'advance_payment_method': 'percentage', 'amount': 100})
        wizard.create_invoices()
        order.sudo().invoice_ids.action_post()
        self.assertNotIn('buy', self.live().mapped('basis'), 'uang muka belum pembelian')
        order.sudo()._create_invoices(final=True).action_post()
        self.assertIn('buy', self.live().mapped('basis'))

    def test_delegation_has_limits(self):
        Delegate = self.env['clickerp.customer.delegate']
        with self.assertRaises(AccessError):
            Delegate.with_user(self.maya).create({'partner_id': self.partner.id, 'user_id': self.maya.id, 'reason': 'untuk saya'})
        with self.assertRaises(ValidationError):
            Delegate.with_user(self.maya).create({'partner_id': self.partner.id, 'user_id': self.budi.id, 'reason': 'lama', 'date_to': self.today + timedelta(days=400)})
        row = Delegate.with_user(self.maya).create({'partner_id': self.partner.id, 'user_id': self.budi.id, 'reason': 'cuti'})
        self.partner._set_owner(self.citra, 'uji')
        self.assertLess(row.date_to, self.today, 'berakhir saat PJ-nya berganti')

    def test_delegate_may_serve(self):
        self.invoice()
        Delegate = self.env['clickerp.customer.delegate']
        with self.assertRaises(AccessError):
            Delegate.with_user(self.budi).create({'partner_id': self.partner.id, 'user_id': self.budi.id, 'reason': 'coba'})
        row = Delegate.with_user(self.ani).create({'partner_id': self.partner.id, 'user_id': self.budi.id, 'reason': 'Saya cuti'})
        self.assertFalse(self.quote(self.budi, sent=False).owner_note)
        self.assertEqual(self.partner.user_id, self.ani)
        row.action_end()
        self.assertTrue(self.quote(self.budi, sent=False).owner_note)

    def test_nobody_edits_the_records(self):
        self.invoice()
        with self.assertRaises(AccessError):
            self.live().with_user(self.maya).write({'date_to': self.today})
        with self.assertRaises(AccessError):
            self.Protection.with_user(self.ani).create({'partner_id': self.partner.id, 'company_id': self.company.id, 'basis': 'deal', 'date_from': self.today, 'date_to': self.today})

    # ------------------------------------------------------------------ orang dan perusahaan
    def test_a_person_changing_company_takes_no_customer_along(self):
        other = self.env['res.partner'].create({'name': 'PT Tempat Baru', 'is_company': True})
        person = self.env['res.partner'].create({'name': 'Pak Pindah', 'parent_id': self.partner.id, 'user_id': self.ani.id})
        person.with_user(self.ani).parent_id = other
        self.assertEqual((self.partner.user_id, other.user_id), (self.ani, self.env['res.users']))
        self.assertIn('PT Tempat Baru', self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', person.id), ('kind', '=', 'company')]).summary)

    def test_merging_keeps_the_protection(self):
        twin = self.env['res.partner'].create({'name': 'PT Dilindungi Uji Dua', 'is_company': True, 'user_id': self.budi.id, 'customer_rank': 1})
        self.invoice(partner=twin)
        wizard = self.env['partner.safe.merge.wizard'].create({'partner_a_id': self.partner.id, 'partner_b_id': twin.id, 'survivor_id': self.partner.id})
        wizard._do_merge(self.partner.sudo(), twin.sudo())
        self.assertEqual((self.live().mapped('basis'), self.partner.user_id), (['buy'], self.ani))
        self.assertIn('Budi', self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', self.partner.id), ('kind', '=', 'merged')], limit=1).summary)

    def test_search_and_settings_screen(self):
        self.invoice()
        self.assertIn(self.partner, self.env['res.partner'].with_user(self.budi).search([('is_protected', '=', True)]))
        self.assertNotIn(self.partner, self.env['res.partner'].search([('is_protected', '=', False)]))
        with Form(self.control) as form:
            form.protect_quote_days = 7
        with Form(self.partner.with_user(self.ani)) as form:
            form.website = 'https://contoh.test'
