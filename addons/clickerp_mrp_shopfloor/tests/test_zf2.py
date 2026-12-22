from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_mrp_shopfloor', 'zf2')
class TestCopySteps(TransactionCase):
    """Langkah kerja disalin dari operasi lain, tanpa menggandakan yang sudah ada (ZF-041)."""

    def test_copy_steps(self):
        product = self.env['product.template'].create({'name': 'Meja ZF'})
        wc = self.env['mrp.workcenter'].create({'name': 'WC ZF'})
        bom = self.env['mrp.bom'].create({'product_tmpl_id': product.id, 'operation_ids': [
            (0, 0, {'name': 'Rakit', 'workcenter_id': wc.id}), (0, 0, {'name': 'Cat', 'workcenter_id': wc.id})]})
        src, dst = bom.operation_ids
        self.env['clickerp.mrp.step'].create([{'name': 'Ukur', 'operation_id': src.id, 'kind': 'measure', 'unit': 'cm', 'norm': 45},
                                              {'name': 'Bersihkan', 'operation_id': src.id}])
        self.env['clickerp.mrp.step'].create({'name': 'Bersihkan', 'operation_id': dst.id})
        wiz = self.env['clickerp.mrp.step.copy'].create({'operation_id': dst.id, 'source_id': src.id})
        wiz.action_copy()
        self.assertEqual(sorted(dst.step_ids.mapped('name')), ['Bersihkan', 'Ukur'])
        self.assertEqual(dst.step_ids.filtered(lambda s: s.name == 'Ukur').norm, 45)
        self.assertEqual(len(src.step_ids), 2)
