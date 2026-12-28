from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_commission import CommissionCase


@tagged('post_install', '-at_install')
class TestGaps(CommissionCase):
    """Faktur lunas yang belum menghasilkan komisi: siapa penjualnya, apa sebabnya, dan ke mana melengkapinya."""

    def gaps(self, period=None):
        return {(g.user_id.name or '', g.reason): g.invoice_count for g in (period or self.period()).gap_ids}

    def test_grouped_by_seller_and_cause(self):
        self.plan.employee_ids = self.employee
        for day in (1, 2):
            self.full(date(2026, 6, day), user=self.leader)         # belum punya data karyawan
        self.full(date(2026, 6, 3), user=self.budi)                 # belum masuk skema
        self.full(date(2026, 6, 4))                                 # Ani, berkomisi
        period = self.period()
        self.assertEqual(self.gaps(period), {(self.leader.name, 'no_employee'): 2, (self.budi.name, 'no_plan'): 1})
        self.assertEqual(period.gap_count, 3)
        self.assertFalse(period.unassigned)

    def test_plan_that_does_not_cover_the_invoice(self):
        self.plan.employee_ids = self.mate
        self._plan(self.employee, kind='hunter')
        self.full(date(2025, 3, 1))
        self.full(date(2026, 6, 5))                                 # pelanggan lama, skemanya hanya untuk yang baru
        self.assertEqual(self.gaps(), {(self.ani.name, 'mismatch'): 1})

    def test_invoice_without_a_seller(self):
        order = self.full()
        order.invoice_ids.invoice_user_id = False
        self.assertEqual(self.gaps(), {('', 'no_seller'): 1})
        action = self.period().gap_ids.action_complete()
        self.assertEqual((action['res_model'], self.env['account.move'].search(action['domain'])), ('account.move', order.invoice_ids))

    def test_link_opens_what_is_missing(self):
        self.plan.employee_ids = self.employee
        self.full(date(2026, 6, 1), user=self.leader)
        self.full(date(2026, 6, 3), user=self.budi)
        rows = {g.reason: g for g in self.period().gap_ids}
        self.assertEqual(rows['no_employee'].action_complete()['res_model'], 'hr.employee')
        loose = self.env['hr.employee'].create({'name': self.leader.name, 'company_id': self.company.id})
        self.assertEqual(rows['no_employee'].action_complete()['res_id'], loose.id, 'data karyawan bernama sama langsung dibuka')
        self.assertEqual((rows['no_plan'].action_complete()['res_model'], rows['no_plan'].action_complete()['res_id']), ('hcm.commission.plan', self.plan.id))
        self.assertEqual(self.env['account.move'].search(rows['no_plan'].action_invoices()['domain']).invoice_user_id, self.budi)
        loose.user_id = self.leader
        self.plan.employee_ids = self.employee | self.mate | loose
        period = self.period()
        self.assertFalse(period.gap_ids)
        self.assertEqual(period.entry_ids.employee_id, loose | self.mate)

    def test_marked_once_and_gone(self):
        self.plan.employee_ids = self.employee
        self.full(user=self.budi)
        gap = self.period().gap_ids
        with self.assertRaises((AccessError, UserError)):
            gap.with_user(self.clerk).action_exempt()
        gap.with_user(self.env.user).action_exempt()
        self.assertEqual(self.rules.commission_exempt_user_ids, self.budi)
        self.assertFalse(self.period().gap_ids)
        self.rules.commission_exempt_user_ids = [Command.clear()]
        self.assertTrue(self.period().gap_ids, 'tandanya bisa dicabut di Kebijakan SDM')

    def test_marked_seller_with_a_plan_is_still_paid(self):
        self.rules.commission_exempt_user_ids = self.ani
        self.full()
        self.assertEqual(self.period().entry_ids.amount, 20)

    def test_locked_month_keeps_its_note(self):
        self.plan.employee_ids = self.employee
        self.full()
        self.full(date(2026, 6, 3), user=self.budi)
        period = self.lock(self.period())
        self.assertEqual(self.gaps(period), {(self.budi.name, 'no_plan'): 1})
