from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from .common import JULY, JUNE, PayCase


class AdvanceCase(PayCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cash = cls.env['account.journal'].create({'name': 'Kas Kasbon Uji', 'code': 'KKU', 'type': 'cash', 'company_id': cls.company.id})
        cls.account = cls.env['account.account'].create({'name': 'Piutang Kasbon Uji', 'code': '118899', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.rules.write({'pay_control': False, 'advance_journal_id': cls.cash.id, 'advance_account_id': cls.account.id})
        cls.employee.work_contact_id = cls.employee.work_contact_id or cls.env['res.partner'].create({'name': 'Budi'})
        cls.cashier = new_test_user(cls.env, 'kasir_uji', groups='base.group_user,account.group_account_invoice')

    def _advance(self, amount=3000000, months=3, user=None, **vals):
        return self.env['hcm.cash.advance'].with_user(user or self.staff_user).create({'amount': amount, 'months': months, 'reason': 'Uji', 'date_start': '2025-06-01', 'employee_id': self.employee.id, **vals})

    def _paid(self, **kw):
        advance = self._advance(**kw)
        advance.action_submit()
        advance.with_user(self.checker).action_approve()
        advance.sudo().payment_ids.action_post()
        return advance.sudo()


@tagged('post_install', '-at_install')
class TestAdvance(AdvanceCase):

    def test_few_fields(self):
        with Form(self.env['hcm.cash.advance'].with_user(self.staff_user)) as form:
            form.amount, form.reason = 500000, 'Uji'
        self.assertEqual((form.record.employee_id, form.record.installment), (self.employee, 500000))

    def test_paid_only_after_the_money_left(self):
        advance = self._advance()
        with self.assertRaises((AccessError, UserError)):
            advance.state = 'paid'
        advance.action_submit()
        with self.assertRaisesRegex(UserError, 'orang lain'):
            self.rules.advance_user_ids = self.staff_user | self.checker
            advance.action_approve()
        advance.with_user(self.checker).action_approve()
        advance = advance.sudo()
        self.assertEqual((advance.state, advance.payment_ids.state, len(advance.attachment_ids)), ('approved', 'draft', 0))
        self.assertEqual(advance.payment_ids.destination_account_id, self.account)
        advance.payment_ids.action_post()
        self.assertEqual((advance.state, advance.remaining, advance.attachment_ids.mapped('amount')), ('paid', 3000000, [1000000] * 3))
        advance.payment_ids.action_draft()
        self.assertEqual((advance.state, len(advance.attachment_ids)), ('approved', 0))
        advance.payment_ids.action_post()
        self.assertEqual(len(advance.attachment_ids), 3)

    def test_amount_is_what_was_approved(self):
        advance = self._advance()
        advance.action_submit()
        with self.assertRaises(UserError):
            advance.amount = 9000000
        advance.with_user(self.checker).action_approve()
        with self.assertRaisesRegex(UserError, 'disetujui'):
            advance.sudo().payment_ids.with_user(self.cashier).sudo(False).amount = 9000000

    def test_installments_leave_the_payslip(self):
        advance = self._paid()
        june = self._slip()
        self.assertEqual(self._line(june, 'CICILAN_KASBON'), -1000000)
        june.action_validate()
        june.action_payslip_done()
        self.assertEqual((advance.deducted, advance.remaining, advance.state), (1000000, 2000000, 'paid'))
        june.action_mark_unpaid()
        self.assertEqual(advance.remaining, 3000000)
        june.action_payslip_done()
        july = self._slip(first=JULY[0], last=JULY[1])
        self.assertEqual(self._line(july, 'CICILAN_KASBON'), -1000000)
        advance.with_user(self.maker).action_deduct_all()
        july.action_compute_sheet()
        self.assertEqual(self._line(july, 'CICILAN_KASBON'), -1000000)     # sisanya dimulai bulan berjalan hari ini, bukan 2025
        advance.attachment_ids.filtered(lambda a: a.state == 'open').write({'date_start': '2025-07-01'})
        july.action_compute_sheet()
        self.assertEqual(self._line(july, 'CICILAN_KASBON'), -2000000)
        july.action_validate()
        july.action_payslip_done()
        self.assertEqual((advance.state, advance.remaining), ('done', 0))

    def test_payroll_entry_reduces_the_same_receivable(self):
        expense, payable = self.env['account.account'].create([{'name': 'Beban Gaji Uji', 'code': '518899', 'account_type': 'expense'}, {'name': 'Hutang Gaji Uji', 'code': '218899', 'account_type': 'liability_current'}])
        rule = lambda code: self.struct.rule_ids.filtered(lambda r: r.code == code)
        self._paid()
        self.assertFalse(rule('CICILAN_KASBON').account_debit_id)      # gajinya belum dijurnal, jadi tidak dipaksa
        rule('GROSS').account_debit_id = expense
        rule('NET').account_credit_id = payable
        journal = self.env['account.journal'].create({'name': 'Gaji Uji', 'code': 'GJU', 'type': 'general', 'default_account_id': expense.id})
        self.struct.journal_id = journal
        self.rules._sync_advance_account()
        slip = self._slip()
        slip.action_validate()
        line = slip.move_id.line_ids.filtered(lambda l: l.account_id == self.account)
        self.assertEqual((line.credit, line.partner_id), (1000000, self.employee.work_contact_id))
        self.assertAlmostEqual(sum(slip.move_id.line_ids.mapped('balance')), 0)
        move = slip.move_id
        slip.action_validate()
        self.assertEqual(slip.move_id, move)

    def test_settled_in_cash(self):
        advance = self._paid()
        payment = self.env['account.payment'].browse(advance.action_settle()['res_id'])
        payment.amount = 1500000
        payment.action_post()
        self.assertEqual((advance.remaining, sorted(advance.attachment_ids.filtered(lambda a: a.state == 'open').mapped('amount'))), (1500000, [500000, 1000000]))
        payment.action_draft()
        self.assertEqual((advance.remaining, sum(advance.attachment_ids.filtered(lambda a: a.state == 'open').mapped('amount'))), (3000000, 3000000))
        payment.amount = 3000000
        payment.action_post()
        self.assertEqual((advance.state, advance.remaining), ('done', 0))
        self.assertFalse(self._line(self._slip(), 'CICILAN_KASBON'))

    def test_uneven_installments(self):
        advance = self._paid(amount=1000000, months=3)
        self.assertEqual(sum(advance.attachment_ids.mapped('amount')), 1000000)

    def test_limits(self):
        with self.assertRaisesRegex(UserError, 'batas'):
            self._advance(amount=20000000).action_submit()
        with self.assertRaisesRegex(UserError, 'paling lama'):
            self._advance(months=12).action_submit()
        self._paid(amount=17000000, months=6)
        with self.assertRaisesRegex(UserError, 'batas'):
            self._advance(amount=1000000).action_submit()
        self.rules.advance_on = False
        with self.assertRaisesRegex(UserError, 'tidak dibuka'):
            self._advance(amount=100000).action_submit()

    def test_contract_end_only_warns(self):
        self.employee.version_id.contract_date_end = date(2025, 7, 15)
        advance = self._advance()
        self.assertIn('Kontraknya berakhir', advance.note)
        advance.action_submit()
        self.assertEqual(advance.state, 'submitted')

    def test_privacy(self):
        advance = self._paid()
        for user in (self.boss_user, self.locker):
            with self.assertRaises(AccessError):
                advance.with_user(user).sudo(False).read(['amount'])
        with self.assertRaises(AccessError):
            self._advance(user=self.boss_user)

    def test_no_accounts_no_payment(self):
        self.rules.write({'advance_account_id': False})
        advance = self._advance()
        advance.action_submit()
        advance.with_user(self.checker).action_approve()
        self.assertFalse(advance.sudo().payment_ids)
        with self.assertRaisesRegex(UserError, 'Akun Piutang'):
            advance.with_user(self.cashier).action_pay()
        head = new_test_user(self.env, 'kepala_kasbon_uji', groups='base.group_user,account.group_account_manager')
        action = advance.with_user(head).action_pay()
        wizard = Form(self.env[action['res_model']].with_user(head).with_context(action['context'])).save()
        payment = self.env['account.payment'].browse(wizard.action_apply()['res_id'])
        self.assertEqual((payment.amount, payment.state), (advance.amount, 'draft'))
        self.assertEqual(payment.destination_account_id, self.rules.advance_account_id)
        self.assertEqual(self.rules.advance_account_id.account_type, 'asset_receivable')

    def test_leaving_employee(self):
        self._paid()
        leave = self.env['hcm.offboarding'].create({'employee_id': self.employee.id, 'notice_date': JUNE[0], 'last_day': JUNE[1]})
        self.assertIn('advance_leaving', self._codes(self._slip()))
        leave.action_scan()
        self.assertEqual(leave.impact_ids.filtered(lambda i: i.key == 'advance').count, 1)


@tagged('post_install', '-at_install')
class TestExpensePolicy(PayCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env['product.product'].create({'name': 'Perjalanan Uji', 'can_be_expensed': True, 'standard_price': 0})
        cls.approver = new_test_user(cls.env, 'biaya_uji', groups='base.group_user,hr_expense.group_hr_expense_manager')
        cls.approver_person = cls._employee('Penyetuju', user_id=cls.approver.id)
        cls.employee.expense_manager_id = cls.approver

    def _expense(self, employee=None, amount=100000, name='Taksi'):
        person = employee or self.employee
        return self.env['hr.expense'].create({'name': name, 'employee_id': person.id, 'product_id': self.product.id, 'total_amount_currency': amount, 'date': '2025-06-03', 'payment_mode': 'own_account'})

    def test_nobody_approves_their_own(self):
        mine = self._expense(self.approver_person)
        mine.with_user(self.approver).action_submit()
        self.assertEqual(mine.state, 'submitted')
        with self.assertRaisesRegex(UserError, 'orang lain'):
            mine.with_user(self.approver)._do_approve()
        other = self._expense()
        other.with_user(self.staff_user).action_submit()
        other.with_user(self.approver).action_approve()
        self.assertEqual(other.state, 'approved')

    def test_claimed_twice(self):
        self.rules.expense_twin = 'block'
        first, second = self._expense(), self._expense()
        (first | second).action_submit()
        first.sudo()._do_approve()
        with self.assertRaisesRegex(UserError, 'tampak sama'):
            second.with_user(self.approver)._do_approve()

    def test_limit_and_receipt(self):
        self.rules.write({'expense_receipt_from': 50000, 'expense_over': 'block'})
        self.env['hr.expense.product.job.position.limit'].create({'product_id': self.product.id, 'limit_amount': 80000})
        claim = self._expense()
        with self.assertRaisesRegex(UserError, 'struk'):
            claim.action_submit()
        self.rules.expense_receipt_from = 0
        claim.action_submit()
        with self.assertRaisesRegex(UserError, 'batas'):
            claim.with_user(self.approver)._do_approve()
