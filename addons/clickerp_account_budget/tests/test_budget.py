from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_budget')
class TestBudget(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        plan = cls.env['account.analytic.plan'].create({'name': 'Plan Anggaran Uji'})
        cls.a1 = cls.env['account.analytic.account'].create({'name': 'Pemasaran Uji', 'plan_id': plan.id})
        cls.a2 = cls.env['account.analytic.account'].create({'name': 'Operasional Uji', 'plan_id': plan.id})
        cls.plan = plan
        cls.Budget = cls.env['clickerp.budget']

    def _budget(self, **kw):
        vals = {'name': 'Anggaran Uji', 'date_from': date(2031, 1, 1), 'date_to': date(2031, 12, 31), 'budget_type': 'expense',
                'line_ids': [(0, 0, {'account_id': self.a1.id, 'budget_amount': 12000}), (0, 0, {'account_id': self.a2.id, 'budget_amount': 6000})]}
        vals.update(kw)
        return self.Budget.create(vals)

    def _aal(self, account, amount, d):
        col = self.plan._column_name()
        return self.env['account.analytic.line'].create({'name': 'x', 'amount': amount, 'date': d, col: account.id})

    def test_state_flow(self):
        b = self._budget()
        self.assertEqual(b.state, 'draft')
        b.action_budget_confirm()
        self.assertEqual(b.state, 'confirmed')
        with self.assertRaises(UserError):
            b.unlink()
        b.action_budget_draft()
        self.assertEqual(b.state, 'draft')
        b.action_budget_cancel()
        self.assertEqual(b.state, 'canceled')
        b.action_budget_draft()
        with self.assertRaises(UserError):
            self._budget(line_ids=[]).action_budget_confirm()      # tanpa baris

    def test_achieved_by_type_and_period(self):
        self._aal(self.a1, -3000, date(2031, 3, 5))
        self._aal(self.a1, -1000, date(2031, 6, 5))
        self._aal(self.a1, 500, date(2031, 6, 6))                  # pendapatan, tidak dihitung pada tipe Beban
        self._aal(self.a1, -9999, date(2032, 1, 1))                # di luar periode
        b = self._budget()
        l1 = b.line_ids.filtered(lambda l: l.account_id == self.a1)
        self.assertEqual(l1.achieved_amount, 4000)
        self.assertAlmostEqual(l1.achieved_percentage, 4000 / 12000 * 100, places=3)
        rev = self._budget(budget_type='revenue')
        self.assertEqual(rev.line_ids.filtered(lambda l: l.account_id == self.a1).achieved_amount, 500)
        both = self._budget(budget_type='both')
        self.assertEqual(both.line_ids.filtered(lambda l: l.account_id == self.a1).achieved_amount, -3500)
        self.assertEqual(b.achieved_amount, 4000)
        self.assertEqual(b.budget_amount, 18000)

    def test_theoretical_prorata(self):
        past = self._budget(date_from=date(2020, 1, 1), date_to=date(2020, 12, 31))
        self.assertEqual(past.theoretical_amount, past.budget_amount)          # periode sudah lewat → 100%
        future = self._budget(date_from=date(2040, 1, 1), date_to=date(2040, 12, 31))
        self.assertEqual(future.theoretical_amount, 0)

    def test_revise_keeps_history(self):
        b = self._budget()
        b.action_budget_confirm()
        act = b.action_budget_revise()
        new = self.Budget.browse(act['res_id'])
        self.assertEqual((b.state, new.state, new.revision_of_id, b.revised_by_id), ('revised', 'draft', b, new))
        self.assertEqual(new.budget_amount, 18000)
        with self.assertRaises(UserError):
            b.action_budget_revise()

    def test_generate_periods(self):
        b = self._budget()
        wiz = self.env['clickerp.budget.generate'].create({'budget_id': b.id, 'periodicity': 'quarter', 'name_prefix': 'Triwulan'})
        res = wiz.action_generate()
        created = self.Budget.search(res['domain'])
        self.assertEqual(len(created), 4)
        self.assertEqual(sum(created.mapped('budget_amount')), 18000.0)
        self.assertEqual(min(created.mapped('date_from')), date(2031, 1, 1))
        self.assertEqual(max(created.mapped('date_to')), date(2031, 12, 31))
        self.assertTrue(all(c.state == 'draft' for c in created))

    def test_validations(self):
        with self.assertRaises(ValidationError):
            self._budget(date_from=date(2031, 5, 1), date_to=date(2031, 4, 1))
        with self.assertRaises(ValidationError):
            self._budget(line_ids=[(0, 0, {'account_id': self.a1.id, 'budget_amount': -1})])
        with self.assertRaises(Exception):
            with self.cr.savepoint():
                self._budget(line_ids=[(0, 0, {'account_id': self.a1.id, 'budget_amount': 1}), (0, 0, {'account_id': self.a1.id, 'budget_amount': 2})])

    def test_report(self):
        self._aal(self.a1, -2000, date(2033, 2, 1))
        b = self._budget(date_from=date(2033, 1, 1), date_to=date(2033, 12, 31))
        b.action_budget_confirm()
        rep = self.env.ref('clickerp_account_budget.report_budget')
        data = rep.clickerp_get_report({'date_from': '2033-01-01', 'date_to': '2033-12-31'})
        row = next(l for l in data['lines'] if l['name'] == 'Anggaran Uji')
        self.assertEqual((row['columns'][0]['raw'], row['columns'][2]['raw']), (18000.0, 2000.0))
        kids = rep.clickerp_unfold({'date_from': '2033-01-01', 'date_to': '2033-12-31'}, row['unfold_token'])
        self.assertEqual({k['name'] for k in kids}, {self.a1.display_name, self.a2.display_name})

    def test_acl(self):
        u = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_bud', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.Budget.with_user(u).create({'name': 'x', 'date_from': date(2031, 1, 1), 'date_to': date(2031, 2, 1)})
