from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged

from .test_advance import AdvanceCase


@tagged('post_install', '-at_install')
class TestPayAdjust(AdvanceCase):
    """Kasbon dan pengeluaran yang dibetulkan penyetujunya."""

    def changes(self, record):
        return {c.label: (c.asked, c.approved) for c in self.env['clickerp.approval.change'].search([('res_model', '=', record._name), ('res_id', '=', record.id)])}

    def submitted(self, **kw):
        advance = self._advance(**kw)
        advance.action_submit()
        return advance

    def test_adjust_less_money(self):
        advance = self.submitted(amount=3_000_000, months=3)
        mine = advance.with_user(self.checker)
        with Form(mine) as form:
            form.amount = 2_000_000
            self.assertTrue(form.adjust_changed)
        mine.adjust_note = 'Sisanya bulan depan'
        mine.action_approve()
        advance = advance.sudo()
        self.assertEqual((advance.state, advance.amount, advance.payment_ids.amount), ('approved', 2_000_000, 2_000_000))
        self.assertEqual(set(self.changes(advance)), {'Jumlah'})
        told = advance.message_ids.filtered(lambda m: self.staff_user.partner_id in m.partner_ids)
        self.assertEqual(len(told), 1)
        self.assertIn('Sisanya bulan depan', told.body)
        advance.payment_ids.action_post()
        self.assertEqual(sum(advance.attachment_ids.mapped('amount')), 2_000_000)

    def test_adjust_limits(self):
        advance, other = self.submitted(), self.env['hr.employee'].create({'name': 'Orang Lain Uji'})
        mine = advance.with_user(self.checker)
        with self.assertRaisesRegex(UserError, 'tidak boleh lebih besar'), self.cr.savepoint():
            mine.amount = 3_500_000
        for user, vals in ((self.staff_user, {'amount': 1}), (self.checker, {'employee_id': other.id}), (self.checker, {'amount': 1, 'state': 'paid'})):
            with self.assertRaises(UserError), self.cr.savepoint():
                advance.with_user(user).write(vals)
        mine.months = self.rules.advance_months + 1
        with self.assertRaisesRegex(UserError, 'paling lama'), self.cr.savepoint():
            mine.action_approve()

    def test_adjust_waits_for_the_employee(self):
        self.rules.adjust_confirm_advance = True
        advance = self.submitted()
        advance.with_user(self.checker).amount = 1_000_000
        advance.with_user(self.checker).action_approve()
        self.assertEqual((advance.state, advance.adjust_waiting), ('submitted', True))
        self.assertFalse(advance.sudo().payment_ids, 'uangnya belum disiapkan')
        advance.action_adjust_accept()
        self.assertEqual((advance.state, advance.sudo().payment_ids.amount), ('approved', 1_000_000))

    def test_adjust_plain_approval(self):
        advance = self.submitted()
        advance.with_user(self.checker).action_approve()
        self.assertFalse(self.changes(advance))

    def expense(self, **vals):
        product = self.env['product.product'].create({'name': 'Parkir Uji', 'can_be_expensed': True, 'standard_price': 0})
        self.boss = new_test_user(self.env, 'atasan_biaya', groups='base.group_user,hr_expense.group_hr_expense_user')
        self.employee.expense_manager_id = self.boss
        expense = self.env['hr.expense'].with_user(self.staff_user).create({'name': 'Parkir', 'employee_id': self.employee.id, 'product_id': product.id, 'total_amount_currency': 150_000,
                                                                           'payment_mode': 'own_account', **vals})
        self.rules.expense_receipt_from = 0
        expense.action_submit()
        return expense

    def test_adjust_expense(self):
        expense = self.expense()
        self.assertEqual(expense.state, 'submitted')
        expense.with_user(self.boss).total_amount_currency = 100_000
        expense.with_user(self.boss).action_approve()
        self.assertEqual((expense.state, expense.total_amount_currency), ('approved', 100_000))
        self.assertEqual(set(self.changes(expense)), {'Nilai'})
        self.assertTrue(expense.sudo().message_ids.filtered(lambda m: self.staff_user.partner_id in m.partner_ids and 'dengan perubahan' in m.body))

    def test_adjust_expense_waits(self):
        self.rules.adjust_confirm_expense = True
        expense = self.expense()
        expense.with_user(self.boss).total_amount_currency = 100_000
        expense.with_user(self.boss).action_approve()
        self.assertEqual((expense.state, expense.adjust_waiting), ('submitted', True))
        expense.action_adjust_accept()
        self.assertEqual(expense.state, 'approved')
