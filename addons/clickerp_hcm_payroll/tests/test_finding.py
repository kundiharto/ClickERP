from datetime import date

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_hcm_payroll.models.regulation import readable

from .common import JULY, JUNE, PayCase


@tagged('post_install', '-at_install')
class TestFinding(PayCase):

    # ------------------------------------------------------------------ tarif
    def test_changed_tariff_must_be_checked_again(self):
        slip = self._slip()
        self.assertNotIn('unverified', self._codes(slip))
        value = self.env['hr.rule.parameter.value'].browse(slip.line_ids.filtered(lambda l: l.code == 'PPH21').trace['parameters'][0]['value_id'])
        value.with_user(self.maker).parameter_value = value.parameter_value + ' '
        self.assertFalse(value.is_verified)
        self.assertEqual(value.changed_by_id, self.maker)
        self.assertIn('unverified', self._codes(slip))
        action = slip.with_user(self.maker).action_send_review()
        self.assertEqual(action['res_model'], 'hcm.payroll.finding')
        self.assertEqual((slip.review_state, slip.sudo().reviewer_ids), ('simulated', self.env['res.users']))
        self.assertTrue(slip._blockers())
        with self.assertRaisesRegex(UserError, 'menghalangi'):
            slip._refuse_blocked()
        self.rules.verify_user_ids = self.maker | self.checker
        with self.assertRaisesRegex(UserError, 'orang lain'):
            value.with_user(self.maker).action_verify()
        value.source_reference = False
        with self.assertRaisesRegex(UserError, 'Sumber'):
            value.with_user(self.checker).action_verify()
        value.source_reference = 'Peraturan uji'
        value.with_user(self.checker).action_verify()
        self.assertEqual(value.verified_by_id, self.checker)
        self.assertNotIn('unverified', self._codes(slip))
        with self.assertRaises((UserError, AccessError)):
            value.with_user(self.maker).verified_at = fields.Datetime.now()

    def test_simulation_is_allowed_with_unchecked_tariff(self):
        self.env['hr.rule.parameter.value'].sudo().search([]).write({'verified_at': False})
        slip = self._slip()
        self.assertEqual(slip.review_state, 'simulated')
        self.assertGreater(slip.net_wage, 0)
        self.rules.verify_rule = 'warn'
        slip.action_find()
        self.assertFalse(slip.blocker_count)
        self.assertTrue(slip.question_count)

    # ------------------------------------------------------------------ kejanggalan
    def test_change_of_take_home_pay(self):
        self._lock_slip(self._slip())
        self.employee.version_id.wage = 17300000 * 1.1
        self.assertNotIn('thp', self._codes(self._slip(first=JULY[0], last=JULY[1])))
        self.env['hr.payslip'].search([('employee_id', '=', self.employee.id), ('state', '=', 'draft')]).unlink()
        self.employee.version_id.wage = 17300000 * 1.5
        self.assertIn('thp', self._codes(self._slip(first=JULY[0], last=JULY[1])))
        self.rules.thp_change_percent = 0
        self.assertNotIn('thp', self._codes(self.env['hr.payslip'].search([('employee_id', '=', self.employee.id), ('state', '=', 'draft')])))

    def test_duplicate_and_negative(self):
        first, second = self._slip(), self._slip()
        self.assertIn('duplicate', self._codes(second))
        first.action_payslip_cancel()
        self.assertNotIn('duplicate', self._codes(second))
        rule = self.env.ref('clickerp_hcm_payroll.rule_advance')
        second.input_line_ids = [(0, 0, {'salary_rule_id': rule.id, 'amount': 99000000})]
        second.action_compute_sheet()
        self.assertIn('negative', self._codes(second))

    def test_no_attendance_only_where_attendance_is_used(self):
        slip = self._slip()
        self.assertNotIn('no_attendance', self._codes(slip))
        self._attend(date(2025, 6, 3), employee=self.boss)
        self.assertIn('no_attendance', self._codes(slip))
        self._attend(date(2025, 6, 3))
        self.assertNotIn('no_attendance', self._codes(slip))

    def test_bank_change(self):
        bank = self.env['hcm.bank.change'].create({'employee_id': self.employee.id, 'account_number': '000111222', 'bank_name': 'Bank Uji', 'reason': 'Uji'})
        bank.sudo().state = 'pending_verification'
        slip = self._slip()
        self.assertIn('bank_pending', self._codes(slip))
        bank.sudo().write({'state': 'approved', 'decided_date': fields.Datetime.now()})
        codes = self._codes(slip)
        self.assertIn('bank_recent', codes)
        self.assertNotIn('bank_pending', codes)

    def test_zero_wage_must_be_explained(self):
        self.assertNotIn('wage_empty', self._codes(self._slip()))
        self.assertIn('wage_empty', self._codes(self._slip(self._employee('Gaji Nol', wage=0))))

    def test_pending_overtime(self):
        self._overtime(date(2025, 6, 4), approve=False).action_submit()
        self.assertIn('overtime_pending', self._codes(self._slip()))

    # ------------------------------------------------------------------ keputusan orang
    def test_explain_once(self):
        slip = self._slip()
        self.assertIn('bank_empty', self._codes(slip))
        row = slip.finding_ids.filtered(lambda f: f.code == 'bank_empty').with_user(self.maker)
        with self.assertRaisesRegex(UserError, 'penjelasan'):
            row.action_accept()
        with self.assertRaises(UserError):
            row.state = 'accepted'
        row.reason = 'Dibayar tunai'
        row.action_accept()
        count = len(slip.finding_ids)
        self.assertNotIn('bank_empty', self._codes(slip))
        self.assertEqual(len(slip.finding_ids), count)
        self.assertEqual((row.state, row.decided_by_id), ('accepted', self.maker))

    def test_blocker_is_never_accepted(self):
        self._slip()
        slip = self._slip()
        slip.action_find()
        row = slip.finding_ids.filtered(lambda f: f.code == 'duplicate')
        row.reason = 'Biarkan'
        with self.assertRaises(UserError):
            row.action_accept()

    def test_privacy(self):
        slip = self._slip()
        slip.action_find()
        for user in (self.staff_user, self.boss_user, self.checker):
            with self.assertRaises(AccessError):
                slip.finding_ids.with_user(user).read(['evidence'])

    # ------------------------------------------------------------------ penjelasan angka
    def test_explanation(self):
        self._lock_slip(self._slip())
        self.employee.version_id.wage = 20000000
        slip = self._slip(first=JULY[0], last=JULY[1])
        self.assertIn('Yang berubah', slip.explanation)
        tax = slip.line_ids.filtered(lambda l: l.code == 'PPH21')
        self.assertTrue(tax.trace['parameters'])
        self.assertIn('berlaku sejak', slip._explain_line(tax, str))
        self.assertEqual(JUNE[1], slip._previous_slip().date_to)

    def test_tariff_is_readable(self):
        self.assertEqual(readable("{'company': 2.0, 'employee': 1.0, 'cap': 11000000}"), 'Perusahaan: 2%\nKaryawan: 1%\nBatas upah: Rp11.000.000')
        self.assertEqual(readable('[[60000000, 5], [None, 35]]'), 'sampai Rp60.000.000: 5%\ndi atasnya: 35%')
        self.assertEqual(readable("{'TK/0': 'A'}"), 'TK/0: A')
        self.assertEqual(readable('0.3'), '0,3')
        self.assertEqual(readable('jam * 2'), 'jam * 2')
