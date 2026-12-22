from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_budget', 'zf1')
class TestBudgetPeriodDefault(TransactionCase):
    def test_period_defaults_to_fiscal_year(self):
        fy = self.env.company.compute_fiscalyear_dates(fields.Date.context_today(self.env.user))
        b = self.env['clickerp.budget'].create({'name': 'Anggaran ZF'})
        self.assertEqual((b.date_from, b.date_to), (fy['date_from'], fy['date_to']))
