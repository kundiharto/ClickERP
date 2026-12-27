from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_closing', 'zf1')
class TestClosingPeriodDefault(TransactionCase):
    def test_period_defaults_to_last_finished_fiscal_year(self):
        self.env.company.clickerp_month_closing = False
        now = self.env.company.compute_fiscalyear_dates(fields.Date.context_today(self.env.user))
        prev = self.env.company.compute_fiscalyear_dates(now['date_from'] - timedelta(days=1))
        got = self.env['clickerp.closing'].default_get(['date_from', 'date_to'])
        self.assertEqual((fields.Date.to_date(got.get('date_from')), fields.Date.to_date(got.get('date_to'))), (prev['date_from'], prev['date_to']))
