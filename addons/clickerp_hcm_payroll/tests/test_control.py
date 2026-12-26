from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import JULY, PayCase


@tagged('post_install', '-at_install')
class TestControl(PayCase):

    def test_off_keeps_the_old_flow(self):
        self.rules.pay_control = False
        slip = self._slip()
        slip.with_user(self.maker).action_validate()
        self.assertEqual((slip.state, slip.review_state), ('validated', 'closed_locked'))
        slip.with_user(self.maker).action_payslip_draft()
        self.assertEqual(slip.review_state, 'simulated')

    def test_two_people(self):
        slip = self._slip()
        with self.assertRaisesRegex(UserError, 'diperiksa'):
            slip.with_user(self.maker).action_validate()
        with self.assertRaises(UserError):
            slip.with_user(self.maker).state = 'validated'
        with self.assertRaises(UserError):
            slip.with_user(self.maker).prepared_by_id = self.checker
        with self.assertRaises(AccessError):
            slip.with_user(self.checker).read(['net_wage'])
        slip.with_user(self.maker).action_send_review()
        self.assertEqual((slip.review_state, slip.prepared_by_id), ('under_review', self.maker))
        self.assertGreater(slip.with_user(self.checker).net_wage, 0)
        with self.assertRaisesRegex(UserError, 'berbeda'):
            slip.with_user(self.maker).action_approve_pay()
        with self.assertRaises((AccessError, UserError)):
            slip.with_user(self.staff_user).action_approve_pay()
        with self.assertRaisesRegex(UserError, 'sedang diperiksa'):
            slip.with_user(self.maker).action_compute_sheet()
        slip.with_user(self.checker).action_approve_pay()
        self.assertEqual((slip.state, slip.review_state, slip.pay_approved_by_id, slip.locked_by_id), ('validated', 'closed_locked', self.checker, self.checker))

    def test_separate_locker(self):
        self.rules.pay_lock = 'separate'
        slip = self._slip()
        slip.with_user(self.maker).action_send_review()
        slip.with_user(self.checker).action_approve_pay()
        self.assertEqual((slip.state, slip.review_state), ('draft', 'approved'))
        for user in (self.maker, self.checker):
            with self.assertRaises(UserError):
                slip.with_user(user).action_lock_pay()
        slip.with_user(self.locker).action_lock_pay()
        self.assertEqual((slip.state, slip.locked_by_id), ('validated', self.locker))

    def test_locked_slip_never_changes(self):
        slip = self._lock_slip(self._slip())
        net = slip.net_wage
        for change in (lambda: slip.write({'date_to': date(2025, 6, 29)}), lambda: slip.line_ids[0].write({'total': 1}), lambda: slip.line_ids[0].unlink(), lambda: slip.action_payslip_draft(),
                       lambda: slip.action_payslip_cancel(), lambda: slip.write({'input_line_ids': [(0, 0, {'salary_rule_id': self.env.ref('clickerp_hcm_payroll.rule_advance').id, 'amount': 1})]})):
            with self.assertRaises(UserError):
                change()
        self.employee.version_id.wage = 99000000
        slip.action_compute_sheet()
        self.assertEqual(slip.net_wage, net)

    def test_snapshot(self):
        slip = self._lock_slip(self._slip())
        shot = slip.snapshot_ids
        self.assertEqual(len(shot), 1)
        self.assertTrue(shot.is_intact)
        self.assertEqual(shot.data['slip']['net'], slip.net_wage)
        self.assertTrue(shot.data['tariffs'] and shot.data['formulas'])
        self.assertEqual(shot.data['review']['prepared_by'], self.maker.name)
        with self.assertRaises(UserError):
            shot.sudo().write({'checksum': 'x'})
        with self.assertRaises(UserError):
            shot.sudo().unlink()
        self.env.cr.execute("UPDATE hcm_payroll_snapshot SET data = jsonb_set(data, '{slip,net}', '1') WHERE id = %s", [shot.id])
        shot.invalidate_recordset()
        self.assertFalse(shot.is_intact)

    def test_withdraw_and_send_again(self):
        slip = self._slip()
        slip.with_user(self.maker).action_send_review()
        slip.with_user(self.checker).action_withdraw()
        self.assertEqual((slip.review_state, slip.reviewer_ids.ids), ('simulated', []))
        slip.with_user(self.maker).action_compute_sheet()
        self._lock_slip(slip)
        self.assertEqual(slip.state, 'validated')

    def test_correction_of_a_locked_slip(self):
        slip = self._lock_slip(self._slip())
        slip.leave_modified = True
        self.env['hr.payslip.correction.wizard'].with_user(self.maker).create({'payslip_ids': [(6, 0, slip.ids)]}).action_correct()
        refund = slip.search([('refund_of_id', '=', slip.id)])
        self.assertEqual((refund.state, refund.net_wage, refund.locked_by_id), ('validated', -slip.net_wage, self.maker))
        new = refund.payslip_run_id.slip_ids - refund
        self.assertEqual((new.state, new.review_state), ('draft', 'simulated'))
        self.assertNotIn('duplicate', self._codes(new))
        with self.assertRaises(UserError):
            new.with_user(self.maker).action_validate()
        self._lock_slip(new)
        self.assertEqual(slip.net_wage + refund.net_wage + new.net_wage, new.net_wage)

    def test_forged_reversal_needs_review(self):
        slip = self._lock_slip(self._slip())
        fake = slip.with_user(self.maker).copy({'refund_of_id': slip.id})
        fake.action_compute_sheet()
        with self.assertRaisesRegex(UserError, 'diperiksa'):
            fake.action_validate()

    def test_pay_run(self):
        run = self.env['hr.payslip.run'].create({'name': 'Uji', 'date_start': '2025-06-01', 'date_end': '2025-06-30', 'struct_id': self.struct.id})
        slips = self.env['hr.payslip'].create([{'employee_id': e.id, 'date_from': '2025-06-01', 'date_to': '2025-06-30', 'struct_id': self.struct.id, 'payslip_run_id': run.id} for e in (self.employee, self.boss)])
        slips.action_compute_sheet()
        self.assertFalse(run.with_user(self.checker).has_access('read'))
        run.with_user(self.maker).action_send_review()
        self.assertEqual(run.review_state, 'under_review')
        with self.assertRaises(AccessError):    # yang tidak diminta memeriksa tidak punya izin apa pun ke pay run
            self.env['hr.payslip.run'].with_user(self.staff_user).check_access('read')
        self.assertFalse(run.with_user(self.maker).can_approve_pay)
        mine = run.with_user(self.checker)
        self.assertTrue(mine.can_approve_pay)
        self.assertEqual(run.activity_ids.user_id, self.checker | self.locker)
        self.assertEqual(len(mine.slip_ids), 2)
        mine.action_approve_pay()
        self.assertEqual((run.state, run.review_state, run.locked_by_id), ('validated', 'closed_locked', self.checker))
        self.assertFalse(run.activity_ids)
        slips.with_user(self.maker).action_payslip_done()
        self.assertEqual(run.review_state, 'paid')

    def test_nobody_else_can_approve(self):
        self.rules.pay_user_ids = self.maker
        with self.assertRaisesRegex(UserError, 'orang lain'):
            self._slip().with_user(self.maker).action_send_review()

    def test_own_slip_only(self):
        slip, other = self._lock_slip(self._slip()), self._lock_slip(self._slip(self.boss, *JULY))
        self.assertTrue(slip.with_user(self.staff_user).explanation)
        with self.assertRaises(AccessError):
            other.with_user(self.staff_user).read(['net_wage'])
        with self.assertRaises(AccessError):
            other.with_user(self.staff_user).read(['explanation'])
        with self.assertRaises(AccessError):
            slip.snapshot_ids.with_user(self.staff_user).read(['data'])
