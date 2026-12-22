from odoo.tests import tagged

from .common import AnalyticsCommon


@tagged('post_install', '-at_install', 'clickerp_pi_analytics')
class TestPiAnomaly(AnalyticsCommon):

    def found(self, kind, record):
        return self.env['clickerp.anomaly'].search([('kind', '=', kind), ('res_model', '=', record._name), ('res_id', '=', record.id)])

    def test_quote_price_spike_is_found_once(self):
        product = self.make_product('Lonjakan Kutipan')
        normal = [self.quote(product, price, days_ago=60 - i) for i, price in enumerate((100, 102, 99, 101, 100, 103))]
        spike = self.quote(product, 180.0, days_ago=1)
        self.env['clickerp.anomaly'].run_scan()
        self.env['clickerp.anomaly'].run_scan()
        anomaly = self.found('pi_quote_price', spike)
        self.assertEqual(len(anomaly), 1)
        self.assertEqual((anomaly.actual, anomaly.partner_id), (180.0, self.supplier))
        self.assertFalse(self.found('pi_quote_price', normal[-1]))

    def test_margin_drop_is_found_and_hidden_without_cost_right(self):
        category = self.env['product.category'].create({'name': 'Kategori Margin Uji'})
        for i, cost in enumerate((600, 610, 590, 605, 595, 600)):
            self.make_version(self.make_product(f'Wajar {i}', categ_id=category.id, pi_model=f'W{i}'), purchase_cost=cost, approve=True)
        thin = self.make_version(self.make_product('Tipis', categ_id=category.id, pi_model='T'), purchase_cost=950, approve=True)
        self.env['clickerp.anomaly'].run_scan()
        anomaly = self.found('pi_margin_drop', thin)
        self.assertEqual(len(anomaly), 1)
        analyst = self.env.ref('clickerp_ai_native.group_analyst')
        (self.sales | self.pricer).write({'group_ids': [(4, analyst.id)]})
        self.assertFalse(self.env['clickerp.anomaly'].with_user(self.sales).search([('id', '=', anomaly.id)]))
        self.assertTrue(self.env['clickerp.anomaly'].with_user(self.pricer).search([('id', '=', anomaly.id)]))
