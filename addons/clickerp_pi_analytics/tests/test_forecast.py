from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import tagged

from odoo.addons.clickerp_pi_analytics.models.forecast import confidence

from .common import AnalyticsCommon


@tagged('post_install', '-at_install', 'clickerp_pi_analytics')
class TestForecast(AnalyticsCommon):

    def history(self, product, quantities, **kw):
        """Satu permintaan per bulan; angka terakhir = bulan lalu."""
        first = fields.Date.context_today(self.env['res.users']).replace(day=15) - relativedelta(months=len(quantities))
        for i, qty in enumerate(quantities):
            if qty:
                days = (self.now.date() - (first + relativedelta(months=i))).days
                self.ask('Riwayat', product, qty=qty, days_ago=days, **kw)

    def test_linear_demand_is_forecast_accurately(self):
        product = self.make_product('Naik Teratur')
        self.history(product, [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32])
        data = self.env['pi.demand.forecast'].with_user(self.sales).product(product)
        self.assertEqual(data['months'], 12)
        for item, expected in zip(data['forecast'], (34, 36, 38)):
            self.assertAlmostEqual(item['value'], expected, delta=0.1)
        self.assertEqual(data['confidence'], 'high')

    def test_short_history_gives_no_number(self):
        product = self.make_product('Baru')
        self.history(product, [5, 6])
        data = self.env['pi.demand.forecast'].product(product)
        self.assertEqual((data['forecast'], data['confidence'], data['method']), ([], False, 'data_belum_cukup'))

    def test_current_month_internal_and_cancelled_are_ignored(self):
        product = self.make_product('Disaring')
        self.history(product, [4, 4, 4])
        self.history(product, [100, 100, 100], origin='internal')
        self.ask('Bulan ini', product, qty=999, days_ago=0)
        cancelled = self.ask('Batal', product, qty=500, days_ago=(self.now.date() - (self.now.date().replace(day=15) - relativedelta(months=1))).days)
        self.env.cr.execute("UPDATE pi_inquiry SET state = 'cancelled' WHERE id = %s", (cancelled.inquiry_id.id,))
        self.env.invalidate_all()
        self.assertEqual(self.env['pi.demand.forecast'].product(product)['total'], 12)

    def test_units_are_converted(self):
        product = self.make_product('Lusinan')
        self.history(product, [1, 1, 1], uom_id=self.env.ref('uom.product_uom_dozen').id)
        self.assertEqual(self.env['pi.demand.forecast'].product(product)['total'], 36)

    def test_confidence_is_modest(self):
        self.assertFalse(confidence([1.0] * 2, 0.0))
        self.assertEqual(confidence([1.0] * 4, 0.0), 'low')
        self.assertEqual(confidence([1.0] * 8, 0.1), 'medium')
        self.assertEqual(confidence([1.0] * 12, 0.1), 'high')
        self.assertEqual(confidence([1.0] * 12, 0.9), 'low')
        self.assertEqual(confidence([5.0, 0.0, 0.0] * 5, 0.1), 'low')
