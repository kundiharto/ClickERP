from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_plm')
class TestPlm(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.prod = env['product.product'].create({'name': 'PLM Jadi', 'type': 'consu'})
        cls.a = env['product.product'].create({'name': 'PLM A', 'type': 'consu'})
        cls.b = env['product.product'].create({'name': 'PLM B', 'type': 'consu'})
        cls.c = env['product.product'].create({'name': 'PLM C', 'type': 'consu'})
        cls.wc = env['mrp.workcenter'].create({'name': 'PLM WC'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.prod.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.a.id, 'product_qty': 2}), (0, 0, {'product_id': cls.b.id, 'product_qty': 1})],
            'operation_ids': [(0, 0, {'name': 'Rakit', 'workcenter_id': cls.wc.id, 'time_cycle_manual': 10})],
        })
        cls.eco = env['clickerp.eco'].create({'title': 'Ganti bahan', 'product_tmpl_id': cls.prod.product_tmpl_id.id, 'bom_id': cls.bom.id})

    def _to_final_stage(self, eco):
        eco.action_next_stage()
        eco.action_next_stage()
        self.assertTrue(eco.stage_id.final)

    def test_01_revision_is_inactive_copy_with_version(self):
        self.eco.action_new_revision()
        new = self.eco.new_bom_id
        self.assertFalse(new.active)
        self.assertEqual(new.version, 2)
        self.assertEqual(new.previous_bom_id, self.bom)
        self.assertEqual(len(new.bom_line_ids), 2)
        self.assertEqual(self.eco.state, 'progress')
        self.assertTrue(self.bom.eco_locked)

    def test_02_changes_diff(self):
        self.eco.action_new_revision()
        new = self.eco.new_bom_id
        new.bom_line_ids.filtered(lambda l: l.product_id == self.a).product_qty = 3
        new.bom_line_ids.filtered(lambda l: l.product_id == self.b).unlink()
        self.env['mrp.bom.line'].create({'bom_id': new.id, 'product_id': self.c.id, 'product_qty': 5})
        self.eco.action_compute_changes()
        kinds = {c.name: c.kind for c in self.eco.change_ids}
        self.assertEqual(kinds['PLM A'], 'changed')
        self.assertEqual(kinds['PLM B'], 'removed')
        self.assertEqual(kinds['PLM C'], 'added')

    def test_03_apply_requires_approval_and_swaps_bom(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.assertEqual(self.eco.approvals_pending, 1)
        self.assertFalse(self.eco.can_apply)
        with self.assertRaises(UserError):
            self.eco.action_apply()
        self.eco.approval_ids.action_approve()
        self.assertTrue(self.eco.can_apply)
        self.eco.action_apply()
        self.assertEqual(self.eco.state, 'done')
        self.assertFalse(self.bom.active)
        self.assertTrue(self.eco.new_bom_id.active)

    def test_04_rejection_blocks(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.eco.approval_ids.action_reject()
        self.assertFalse(self.eco.can_apply)

    def test_05_scheduled_effectivity(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.eco.approval_ids.action_approve()
        self.eco.write({'effectivity': 'date', 'effectivity_date': fields.Datetime.now() + timedelta(days=3)})
        self.eco.action_apply()
        self.assertNotEqual(self.eco.state, 'done')
        self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertNotEqual(self.eco.state, 'done')
        self.eco.effectivity_date = fields.Datetime.now() - timedelta(minutes=1)
        self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertEqual(self.eco.state, 'done')

    def test_06_stage_blocked_by_pending_mandatory(self):
        self.eco.action_new_revision()
        self.eco.action_next_stage()
        self.eco.action_next_stage()           # tahap Persetujuan (final)
        with self.assertRaises(UserError):
            self.eco.action_next_stage()       # sudah akhir

    def test_07_cancel_removes_unused_revision(self):
        self.eco.action_new_revision()
        new_id = self.eco.new_bom_id.id
        self.eco.action_cancel()
        self.assertEqual(self.eco.state, 'cancel')
        self.assertFalse(self.env['mrp.bom'].with_context(active_test=False).browse(new_id).exists())
