from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_planning')
class TestPlanning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.wc1 = env['mrp.workcenter'].create({'name': 'Mesin A'})
        cls.wc2 = env['mrp.workcenter'].create({'name': 'Mesin B'})
        cls.wc1.alternative_workcenter_ids = cls.wc2
        cls.prod = env['product.product'].create({'name': 'Barang Plan', 'type': 'consu'})
        cls.comp = env['product.product'].create({'name': 'Bahan Plan', 'type': 'consu'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.prod.product_tmpl_id.id, 'product_qty': 1, 'allow_operation_dependencies': True,
            'bom_line_ids': [(0, 0, {'product_id': cls.comp.id, 'product_qty': 1})],
            'operation_ids': [
                (0, 0, {'name': 'Op1', 'workcenter_id': cls.wc1.id, 'time_cycle_manual': 60, 'sequence': 1}),
                (0, 0, {'name': 'Op2', 'workcenter_id': cls.wc1.id, 'time_cycle_manual': 60, 'sequence': 2}),
            ],
        })

    def _mo(self, planned=True):
        mo = self.env['mrp.production'].create({'product_id': self.prod.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        if planned:
            mo.button_plan()
        return mo

    def _range(self):
        now = fields.Datetime.now()
        return fields.Datetime.to_string(now - timedelta(days=1)), fields.Datetime.to_string(now + timedelta(days=30))

    def test_01_plan_data_lists_planned_and_unscheduled(self):
        mo_planned = self._mo(True)
        mo_open = self._mo(False)
        a, b = self._range()
        data = self.env['mrp.workorder'].plan_data(a, b, [self.wc1.id, self.wc2.id])
        planned_ids = {o['id'] for o in data['orders']}
        self.assertTrue(set(mo_planned.workorder_ids.ids) <= planned_ids)
        self.assertTrue(set(mo_open.workorder_ids.ids) <= {u['id'] for u in data['unscheduled']})
        info = {w['id']: w for w in data['workcenters']}
        self.assertGreater(info[self.wc1.id]['planned_minutes'], 0)

    def test_02_move_and_conflict_detection(self):
        mo1, mo2 = self._mo(), self._mo()
        wo_a = mo1.workorder_ids.sorted('sequence')[0]
        wo_b = mo2.workorder_ids.sorted('sequence')[0]
        # paksa wo_b bertumpuk dengan wo_a
        card = wo_b.plan_move(wo_a.date_start)
        self.assertIn('overlap', card['conflicts'])
        a, b = self._range()
        data = self.env['mrp.workorder'].plan_data(a, b, [self.wc1.id])
        flagged = {o['id'] for o in data['orders'] if 'overlap' in o['conflicts']}
        self.assertIn(wo_a.id, flagged)

    def test_03_move_to_alternative_workcenter_only(self):
        mo = self._mo()
        wo = mo.workorder_ids.sorted('sequence')[0]
        other = self.env['mrp.workcenter'].create({'name': 'Mesin Z'})
        with self.assertRaises(UserError):
            wo.plan_move(wo.date_start, other.id)
        card = wo.plan_move(wo.date_start + timedelta(days=1), self.wc2.id)
        self.assertEqual(card['workcenter_id'], self.wc2.id)

    def test_04_dependency_conflict(self):
        mo = self._mo()
        op1, op2 = mo.workorder_ids.sorted('sequence')
        op2.write({'blocked_by_workorder_ids': [(4, op1.id)]})
        card = op2.plan_move(op1.date_start)
        self.assertIn('dependency', card['conflicts'])

    def test_05_resolve_conflicts(self):
        mo1, mo2 = self._mo(), self._mo()
        wo_a = mo1.workorder_ids.sorted('sequence')[0]
        wo_b = mo2.workorder_ids.sorted('sequence')[0]
        wo_b.plan_move(wo_a.date_start)
        self.env['mrp.workorder'].plan_resolve_conflicts()
        a, b = self._range()
        data = self.env['mrp.workorder'].plan_data(a, b, [self.wc1.id, self.wc2.id])
        self.assertFalse([o for o in data['orders'] if 'overlap' in o['conflicts'] and o['state'] != 'done'])

    def test_06_backward_scheduling_ends_by_deadline(self):
        mo = self._mo(False)
        deadline = fields.Datetime.now() + timedelta(days=10)
        mo.date_deadline = deadline
        mo.workorder_ids[0].plan_auto('backward')
        for wo in mo.workorder_ids:
            self.assertTrue(wo.date_finished)
            self.assertLessEqual(wo.date_finished, deadline)
        ops = mo.workorder_ids.sorted('sequence')
        self.assertTrue(all(w.date_start for w in ops))

    def test_07_forward_auto_all(self):
        mo = self._mo(False)
        n = self.env['mrp.workorder'].plan_auto_all('forward')
        self.assertGreaterEqual(n, 1)
        self.assertTrue(all(w.date_start for w in mo.workorder_ids))

    def test_plan_data_with_only_running_or_done_workorders(self):
        """Rentang yang hanya memuat work order berjalan/selesai tidak memicu galat SQL "IN ()"."""
        mo = self._mo(True)
        first, second = mo.workorder_ids.sorted('id')
        first.button_start()
        second.write({'state': 'done'})
        self.assertFalse(mo.workorder_ids.filtered(lambda w: w.state in ('ready', 'blocked')))
        a, b = self._range()
        data = self.env['mrp.workorder'].plan_data(a, b, [self.wc1.id])
        self.assertIn(first.id, {o['id'] for o in data['orders']})
