from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import D
from .refund_common import KEY, RefundCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundRequest(RefundCommon):

    # ------------------------------------------------------------------ uang yang bisa dipilih
    def test_only_own_proven_money_is_offered(self):
        mine, other = self._credit(self.andal), self._credit(self.bintang, account='9998887776')
        manual = self.env['account.move'].create({'move_type': 'entry', 'date': D, 'line_ids': [
            (0, 0, {'account_id': self._recv(self._inv(self.andal, 10)).account_id.id, 'partner_id': self.andal.id, 'credit': 99}),
            (0, 0, {'account_id': self.income.id, 'debit': 99})]})
        manual.action_post()
        moves = [item['move'] for item in self.contact_a._sources()]
        self.assertIn(mine, moves)
        self.assertNotIn(other, moves)
        self.assertNotIn(manual, moves, 'jurnal manual bukan bukti uang masuk')

    def test_paid_invoice_is_offered_with_what_was_paid(self):
        invoice = self._inv(self.andal, 400_000)
        self.assertNotIn(invoice, [item['move'] for item in self.contact_a._sources()])
        line = self._in(100_000, invoice.name)
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        item = next(item for item in self.contact_a._sources() if item['move'] == invoice)
        self.assertEqual((item['kind'], item['amount']), ('invoice', 100_000))

    # ------------------------------------------------------------------ mengisi
    def test_overpayment_needs_only_a_reason(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.assertEqual((request.requested_amount, request.dest_origin, request.dest_last4, request.risk, request.state), (250_000, True, '3334', 'low', 'draft'))
        self.assertFalse(request._missing_files())
        self.assertEqual(request.fund_state, 'ready')

    def test_another_customers_money_is_refused_like_unknown_money(self):
        other = self._credit(self.bintang)
        messages = []
        for source in (other.id, 99_999_999, 'abc'):
            with self.assertRaises(UserError) as caught:
                self._draft(self.contact_a, other, source=source)
            messages.append(str(caught.exception))
        self.assertEqual(len(set(messages)), 1)

    def test_amount_limits(self):
        move = self._credit(self.andal)
        for amount in ('0', '-5', '250.001', 'abc', '1e9', 'nan'):
            with self.assertRaises(UserError, msg=amount):
                self._draft(self.contact_a, move, amount=amount)
        self.assertEqual(self._draft(self.contact_a, move, amount='Rp 100.000,00').requested_amount, 100_000)

    def test_wrong_transfer_never_asks_for_an_order(self):
        request = self._draft(self.contact_a)
        self.assertEqual((request.source_kind, request.fund_state, request.available_amount, request.risk), ('none', 'waiting', 0.0, 'high'))
        self.assertEqual(request._missing_files(), ['transfer', 'account', 'identity'])

    def test_future_transfer_is_refused(self):
        with self.assertRaises(UserError):
            self._draft(self.contact_a, date=str(self.today + timedelta(days=2)))

    # ------------------------------------------------------------------ rekening tujuan
    def test_account_number_is_sealed_and_masked(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.env.flush_all()
        self.env.cr.execute('SELECT * FROM clickerp_refund_request WHERE id = %s', [request.id])
        self.assertNotIn('1112223334', str(self.env.cr.dictfetchone()))
        self.assertNotIn('1112223334', str(request.with_user(self.staff).read()))
        action = request.with_user(self.staff).action_show_account()
        self.assertIn('1112223334', action['params']['message'])
        self.assertEqual(self.Event.search([('action', '=', 'account_opened')], limit=1).user_id, self.staff)
        with self.assertRaises(AccessError):
            request.with_user(self.seller).action_show_account()

    def test_new_account_needs_reason_and_proof(self):
        move = self._credit(self.andal)
        new = {'dest': 'new', 'bank': 'Bank Lain', 'number': '777-888-999', 'holder': 'pt. andalan uji coba', 'dest_reason': 'Rekening lama ditutup'}
        for missing in ('bank', 'number', 'holder', 'dest_reason'):
            with self.assertRaises(UserError, msg=missing):
                self._draft(self.contact_a, move, **{**new, missing: ' '})
        request = self._draft(self.contact_a, move, **new)
        self.assertEqual((request.risk, request._missing_files(), request.dest_last4), ('medium', ['account'], '8999'))

    def test_someone_elses_account_is_high_risk(self):
        request = self._draft(self.contact_a, self._credit(self.andal), dest='new', bank='Bank', number='123456789', holder='Orang Lain', dest_reason='Titip')
        self.assertEqual((request.risk, request._missing_files()), ('high', ['account', 'identity']))

    def test_renaming_the_customer_does_not_make_the_account_match(self):
        """Nama mitra bisa diganti dari portal; pembandingnya nama saat diundang."""
        move = self._credit(self.andal)
        self.andal.name = 'Orang Lain'
        self.assertEqual(self._draft(self.contact_a, move, dest='new', bank='Bank', number='123456789', holder='Orang Lain', dest_reason='Titip').risk, 'high')

    def test_amount_above_limit_needs_account_proof(self):
        request = self._draft(self.contact_a, self._credit(self.andal, 6_000_000))
        self.assertEqual((request.risk, request._missing_files()), ('medium', ['account']))

    def test_unknown_origin_account_must_be_typed(self):
        move = self._credit(self.andal, account=False)
        with self.assertRaises(UserError):
            self._draft(self.contact_a, move)

    # ------------------------------------------------------------------ ganda
    def test_second_request_points_to_the_first(self):
        move = self._credit(self.andal)
        first, second = self._draft(self.contact_a, move), self._draft(self.contact_a, move)
        self.assertFalse(self._send(first))
        self.assertIn(first.name, second._submit(self._code(second), '10.0.0.1'))
        self.assertEqual(second.state, 'draft')
        self.assertIn(first.name, next(item for item in self.contact_a._sources() if item['move'] == move)['busy'])
        first._portal_cancel()
        self.assertFalse(self._send(second), 'setelah yang pertama batal, uangnya bisa diajukan lagi')

    def test_database_refuses_two_active_requests_for_the_same_money(self):
        from psycopg2.errors import UniqueViolation
        move = self._credit(self.andal)
        first, second = self._draft(self.contact_a, move), self._draft(self.contact_a, move)
        self._send(first)
        with self.assertRaises(UniqueViolation), self.env.cr.savepoint():
            self.env.cr.execute("UPDATE clickerp_refund_request SET state = 'review' WHERE id = %s", [second.id])

    def test_two_customers_claiming_the_same_transfer(self):
        first, second = self._draft(self.contact_a), self._draft(self.contact_b)
        for request in (first, second):
            self._files(request, 'transfer', 'account', 'identity')
            self.assertFalse(self._send(request))
        self.assertIn('diajukan pelanggan lain', second.risk_note)

    # ------------------------------------------------------------------ mengirim
    def test_low_risk_goes_straight_to_review(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.assertFalse(self._send(request))
        self.assertEqual(request.state, 'review')
        self.assertTrue(request.submitted_at and request.verified_at)

    def test_staff_is_told_only_after_submission(self):
        self.company.money_user_id = self.staff
        told = lambda: self.env['mail.notification'].sudo().search_count([('res_partner_id', '=', self.staff.partner_id.id)])      # noqa: E731
        before, request = told(), self._draft(self.contact_a, self._credit(self.andal))
        self.assertFalse(request.user_id or request.activity_ids)
        self.assertEqual(told(), before)
        self._send(request)
        self.assertEqual((request.user_id, request.activity_ids.user_id, told()), (self.staff, self.staff, before + 1), 'satu kabar, bukan dua')

    def test_documents_are_checked_by_a_person(self):
        request = self._draft(self.contact_a)
        self.assertTrue(self._send(request), 'berkas wajib belum ada')
        self.assertEqual(request.state, 'draft')
        self._files(request, 'transfer', 'account', 'identity')
        self.assertFalse(self._send(request))
        self.assertEqual((request.state, request.verified_at), ('submitted', False))
        files = request.evidence_ids.with_user(self.checker)
        files[0].action_accept()
        self.assertEqual(request.state, 'submitted')
        files[1:].action_accept()
        self.assertEqual(request.state, 'review')

    def test_editing_after_submission_is_refused(self):
        move = self._credit(self.andal)
        request = self._draft(self.contact_a, move)
        self._send(request)
        with self.assertRaises(UserError):
            self.Request.with_user(self.portal_a)._portal_save(self.contact_a, {'type': self._type('overpaid').id, 'source': move.id, 'amount': '1', 'reason': 'x'}, request)

    def test_status_cannot_be_written_directly(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        for user in (self.staff, self.manager):
            with self.assertRaises((UserError, AccessError)):
                request.with_user(user).write({'state': 'review'})
        with self.assertRaises(AccessError):
            self.Request.with_user(self.manager).create({'contact_id': self.contact_a.id})

    def test_customer_does_not_follow_the_internal_chatter(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self._send(request)
        self.assertNotIn(self.andal, request.message_partner_ids)
        self.assertNotIn(self.andal, request.message_ids.notified_partner_ids)
        self.assertNotIn(self.andal, request.message_ids.filtered(lambda m: 'kami terima' in (m.body or '')).author_id, 'kabar dari kami bukan tulisan pelanggan')

    def test_ai_cannot_reach_refund_records(self):
        from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _get_model
        for model in ('request', 'contact', 'evidence', 'type'):
            with self.assertRaises(ToolError):
                _get_model(self.env(user=self.manager), f'clickerp.refund.{model}')

    def test_portal_opens_only_when_ready(self):
        self.company.money_portal_state = 'closed'
        setup = lambda: self.env['clickerp.money.setup'].with_user(self.manager).create({'money_portal_state': 'trial'})      # noqa: E731
        self.env['ir.mail_server'].create({'name': 'Uji', 'smtp_host': 'smtp.contoh.example'})
        self.set_key('')
        with self.assertRaises(UserError):
            setup().action_save()
        self.set_key(KEY)
        setup().action_save()
        self.assertEqual(self.company.money_portal_state, 'trial')
        from psycopg2.errors import CheckViolation
        with self.assertRaises(CheckViolation), self.env.cr.savepoint(), mute_logger('odoo.sql_db'):
            self.company.money_otp_tries = 1000
            self.env.flush_all()

    # ------------------------------------------------------------------ petugas
    def _reply(self, request, kind, **values):
        wizard = self.env['clickerp.refund.reply'].with_user(self.staff).browse(request.with_user(self.staff)._reply(kind)['res_id'])
        wizard.write(values)
        return wizard.action_confirm()

    def test_ask_for_more_then_customer_completes(self):
        request = self._draft(self.contact_a)
        self._files(request, 'transfer', 'account', 'identity')
        self._send(request)
        request.evidence_ids.filtered(lambda e: e.kind == 'identity').with_user(self.staff).action_refuse()
        self._reply(request, 'revise', message='Foto KTP buram, mohon kirim ulang.', note='Tidak terbaca')
        self.assertEqual((request.state, request.customer_message, request._missing_files()), ('revise', 'Foto KTP buram, mohon kirim ulang.', ['identity']))
        self.assertTrue(request._portal_complete(), 'belum ada berkas penggantinya')
        request._add_file('identity', 'baru.pdf', self.pdf)
        self.assertFalse(request._portal_complete())
        self.assertEqual(request.state, 'submitted')

    def test_refusing_needs_both_reasons_and_frees_the_money(self):
        move = self._credit(self.andal)
        request = self._draft(self.contact_a, move)
        self._send(request)
        with self.assertRaises(UserError):
            self._reply(request, 'reject', note='Rekening mencurigakan')
        with self.assertRaises(UserError):
            self._reply(request, 'reject', message='Belum bisa kami proses.')
        self._reply(request, 'reject', note='Rekening mencurigakan', message='Belum bisa kami proses.')
        self.assertEqual(request.state, 'rejected')
        self.assertFalse(self._send(self._draft(self.contact_a, move)))

    def test_claimed_transfer_is_linked_once(self):
        line = self._in(750_000, 'TRF', day=self.today)
        request, rival = self._draft(self.contact_a), self._draft(self.contact_b)
        for item in (request, rival):
            self._files(item, 'transfer', 'account', 'identity')
            self._send(item)
        link = lambda item: self.env['clickerp.refund.link'].with_user(self.staff).browse(item.with_user(self.staff).action_link()['res_id'])      # noqa: E731
        wizard = link(request)
        self.assertEqual(wizard.line_id, line, 'satu-satunya yang nominal dan tanggalnya sama sudah terpilih')
        wizard.action_confirm()
        self.assertEqual((request.fund_state, request.source_move_id), ('found', line.move_id))
        self.assertEqual(request.available_amount, 0, 'belum dibukukan atas namanya, jadi belum bisa dikembalikan')
        wizard = link(rival)
        wizard.line_id = line
        with self.assertRaises(UserError):
            wizard.action_confirm()
        self._owner(request.fund_case_id.with_user(self.staff), self.andal, treatment='deposit')
        self.assertEqual((request.fund_state, request.available_amount), ('ready', 750_000))

    @property
    def pdf(self):
        from .refund_common import PDF
        return PDF
