from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .refund_common import RefundCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundApproval(RefundCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        finance = 'base.group_user,base.group_partner_manager,account.group_account_user'
        cls.boss = new_test_user(cls.env, 'dana_penyetuju', finance)
        cls.chief = new_test_user(cls.env, 'dana_direktur', 'base.group_user,account.group_account_readonly')
        cls.admin = new_test_user(cls.env, 'dana_admin', finance + ',base.group_system,account.group_account_manager,clickerp_approvals.group_approval_manager,clickerp_money_control.group_money_verifier')
        cls.Rule, cls.Approval = cls.env['clickerp.refund.rule'], cls.env['clickerp.approval.request']
        for name, users in (('small', cls.boss), ('medium', cls.boss), ('large', cls.boss | cls.chief), ('risky', cls.chief)):
            cls._category(name).approver_ids = [(5, 0, 0), *((0, 0, {'user_id': user.id, 'sequence': index}) for index, user in enumerate(users))]
        cls.company.money_approval_days = 2

    @classmethod
    def _category(cls, name):
        return cls.env.ref(f'clickerp_money_control.approval_category_{name}')

    # ------------------------------------------------------------------ bahan
    def _review(self, move=None, contact=None, amount='', **values):
        """Pengajuan pelanggan yang sudah Ditinjau, dengan rekening asal."""
        request = self._draft(contact or self.contact_a, move or self._credit(self.andal), amount=amount, **values)
        self.assertFalse(self._send(request))
        return request

    def _ask(self, request, user=None):
        request.with_user(user or self.staff).action_request_approval()
        return request.sudo()._approval_requests()[:1]

    def _new_account(self, move=None):
        request = self._draft(self.contact_a, move or self._credit(self.andal), dest='new', bank='Bank Lain', number='777888999', holder=self.andal.name, dest_reason='Rekening lama ditutup')
        self._files(request, 'account')
        self.assertFalse(self._send(request))
        return request

    def _paid_invoice(self, amount=400_000, paid=None, label='BAYAR'):
        invoice = self._inv(self.andal, amount)
        line = self._in(paid or amount, f'{label} {invoice.name}', account_number='1112223334', partner_name=self.andal.name)
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        return invoice

    def _note(self, invoice, amount=None):
        note = invoice._reverse_moves([{'invoice_date': invoice.invoice_date, 'date': invoice.date}])
        if amount:
            note.invoice_line_ids.price_unit = amount
        note.action_post()
        return note

    # ------------------------------------------------------------------ alur biasa
    def test_small_refund_needs_one_other_person(self):
        request = self._review()
        approval = self._ask(request)
        self.assertEqual((request.state, approval.approver_ids.user_id, approval.state), ('approval', self.boss, 'pending'))
        self.assertIn('250', approval.reason)
        self.assertIn('3334', approval.reason)
        self.assertIn('Diterima di bank', approval.reason)
        self.assertIn(self.staff.name, approval.reason)
        self.assertNotIn('1112223334', approval.reason)
        approval.with_user(self.boss).action_approve()
        self.assertEqual((request.state, request.approved_amount), ('approved', 250_000))
        self.assertTrue(request.approved_at)
        event = self.Event.search([('action', '=', 'approval_granted')], limit=1)
        self.assertIn(self.boss.name, event.summary)
        self.assertFalse(self.Event._verify(self.company))

    def test_large_refund_goes_manager_then_director(self):
        approval = self._ask(self._big())
        self.assertEqual(approval.approver_ids.filtered(lambda a: a.status == 'pending').user_id, self.boss)
        self.assertEqual(approval.approval_minimum, 2)
        approval.with_user(self.boss).action_approve()
        self.assertEqual(approval.state, 'pending')
        approval.with_user(self.chief).action_approve()
        self.assertEqual(approval.state, 'approved')

    def _big(self):
        """Di atas batas tanpa bukti rekening, jadi bukti rekeningnya diperiksa pemeriksa dulu."""
        request = self._draft(self.contact_a, self._credit(self.andal, 60_000_000))
        self._files(request, 'account')
        self._send(request)
        request.evidence_ids.with_user(self.checker).action_accept()
        return request

    def test_high_risk_adds_the_director(self):
        request = self._draft(self.contact_a, self._credit(self.andal), dest='new', bank='Bank', number='123456789', holder='Orang Lain', dest_reason='Titip')
        self._files(request, 'account', 'identity')
        self._send(request)
        request.evidence_ids.with_user(self.checker).action_accept()
        approval = self._ask(request)
        self.assertEqual(approval.approver_ids.user_id, self.boss | self.chief)
        approval.with_user(self.boss).action_approve()
        self.assertEqual(request.state, 'approval', 'penyetuju tambahan belum memutuskan')
        approval.with_user(self.chief).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_no_matching_rule_means_no_payment(self):
        request = self._review()
        self.Rule.search([]).active = False
        with self.assertRaises(UserError):
            self._ask(request)
        self.assertEqual(request.state, 'review')

    def test_rule_without_approver_is_refused(self):
        self._category('small').approver_ids.unlink()
        with self.assertRaises(UserError):
            self._ask(self._review())

    # ------------------------------------------------------------------ pemisahan tugas
    def test_requester_never_approves_even_as_administrator(self):
        self._category('small').approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.admin.id})]
        request = self._review()
        with self.assertRaises(UserError):
            self._ask(request, self.admin)
        approval = self._ask(request, self.staff)
        approval.with_user(self.admin).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_force_approve_is_never_possible(self):
        request = self._review()
        approval = self._ask(request, self.staff)
        with self.assertRaises(UserError):
            approval.with_user(self.admin).action_force_approve()
        self.assertEqual((approval.state, request.state), ('pending', 'approval'))

    def test_delegating_back_to_the_requester_fails(self):
        self._category('small').allow_delegation = True
        approval = self._ask(self._review())
        wizard = self.env['clickerp.approval.delegate'].with_user(self.boss).create({'request_id': approval.id, 'user_id': self.staff.id, 'reason': 'x'})
        with self.assertRaises(UserError):
            wizard.action_delegate()

    def test_account_proof_is_for_the_appointed_checker(self):
        request = self._new_account()
        proof = request.evidence_ids
        with self.assertRaises(AccessError):
            proof.with_user(self.staff).action_accept()
        proof.with_user(self.checker).action_accept()
        self.assertEqual(request.state, 'review')
        with self.assertRaises(UserError, msg='pemeriksa rekening tidak meminta persetujuannya'):
            self._ask(request, self.checker)
        self._category('small').approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.checker.id})]
        with self.assertRaises(UserError, msg='pemeriksa rekening tidak menyetujui'):
            self._ask(request, self.staff)
        self.company.money_checker_may_approve = True
        self._ask(request, self.staff).with_user(self.checker).action_approve()
        self.assertEqual(request.state, 'approved')

    # ------------------------------------------------------------------ isi terkunci
    def test_partial_approval(self):
        request = self._review()
        for bad in (0, -1, 250_001):
            with self.assertRaises(Exception), self.env.cr.savepoint():
                request.with_user(self.staff).approved_amount = bad
                self.env.flush_all()
        request.with_user(self.staff).approved_amount = 100_000
        self._ask(request).with_user(self.boss).action_approve()
        self.assertEqual((request.approved_amount, sum(request.hold_ids.mapped('amount'))), (100_000, 100_000))
        with self.assertRaises(UserError):
            request.with_user(self.staff).approved_amount = 90_000

    def test_any_change_voids_the_approval(self):
        request = self._review()
        approval = self._ask(request)
        request.sudo().approved_amount = 200_000        # nominal turun pun harus dinilai lagi
        with self.assertRaises(UserError):
            approval.with_user(self.boss).action_approve()

    def test_withdraw_returns_to_review_and_frees_the_money(self):
        request = self._review()
        approval = self._ask(request)
        approval.with_user(self.boss).action_approve()
        request.with_user(self.staff).action_withdraw_approval()
        self.assertEqual((request.state, approval.state, bool(request.hold_ids), request.approved_at), ('review', 'cancel', False, False))
        self.assertNotEqual(self._ask(request), approval)

    def test_cancelling_the_approval_itself_does_not_strand_the_request(self):
        request = self._review()
        approval = self._ask(request)
        approval.with_user(self.staff).action_cancel()
        self.assertEqual((request.state, bool(request.hold_ids)), ('review', False))
        with self.assertRaises(UserError):
            approval.with_user(self.staff).action_draft()

    def test_refusal_goes_back_to_finance_not_to_the_customer(self):
        request = self._review()
        approval = self._ask(request)
        mails = self.env['mail.mail'].sudo().search_count([])
        approval.with_user(self.boss).action_refuse('Rekening perlu dicek lagi')
        self.assertEqual((request.state, bool(request.hold_ids), request.customer_message), ('review', False, False))
        self.assertIn('Rekening perlu dicek lagi', request.internal_note)
        self.assertFalse(self.env['mail.mail'].sudo().search([('email_to', 'like', 'dana@andalan.example')], order='id desc', limit=1).filtered(lambda m: 'dicek lagi' in (m.body_html or '')))
        self.assertGreaterEqual(self.env['mail.mail'].sudo().search_count([]), mails)
        with self.assertRaises(UserError):
            approval.with_user(self.boss).action_withdraw()

    # ------------------------------------------------------------------ uang yang sama
    def test_invoice_and_its_credit_note_are_the_same_money(self):
        invoice = self._paid_invoice()
        first = self._review(invoice, type=self._type('cancel_full').id)
        self.assertEqual(first.fund_state, 'note')
        with self.assertRaises(UserError, msg='belum ada nota kredit'):
            self._ask(first)
        note = self._note(invoice)
        self.assertEqual((first.fund_state, first.available_amount), ('ready', 400_000))
        second = self._review(note, type=self._type('cancel_full').id)
        self._ask(first)
        with self.assertRaises(UserError) as caught:
            self._ask(second)
        self.assertIn(first.name, str(caught.exception))
        first.with_user(self.staff).action_withdraw_approval()
        self._ask(second)

    def test_credit_note_never_exceeds_the_money_received(self):
        """Faktur 400 ribu baru dibayar 150 ribu lalu dibatalkan penuh: yang bisa kembali 150 ribu."""
        invoice = self._paid_invoice(paid=150_000)
        request = self._review(invoice, type=self._type('cancel_full').id)
        self._note(invoice)
        self.assertEqual(request.available_amount, 150_000)

    def test_two_credit_notes_share_one_limit(self):
        invoice = self._paid_invoice()
        notes = self._note(invoice, 300_000) | self._note(invoice, 300_000)
        first, second = (self._review(note, type=self._type('partial').id) for note in notes)
        self._ask(first)
        self.assertEqual(second.available_amount, 100_000)
        with self.assertRaises(UserError):
            self._ask(second)
        second.with_user(self.staff).approved_amount = 100_000
        self._ask(second)

    def test_credit_note_without_money_is_worth_nothing(self):
        note = self.env['account.move'].create({'move_type': 'out_refund', 'partner_id': self.andal.id, 'invoice_date': self.today, 'invoice_line_ids': [(0, 0, {'name': 'Diskon', 'price_unit': 50_000, 'tax_ids': [(5,)]})]})
        note.action_post()
        self.assertNotIn(note, [item['move'] for item in self.contact_a._sources()])

    def test_unproven_payment_is_not_money(self):
        """Pembayaran yang dicatat tetapi belum ada di mutasi bank."""
        payment = self.env['account.payment'].create({'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': self.andal.id, 'amount': 80_000, 'journal_id': self.journal.id})
        payment.action_post()
        self.assertNotIn(payment.move_id, [item['move'] for item in self.contact_a._sources()])

    def test_money_used_elsewhere_blocks_the_approval(self):
        move = self._credit(self.andal)
        request = self._review(move)
        approval = self._ask(request)
        invoice = self._inv(self.andal, 200_000)
        (self._recv(invoice) | move.line_ids.filtered(lambda aml: aml.account_id.account_type == 'asset_receivable')).reconcile()
        self.assertEqual(request.fund_state, 'short')
        with self.assertRaises(UserError):
            approval.with_user(self.boss).action_approve()
        self.Request._cron_watch()
        self.assertTrue(request.activity_ids.filtered(lambda a: 'kurang' in (a.summary or '').lower()))
        before = len(request.activity_ids)
        self.Request._cron_watch()
        self.assertEqual(len(request.activity_ids), before, 'dikabari sekali saja')

    def test_database_refuses_overbooking(self):
        from psycopg2.errors import CheckViolation
        request = self._review()
        self._ask(request)
        with self.assertRaises(CheckViolation), self.env.cr.savepoint():
            self.env.cr.execute('UPDATE clickerp_refund_anchor SET reserved = ceiling + 1 WHERE id = %s', [request.hold_ids.anchor_id.id])

    def test_closing_frees_the_money(self):
        request = self._review()
        self._ask(request)
        anchor = request.hold_ids.anchor_id
        self.assertEqual(anchor.reserved, 250_000)
        request._portal_cancel()
        self.assertEqual((anchor.reserved, request.sudo()._approval_requests()[:1].state), (0, 'cancel'))

    # ------------------------------------------------------------------ eskalasi
    def _age(self, approval, days):
        approval.approver_ids.sudo().filtered(lambda a: a.status == 'pending').asked_at = fields.Datetime.now() - timedelta(days=days)

    def test_slow_approver_is_reminded_then_replaced(self):
        Employee = self.env['hr.employee']
        above = Employee.create({'name': 'Direktur', 'user_id': self.chief.id})
        Employee.create({'name': 'Penyetuju', 'user_id': self.boss.id, 'parent_id': above.id})
        approval = self._ask(self._review())
        told = lambda: self.env['mail.notification'].sudo().search_count([('res_partner_id', '=', self.boss.partner_id.id)])      # noqa: E731
        self._age(approval, 1)
        before = told()
        self.Request._cron_watch()
        self.assertEqual(told(), before)
        self._age(approval, 3)
        self.Request._cron_watch()
        self.Request._cron_watch()
        self.assertEqual((told(), approval.approver_ids.user_id), (before + 1, self.boss), 'diingatkan sekali')
        self._age(approval, 5)
        self.Request._cron_watch()
        self.assertEqual(approval.approver_ids.user_id, self.chief)
        self.assertTrue(self.Event.search([('action', '=', 'approval_escalated')]))

    # ------------------------------------------------------------------ aturan
    def test_rule_changes_are_recorded(self):
        rule = self.Rule.search([], limit=1).with_user(self.manager)
        rule.max_amount = 7_000_000
        event = self.Event.search([('action', '=', 'rule_changed')], limit=1)
        self.assertEqual(event.user_id, self.manager)
        with self.assertRaises(AccessError):
            rule.with_user(self.staff).max_amount = 1

    def test_finance_manager_sets_approvers_without_approval_rights(self):
        rule = self.env.ref('clickerp_money_control.refund_rule_small')
        wizard = self.env['clickerp.refund.approvers'].with_user(self.manager).browse(rule.with_user(self.manager).action_open_approvers()['res_id'])
        self.assertEqual(wizard.line_ids.user_id, self.boss)
        wizard.write({'mode': 'order', 'line_ids': [(5, 0, 0), (0, 0, {'user_id': self.chief.id, 'sequence': 2}), (0, 0, {'user_id': self.boss.id, 'sequence': 1})]})
        wizard.action_confirm()
        category = self._category('small')
        self.assertEqual((category.approver_ids.sorted('sequence').mapped('user_id.id'), category.sequential, category.approval_minimum), ([self.boss.id, self.chief.id], True, 2))
        with self.assertRaises(AccessError):
            rule.with_user(self.staff).action_open_approvers()

    def test_rules_cannot_reach_other_approval_categories(self):
        other = self.env['clickerp.approval.category'].create({'name': 'Kategori Lain'})
        with self.assertRaises(ValidationError):
            self.Rule.with_user(self.manager).create({'name': 'Nakal', 'category_id': other.id})
        with self.assertRaises(AccessError):
            other.with_user(self.admin).is_refund = True
        fresh = self.Rule.with_user(self.manager).create({'name': 'Aturan Baru'})
        self.assertTrue(fresh.sudo().category_id.is_refund)
        self.assertEqual(fresh.approver_names, 'Belum diisi')

    def test_employee_account_is_high_risk(self):
        account = self.env['res.partner.bank'].create({'account_number': '4445556667', 'partner_id': self.seller.partner_id.id})
        self.env['hr.employee'].create({'name': 'Karyawan Uji', 'bank_account_ids': [(6, 0, account.ids)]})
        request = self._draft(self.contact_a, self._credit(self.andal), dest='new', bank='Bank', number='444-555-6667', holder=self.andal.name, dest_reason='x')
        self.assertEqual(request.risk, 'high')
        self.assertIn('Karyawan Uji', request.risk_note)

    def test_other_companys_rules_do_not_apply(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Aturan Lain'})
        self.Rule.search([]).company_id = other
        with self.assertRaises(UserError):
            self._ask(self._review())

    def test_overdue_invoices_are_shown_not_deducted(self):
        self._inv(self.andal, 90_000, due=self.today - timedelta(days=30))
        request = self._review()
        self.assertIn('lewat tempo', request.warning_text)
        self.assertEqual(request.available_amount, 250_000)

    def test_portal_shows_progress_without_names(self):
        request = self._review()
        approval = self._ask(request)
        self.assertEqual(request._portal_state()[0], 'Ditinjau')
        approval.with_user(self.boss).action_approve()
        self.assertEqual(request._portal_state()[0], 'Disetujui')
        self.assertNotIn(self.boss.name, str(request._timeline()))

