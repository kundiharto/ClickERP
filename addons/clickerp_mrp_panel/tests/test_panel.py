from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_panel')
class TestPanel(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.prod = cls.env['product.product'].create({'name': 'Panel Prod', 'type': 'consu', 'is_storable': True})
        cls.comp = cls.env['product.product'].create({'name': 'Panel Bahan', 'type': 'consu', 'is_storable': True})
        cls.bom = cls.env['mrp.bom'].create({
            'product_tmpl_id': cls.prod.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.comp.id, 'product_qty': 1})]})

    def _mo(self, **kw):
        mo = self.env['mrp.production'].create({'product_id': self.prod.id, 'bom_id': self.bom.id, 'product_qty': 2, **kw})
        mo.action_confirm()
        return mo

    def test_01_kpis_and_late_orders(self):
        base = {k['key']: k['value'] for k in self.env['clickerp.mrp.panel'].get_data()['kpis']}
        mo = self._mo(date_deadline=fields.Datetime.now() - timedelta(days=5))
        data = self.env['clickerp.mrp.panel'].get_data()
        kpis = {k['key']: k['value'] for k in data['kpis']}
        self.assertEqual(kpis['mo_late'], base['mo_late'] + 1)
        self.assertEqual(kpis['mo_shortage'], base['mo_shortage'] + 1)
        self.assertIn(mo.id, [o['id'] for o in data['late_orders']])
        self.assertEqual(len(data['throughput']), 30)

    def test_02_insight_rules(self):
        self._mo(date_deadline=fields.Datetime.now() - timedelta(days=5))
        data = self.env['clickerp.mrp.panel'].get_data()
        codes = {i['code'] for i in data['insights']}
        self.assertIn('mrp_orders_late', codes)
        self.assertIn('mrp_material_shortage', codes)

    def test_03_downtime_and_quality_block(self):
        data = self.env['clickerp.mrp.panel'].get_data(7)
        self.assertEqual(data['days'], 7)
        self.assertIn('downtime', data)
        # modul mutu tidak terpasang pada tes ini -> None, bila terpasang -> dict
        self.assertTrue(data['quality'] is None or 'pass_rate' in data['quality'])

    def test_04_rules_registered_in_insight_engine(self):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        self.assertTrue({'mrp_orders_late', 'mrp_low_oee'} <= {r['code'] for r in RULES})
