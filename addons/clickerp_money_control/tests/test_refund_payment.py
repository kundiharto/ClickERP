from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger
from odoo.tools.binary import BinaryBytes

from .refund_common import PDF, ApprovalCommon, picture


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundPayment(ApprovalCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        finance = 'base.group_user,base.group_partner_manager,account.group_account_user'
        cls.payer = new_test_user(cls.env, 'dana_pelaksana', finance + ',clickerp_money_control.group_money_payer')
        cls.payer2 = new_test_user(cls.env, 'dana_pelaksana2', finance + ',clickerp_money_control.group_money_payer')
        cls.ref = 0

    # ------------------------------------------------------------------ bahan
    def _approved(self, move=None, amount=None, **values):
        request = self._review(move, **values)
        if amount:
            request.with_user(self.staff).approved_amount = amount
        self._ask(request).with_user(self.boss).action_approve()
        return request

    def _start(self, request, user=None):
        action = request.with_user(user or self.payer).action_pay()
        return self.env['clickerp.refund.confirm'].with_user(user or self.payer).browse(action['res_id'])

    def _confirm(self, wizard, ref=None, proof=None, **values):
        type(self).ref += 1
        wizard.write({'bank_date': self.today, 'bank_reference': ref or f'TRX{self.ref:06d}', 'proof_name': 'bukti.png', 'proof': BinaryBytes(proof or picture((9, self.ref % 250, wizard.id % 250))), **values})
        return wizard.action_confirm()

    def _paid(self, *args, **kwargs):
        request = self._approved(*args, **kwargs)
        self._confirm(self._start(request))
        return request

    def _payment(self, request):
        return request.sudo().disbursement_ids.filtered(lambda d: d.phase != 'failed').payment_id

    def _bank_out(self, request, amount=None, account='1112223334'):
        """Mutasi keluar yang dicocokkan dengan pembayaran pengajuan ini."""
        payment = self._payment(request)
        line = self._in(-(amount or payment.amount), f'TRF {request.name}', day=self.today, account_number=account)
        out = payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.outstanding_account_id)
        line.with_user(self.staff).clickerp_reconcile([{'aml_id': out.id}])
        return line

    def _open(self, move):
        return sum(move.line_ids.filtered(lambda aml: aml.account_id.account_type in ('asset_receivable', 'liability_payable')).mapped('amount_residual'))

    # ------------------------------------------------------------------ membayar
    def test_pay_book_and_settle(self):
        move = self._credit(self.andal)
        request = self._approved(move)
        wizard = self._start(request)
        self.assertEqual((request.state, request.disbursement_ids.payer_id), ('paying', self.payer))
        self.assertIn('1112223334', wizard.account_text)
        self.assertTrue(self.Event.search([('action', '=', 'account_opened'), ('user_id', '=', self.payer.id)]))
        self.assertFalse(request.disbursement_ids.payment_id, 'belum ada jurnal sebelum uangnya benar-benar dikirim')
        self._confirm(wizard, ref='TRX-ABC')
        payment = self._payment(request)
        self.assertEqual((request.state, request.outcome, payment.amount, payment.partner_type, payment.payment_type, payment.state), ('paid', 'waiting', 250_000, 'customer', 'outbound', 'paid'))
        self.assertEqual((self._open(move), self._open(payment.move_id)), (0, 0))
        self.assertFalse(request.hold_ids)
        self.assertEqual(sum(payment.move_id.line_ids.mapped('balance')), 0)
        self.assertIn('TRX-ABC', self.Event.search([('action', '=', 'refund_paid')], limit=1).summary)
        self.assertFalse(self.Event._verify(self.company))

    def test_deposit_is_settled_without_a_credit_note(self):
        line = self._in(750_000, 'TRF', day=self.today, account_number='5556667778', partner_name=self.andal.name)
        request = self._draft(self.contact_a)
        self._files(request, 'transfer', 'account', 'identity')
        self._send(request)
        wizard = self.env['clickerp.refund.link'].with_user(self.staff).browse(request.with_user(self.staff).action_link()['res_id'])
        wizard.action_confirm()
        self.assertTrue(request.dest_origin, 'nomor yang diketik pelanggan sama dengan rekening pengirim menurut bank')
        self._owner(request.fund_case_id.with_user(self.staff), self.andal, treatment='deposit')
        request.evidence_ids.with_user(self.checker).action_accept()
        approval = self._ask(request)
        for user in (self.boss, self.chief):
            approval.with_user(user).action_approve()
        self._confirm(self._start(request))
        self.assertEqual(self._payment(request).destination_account_id, self.deposit)
        self.assertEqual((request.fund_case_id.state, self._balances(self.deposit)), ('closed', [0]))
        self.assertFalse(self.env['account.move'].search([('move_type', '=', 'out_refund'), ('partner_id', '=', self.andal.id)]))

    def test_partial_refund_leaves_the_rest_refundable(self):
        move = self._credit(self.andal)
        self._paid(move, amount=100_000)
        self.assertEqual(self._open(move), -150_000)
        item = next(item for item in self.contact_a._sources() if item['move'] == move)
        self.assertEqual((item['amount'], item['busy']), (150_000, ''))
        self.assertEqual(self._paid(move).state, 'paid')
        self.assertNotIn(move, [item['move'] for item in self.contact_a._sources()])

    def test_credit_note_is_settled(self):
        invoice = self._paid_invoice()
        note = self._note(invoice)
        request = self._paid(invoice, type=self._type('cancel_full').id)
        self.assertEqual((self._open(note), request.state), (0, 'paid'))
        self.assertEqual(self.Request._limit(note, self.andal), 0)

    def test_foreign_currency_goes_back_in_the_same_currency(self):
        """Diterima saat kurs 2, dikembalikan saat kurs 4: pelanggan menerima jumlah yang sama, selisih kursnya dibukukan."""
        euro = self.env.ref('base.EUR') if self.company.currency_id != self.env.ref('base.EUR') else self.env.ref('base.USD')
        euro.active = True
        euro.rate_ids.unlink()
        self.env['res.currency.rate'].create([{'currency_id': euro.id, 'name': day, 'rate': rate, 'company_id': self.company.id} for day, rate in (('2020-01-01', 2), (self.today - timedelta(days=10), 4))])
        journal = self.env['account.journal'].create({'name': 'Bank Valas Uji', 'code': 'BVU', 'type': 'bank', 'currency_id': euro.id})
        line = self.Line.create({'journal_id': journal.id, 'date': self.today - timedelta(days=30), 'payment_ref': 'VALAS', 'amount': 100, 'account_number': '1112223334', 'partner_name': self.andal.name})
        self._owner(self._case(line), self.andal, treatment='credit')
        request = self._paid(line.move_id)
        payment = self._payment(request)
        self.assertEqual((request.currency_id, payment.currency_id, payment.amount, payment.journal_id), (euro, euro, 100, journal))
        self.assertEqual((self._open(line.move_id), self._open(payment.move_id)), (0, 0))
        lines = (line.move_id | payment.move_id).line_ids
        exchange = (lines.matched_debit_ids | lines.matched_credit_ids).exchange_move_id
        self.assertEqual((sum(self._recv(line.move_id).mapped('balance')), sum(self._recv(payment.move_id).mapped('balance'))), (-50, 25))
        self.assertTrue(exchange and all(self.company.currency_id.is_zero(sum(move.line_ids.mapped('balance'))) for move in exchange))
        self.assertEqual(round(sum(exchange.line_ids.filtered(lambda aml: aml.account_id.account_type != 'asset_receivable').mapped('balance')), 2), -25)

    def test_customer_cannot_cancel_while_being_paid(self):
        request = self._approved()
        self._start(request)
        with self.assertRaises(UserError):
            request._portal_cancel()
        self._confirm(self._start(request))
        with self.assertRaises(UserError):
            request._portal_cancel()

    # ------------------------------------------------------------------ siapa yang membayar
    def test_only_the_appointed_payer(self):
        request = self._approved()
        for user in (self.staff, self.other, self.manager):
            with self.assertRaises(AccessError):
                request.with_user(user).action_pay()

    def test_requester_approver_and_checker_never_pay(self):
        group = self.env.ref('clickerp_money_control.group_money_payer')
        for user in (self.staff, self.boss, self.checker, self.admin):
            user.group_ids = [(4, group.id)]
        request = self._approved()
        for user in (self.staff, self.boss):
            with self.assertRaises(UserError, msg=user.name):
                request.with_user(user).action_pay()
            self.assertFalse(request.with_user(user).can_pay)
        self.assertTrue(request.with_user(self.payer).can_pay)
        checked = self._new_account(self._credit(self.andal, label='LAIN'))
        checked.evidence_ids.with_user(self.checker).action_accept()
        self._ask(checked).with_user(self.boss).action_approve()
        with self.assertRaises(UserError):
            checked.with_user(self.checker).action_pay()
        self._start(request, self.admin)

    def test_second_payer_is_told_who_is_paying(self):
        request = self._approved()
        wizard = self._start(request)
        with self.assertRaises(UserError) as caught:
            request.with_user(self.payer2).action_pay()
        self.assertIn(self.payer.name, str(caught.exception))
        with self.assertRaises(UserError):
            self._confirm(self.env['clickerp.refund.confirm'].with_user(self.payer2).create({'disbursement_ids': [(6, 0, request.disbursement_ids.ids)]}))
        self.assertEqual(self._start(request).disbursement_ids, wizard.disbursement_ids, 'pelaksana yang sama melanjutkan percobaan yang sama')

    def test_database_refuses_two_active_attempts(self):
        request = self._approved()
        self._start(request)
        with self.assertRaises(UniqueViolation), self.env.cr.savepoint(), mute_logger('odoo.sql_db'):
            self.env['clickerp.refund.disbursement'].sudo().create({'request_id': request.id, 'payer_id': self.payer.id, 'journal_id': self.journal.id})

    def test_paying_needs_the_current_approval(self):
        request = self._approved()
        request.sudo().dest_holder = 'Orang Lain'
        with self.assertRaises(UserError):
            self._start(request)

    def test_money_gone_blocks_the_start(self):
        move = self._credit(self.andal)
        request = self._approved(move)
        invoice = self._inv(self.andal, 200_000)
        (self._recv(invoice) | self._recv(move)).reconcile()
        with self.assertRaises(UserError):
            self._start(request)
        self.assertEqual(request.state, 'approved')

    def test_credit_being_paid_out_cannot_be_used_elsewhere(self):
        move = self._credit(self.andal)
        self._start(self._approved(move))
        invoice = self._inv(self.andal, 200_000)
        with self.assertRaises(UserError):
            (self._recv(invoice) | self._recv(move)).reconcile()

    # ------------------------------------------------------------------ bukti
    def test_proof_and_reference_are_required(self):
        wizard = self._start(self._approved())
        for missing in ({'bank_reference': ' '}, {'proof': False}, {'bank_date': False}, {'bank_date': self.today + timedelta(days=1)}, {'proof': BinaryBytes(b'<html>')}):
            with self.assertRaises(UserError, msg=str(missing)), self.env.cr.savepoint():
                self._confirm(wizard, **missing) if 'proof' not in missing else (wizard.write({'bank_date': self.today, 'bank_reference': 'X1', **missing}), wizard.action_confirm())

    def test_one_proof_for_one_payment(self):
        proof = picture((1, 1, 1))
        first = self._approved()
        self._confirm(self._start(first), proof=proof)
        second = self._approved(self._credit(self.andal, 10_000, label='LAIN'))
        with self.assertRaises(UserError) as caught:
            self._confirm(self._start(second), proof=proof)
        self.assertIn(first.name, str(caught.exception))

    def test_one_reference_for_one_payment(self):
        self._confirm(self._start(self._approved()), ref='FT 77/01')
        second = self._approved(self._credit(self.andal, 10_000, label='LAIN'))
        with self.assertRaises(UserError):
            self._confirm(self._start(second), ref='ft7701')

    def test_customer_cannot_upload_a_payment_proof(self):
        request = self._draft(self.contact_a)
        with self.assertRaises(UserError):
            request._add_file('payment', 'palsu.pdf', PDF)

    # ------------------------------------------------------------------ gagal
    def _fail(self, request, user, reason='Rekening tujuan ditolak bank'):
        wizard = self.env['clickerp.refund.fail'].with_user(user).browse(request.with_user(user).action_pay_failed()['res_id'])
        wizard.reason = reason
        return wizard.action_confirm()

    def test_failure_before_booking_allows_a_new_attempt(self):
        request = self._approved()
        self._start(request)
        with self.assertRaises(UserError):
            self._fail(request, self.payer, reason=' ')
        self._fail(request, self.payer)
        self.assertEqual((request.state, request.disbursement_ids.phase, bool(request.hold_ids)), ('approved', 'failed', True))
        self._confirm(self._start(request, self.payer2))
        self.assertEqual((request.state, len(request.disbursement_ids)), ('paid', 2))

    def test_failure_after_booking_reverses_the_books(self):
        move = self._credit(self.andal)
        request = self._paid(move)
        payment = self._payment(request)
        with self.assertRaises((UserError, AccessError)):
            self._fail(request, self.payer)
        self._fail(request, self.manager)
        self.assertEqual((request.state, payment.state, self._open(move), sum(request.hold_ids.mapped('amount'))), ('approved', 'canceled', -250_000, 250_000))

    def test_failure_is_refused_once_the_bank_shows_it(self):
        request = self._paid()
        self._bank_out(request)
        with self.assertRaises(UserError):
            self._fail(request, self.manager)

    def test_payment_cannot_be_undone_behind_the_request(self):
        payment = self._payment(self._paid())
        for call in ('action_draft', 'action_cancel', 'action_reject'):
            with self.assertRaises(UserError, msg=call), self.env.cr.savepoint():
                getattr(payment.with_user(self.manager), call)()
        with self.assertRaises(UserError), self.env.cr.savepoint():
            payment.move_id.with_user(self.manager).button_draft()

    # ------------------------------------------------------------------ mutasi bank
    def test_done_only_after_the_bank_shows_it(self):
        request = self._paid()
        self.assertEqual(request.outcome, 'waiting')
        line = self._bank_out(request)
        self.assertEqual((request.outcome, bool(request.closed_at)), ('done', True))
        self.assertTrue(self.Event.search([('action', '=', 'refund_matched')]))
        line.with_user(self.staff).clickerp_undo()
        self.assertEqual((request.outcome, request.closed_at), ('waiting', False))
        self.assertTrue(self.Event.search([('action', '=', 'refund_unmatched')]))

    def test_different_amount_or_account_is_a_mismatch(self):
        request = self._paid()
        self._bank_out(request, amount=200_000)
        self.assertEqual(request.outcome, 'mismatch')
        self.assertIn('200', request.outcome_note)
        self.assertTrue(request.activity_ids)
        other = self._paid(self._credit(self.andal, 30_000, label='LAIN'))
        self._bank_out(other, account='9990001112')
        self.assertEqual(other.outcome, 'mismatch')

    def test_bank_fee_is_not_a_mismatch(self):
        request = self._paid()
        payment = self._payment(request)
        line = self._in(-252_500, 'TRF + BIAYA', day=self.today)
        fee = self.env['account.account'].create({'code': '998809', 'name': 'Biaya Bank Uji', 'account_type': 'expense'})
        line.clickerp_reconcile([{'aml_id': payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.outstanding_account_id).id}], {'account_id': fee.id, 'label': 'Biaya'})
        self.assertEqual(request.outcome, 'done')

    def test_undoing_the_settlement_does_not_free_the_money(self):
        """Pelunasan kreditnya dibatalkan setelah dibayar: kreditnya terbuka lagi, tetapi uangnya sudah keluar."""
        move = self._credit(self.andal)
        request = self._paid(move)
        self._recv(move).remove_move_reconcile()
        self.assertEqual(self.Request._limit(move, self.andal), 0)
        self.assertNotIn(move, [item['move'] for item in self.contact_a._sources()])
        self._bank_out(request)
        self.assertEqual(request.outcome, 'mismatch')

    def test_late_bank_line_reminds_the_owner(self):
        request = self._paid()
        request.sudo().paid_at -= timedelta(days=10)
        request.sudo().activity_ids.unlink()
        self.Request._cron_watch()
        self.assertTrue(request.activity_ids)

    # ------------------------------------------------------------------ berkas bank
    def test_through_the_bank_file(self):
        requests = self._approved() | self._approved(self._credit(self.andal, 40_000, label='LAIN'))
        for request in requests:
            self._start(request).action_bank_file()
        payments = requests.disbursement_ids.payment_id
        self.assertEqual((set(requests.mapped('state')), set(payments.mapped('state')), payments.partner_bank_id.account_number), ({'paying'}, {'paid'}, '1112223334'))
        self.assertFalse(payments.partner_bank_id.allow_out_payment, 'rekeningnya tidak ditandai tepercaya diam-diam')
        batch = self.env['account.batch.payment'].with_user(self.payer).browse(payments.with_user(self.payer).action_clickerp_create_batch()['res_id'])
        with self.assertRaises(UserError, msg='berkasnya belum dibuat'):
            batch.action_refund_confirm()
        batch.export_format = 'csv'
        batch.sudo().state = 'sent'
        wizard = self.env['clickerp.refund.confirm'].with_user(self.payer).browse(batch.action_refund_confirm()['res_id'])
        self.assertEqual(wizard.disbursement_ids, requests.sudo().disbursement_ids)
        proof = picture((7, 7, 7))
        self._confirm(wizard, ref='BATCH-1', proof=proof)
        self.assertEqual(set(requests.mapped('state')), {'paid'})
        single = self._approved(self._credit(self.andal, 5_000, label='LAGI'))
        with self.assertRaises(UserError, msg='bukti batch tidak bisa dipakai pembayaran lain'):
            self._confirm(self._start(single), proof=proof)

    def test_bank_line_settles_an_unconfirmed_bank_file(self):
        """Mutasi bank bukti terkuat: tidak perlu menunggu orang mengunggah bukti."""
        request = self._approved()
        self._start(request).action_bank_file()
        self._bank_out(request)
        self.assertEqual((request.state, request.outcome), ('paid', 'done'))

    # ------------------------------------------------------------------ di luar pengajuan
    def _outside(self):
        payment = self.env['account.payment'].with_user(self.staff).create({'payment_type': 'outbound', 'partner_type': 'customer', 'partner_id': self.andal.id, 'amount': 12_000, 'journal_id': self.journal.id})
        payment.action_post()
        return payment

    def test_old_way_policy(self):
        domain = [('action', '=', 'outside_request')]
        self.company.money_refund_policy = 'off'
        self._outside()
        self.assertFalse(self.Event.search(domain))
        self.company.money_refund_policy = 'warn'
        self._outside()
        self.assertEqual(self.Event.search(domain).user_id, self.staff)
        self.company.money_refund_policy = 'required'
        with self.assertRaises(UserError):
            self._outside()
        self.assertEqual(self._paid().state, 'paid', 'pembayaran dari pengajuan tidak ikut ditolak')

    def test_money_already_out_is_never_refused(self):
        self.company.money_refund_policy = 'required'
        move = self._credit(self.andal)
        line = self._in(-250_000, 'TRF LANGSUNG', day=self.today)
        line.with_user(self.staff).clickerp_reconcile([{'aml_id': self._recv(move).id}])
        self.assertTrue(line.is_reconciled)
        self.assertTrue(self.Event.search([('action', '=', 'outside_request')]))

    # ------------------------------------------------------------------ salah transfer
    def test_wrong_transfer_only_goes_back_to_its_origin(self):
        line = self._in(750_000, 'TRF', day=self.today, account_number='1230001230', partner_name=self.andal.name)
        request = self._draft(self.contact_a)
        self._files(request, 'transfer', 'account', 'identity')
        self._send(request)
        wizard = self.env['clickerp.refund.link'].with_user(self.staff).browse(request.with_user(self.staff).action_link()['res_id'])
        wizard.line_id = line
        wizard.action_confirm()
        self._owner(request.fund_case_id.with_user(self.staff), self.andal, treatment='deposit')
        request.evidence_ids.with_user(self.checker).action_accept()
        with self.assertRaises(UserError):
            self._ask(request)
        self.company.money_origin_only = False
        self._ask(request)

    def test_stranger_goes_through_the_bank(self):
        case = self._case(self._in(300_000, 'TIDAK KENAL', day=self.today))
        with self.assertRaises(AccessError):
            case.with_user(self.staff).action_return_via_bank()
        wizard = self.env['clickerp.fund.note'].with_user(self.manager).browse(case.with_user(self.manager).action_return_via_bank()['res_id'])
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.note = 'Surat bank 12/XII'
        wizard.action_confirm()
        self.assertEqual((case.bank_return_note, case.state), ('Surat bank 12/XII', 'investigating'))
        self.assertEqual(self._balances(self.pool), [-300_000])
        back = self._in(-300_000, 'RETUR', day=self.today)
        back.clickerp_reconcile([{'aml_id': case.statement_line_id.move_id.line_ids.filtered(lambda aml: aml.account_id == self.pool).id}])
        self.assertEqual((case.state, self._balances(self.pool)), ('closed', [0]))

    # ------------------------------------------------------------------ paket bukti dan pelanggan
    def test_evidence_package(self):
        request = self._paid()
        self.assertTrue(any(not done for done, _title in request._package()))
        self._bank_out(request)
        self.assertTrue(all(done for done, _title in request._package()))
        html = self.env['ir.actions.report'].with_user(self.staff)._render_qweb_html('clickerp_money_control.report_refund', request.ids)[0].decode()
        for text in (request.name, self.boss.name, self.payer.name, '3334'):
            self.assertIn(text, html)
        self.assertNotIn('1112223334', html)

    def test_payment_proof_outlives_the_identity(self):
        request = self._new_account()
        request.evidence_ids.with_user(self.checker).action_accept()
        self._ask(request).with_user(self.boss).action_approve()
        self._confirm(self._start(request))
        self._bank_out(request, account='777888999')
        request.sudo().closed_at -= timedelta(days=100)
        self.Request._cron_purge()
        kept = {evidence.kind: bool(evidence.sealed) for evidence in request.sudo().evidence_ids}
        self.assertEqual(kept, {'account': False, 'payment': True})

    def test_customer_confirmation_is_optional(self):
        request = self._paid()
        self._bank_out(request)
        self.assertEqual(request.outcome, 'done')
        request._portal_received(True)
        self.assertTrue(request.received_at)
        other = self._paid(self._credit(self.andal, 30_000, label='LAIN'))
        other.sudo().activity_ids.unlink()
        other._portal_received(False)
        self.assertTrue(other.activity_ids, 'pelanggan bilang belum menerima: petugasnya dikabari')
        self.assertEqual(request._portal_state()[0], 'Dana dikirim')
        self.assertLessEqual(request.paid_at, fields.Datetime.now())

    def test_paid_transfer_claimed_again_is_flagged(self):
        """Transfer yang sama diajukan lagi setelah dikembalikan."""
        line = self._in(750_000, 'TRF', day=self.today, account_number='5556667778')
        first = self._draft(self.contact_a)
        first.sudo().write({'state': 'paid', 'source_move_id': line.move_id.id, 'submitted_at': fields.Datetime.now()})
        again = self._draft(self.contact_a)
        self.assertIn(first.name, again.risk_note)
