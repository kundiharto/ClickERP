from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from .refund_common import RefundCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundVerify(RefundCommon):

    def setUp(self):
        super().setUp()
        self.move = self._credit(self.andal)
        self.request = self._draft(self.contact_a, self.move)

    def _later(self, **delta):
        self.env.cr.execute('UPDATE clickerp_refund_challenge SET create_date = create_date - %s', [timedelta(**delta)])
        self.env.invalidate_all()

    # ------------------------------------------------------------------ kode
    def test_code_goes_only_to_the_verified_address(self):
        self._code(self.request)
        self.assertEqual(self.inbox[-1]['To'], 'dana@andalan.example')

    def test_code_is_stored_nowhere(self):
        code = self._code(self.request)
        self.env.flush_all()
        for table in ('clickerp_refund_challenge', 'clickerp_money_event', 'mail_message', 'mail_mail', 'clickerp_refund_request'):
            self.env.cr.execute(f"SELECT count(*) FROM {table} t WHERE t::text LIKE %s", [f'%{code}%'])
            self.assertEqual(self.env.cr.fetchone()[0], 0, table)

    def test_no_submission_without_a_valid_code(self):
        self.assertTrue(self.request._submit('', '10.0.0.1'))
        self.assertTrue(self.request._submit('123456', '10.0.0.1'), 'belum pernah minta kode')
        code = self._code(self.request)
        self.assertTrue(self.request._submit(f'{(int(code) + 1) % 10**6:06d}', '10.0.0.1'))
        self.assertEqual(self.request.state, 'draft')
        self.assertFalse(self.request._submit(f' {code} ', '10.0.0.1'))

    def test_code_works_once(self):
        code = self._code(self.request)
        self.assertFalse(self.request._submit(code, '10.0.0.1'))
        self.assertTrue(self.request._submit(code, '10.0.0.1'))

    def test_expired_code(self):
        code = self._code(self.request)
        self.env.cr.execute("UPDATE clickerp_refund_challenge SET expires_at = expires_at - interval '11 minutes'")
        self.env.invalidate_all()
        self.assertTrue(self.request._submit(code, '10.0.0.1'))

    def test_code_is_bound_to_the_content(self):
        code = self._code(self.request)
        self.Request.with_user(self.portal_a)._portal_save(self.contact_a, {
            'type': self._type('overpaid').id, 'source': self.move.id, 'amount': '1.000', 'reason': 'x'}, self.request)
        self.assertTrue(self.request._submit(code, '10.0.0.1'))

    def test_code_belongs_to_one_request(self):
        other = self._draft(self.contact_a, self._credit(self.andal, 10_000, label='LAIN'))
        self.assertTrue(other._submit(self._code(self.request), '10.0.0.1'))

    def test_wrong_tries_add_up_across_resends(self):
        for _attempt in range(3):
            code = self._code(self.request)
            self.request._submit('000000' if code != '000000' else '111111', '10.0.0.1')
            self._later(minutes=2)
        for _attempt in range(2):
            self.request._submit('x', '10.0.0.1')
        code = self._code(self.request)
        self.assertIn('60 menit', self.request._submit(code, '10.0.0.1'))
        self.assertEqual(self.request.state, 'draft')
        self.assertEqual(self.Event.search_count([('action', '=', 'otp_locked')]), 1)

    def test_resend_limits(self):
        self._code(self.request)
        self.assertTrue(self.request._send_code('10.0.0.1'), 'jeda 60 detik')
        for _attempt in range(4):
            self._later(minutes=2)
            self._code(self.request)
        self._later(minutes=2)
        self.assertTrue(self.request._send_code('10.0.0.1'), 'lima per jam')

    def test_failed_delivery_is_told_without_leaking(self):
        from odoo.addons.base.models.ir_mail_server import MailDeliveryException
        with patch.object(type(self.env['ir.mail_server']), 'send_email', side_effect=MailDeliveryException('smtp.rahasia.example menolak')), self.assertLogs('odoo.addons.clickerp_money_control', 'WARNING'):
            problem = self.request._send_code('10.0.0.1')
        self.assertTrue(problem)
        self.assertNotIn('rahasia', problem)
        self.assertFalse(self.request.challenge_ids.filtered(lambda c: not c.spent))

    # ------------------------------------------------------------------ kontak
    def test_changing_email_voids_the_code_and_warns_the_old_address(self):
        code = self._code(self.request)
        self.andal.with_user(self.portal_a).sudo().write({'email': 'penyusup@jahat.example'})
        self.assertTrue(self.request._submit(code, '10.0.0.1'))
        self.assertEqual(self.contact_a.state, 'active')
        waiting = self.Contact.search([('partner_id', '=', self.andal.id), ('state', '=', 'waiting')])
        self.assertEqual(waiting.email, 'penyusup@jahat.example')
        self.assertIn('dana@andalan.example', self.env['mail.mail'].sudo().search([], order='id desc', limit=1).email_to)
        self._later(minutes=2)
        self._code(self.request)
        self.assertEqual(self.inbox[-1]['To'], 'dana@andalan.example', 'kode tetap ke alamat yang sudah dipercaya')

    def test_new_address_waits_and_needs_a_second_person(self):
        self.andal.with_user(self.staff).email = 'baru@andalan.example'
        waiting = self.Contact.search([('partner_id', '=', self.andal.id), ('state', '=', 'waiting')])
        with self.assertRaises(UserError, msg='masa tunggu'):
            waiting.with_user(self.other).action_confirm()
        self.env.cr.execute("UPDATE clickerp_refund_contact SET active_from = active_from - interval '73 hours' WHERE id = %s", [waiting.id])
        self.env.invalidate_all()
        with self.assertRaises(UserError, msg='yang mengganti tidak boleh membenarkan'):
            waiting.with_user(self.staff).action_confirm()
        waiting.with_user(self.other).action_confirm()
        self.assertEqual((waiting.state, self.contact_a.state), ('active', 'revoked'))
        move = self._credit(self.andal, label='SESUDAH GANTI')
        self.assertEqual(self._draft_with(waiting, move).risk, 'high')

    def _draft_with(self, contact, move):
        return self.Request.with_user(self.portal_a)._portal_save(contact, {'type': self._type('overpaid').id, 'source': move.id, 'reason': 'x'})

    def test_changing_back_removes_the_waiting_address(self):
        self.andal.email = 'salah@andalan.example'
        self.andal.email = 'dana@andalan.example'
        self.assertFalse(self.Contact.search([('partner_id', '=', self.andal.id), ('state', '=', 'waiting')]))

    def test_removing_then_inviting_again_still_waits(self):
        self.contact_a.with_user(self.staff).action_revoke()
        self.andal.email = 'lain@andalan.example'
        self.assertEqual(self.Contact.with_user(self.staff)._invite(self.andal).state, 'waiting')

    def test_invitation_rules(self):
        nameless = self.env['res.partner'].create({'name': 'Tanpa Email'})
        with self.assertRaises(UserError):
            self.Contact.with_user(self.staff)._invite(nameless)
        with self.assertRaises(UserError, msg='karyawan bukan pelanggan'):
            self.seller.partner_id.email = 'sales@example.com'
            self.Contact.with_user(self.staff)._invite(self.seller.partner_id)
        with self.assertRaises(Exception):
            self.Contact.with_user(self.seller)._invite(self.andal)

    def test_invite_wizard_gives_a_portal_account(self):
        person = self.env['res.partner'].create({'name': 'Orang Baru', 'email': 'orang.baru@example.com'})
        self.env['clickerp.refund.invite'].with_user(self.staff).create({'partner_id': person.id}).action_confirm()
        self.assertTrue(person.user_ids._is_portal())
        self.assertEqual(self.Contact.search([('partner_id', '=', person.id)]).state, 'active')

    def test_old_throttle_rows_are_cleaned(self):
        Throttle = self.env['clickerp.refund.throttle'].sudo()
        self.assertEqual([Throttle._touch('uji', 60) for _i in range(3)], [1, 2, 3])
        self.env.cr.execute("UPDATE clickerp_refund_throttle SET window_start = window_start - interval '3 days'")
        self.assertEqual(Throttle._touch('uji', 60), 1, 'jendelanya sudah lewat')
        self.env.cr.execute("UPDATE clickerp_refund_throttle SET window_start = window_start - interval '3 days'")
        self.Request._cron_purge()
        self.assertFalse(Throttle.search([('key', '=', 'uji')]))
        self.assertLess(self.request.create_date, fields.Datetime.now() + timedelta(days=1))
