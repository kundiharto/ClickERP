from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_plm', 'zf1')
class TestEcoFill(TransactionCase):
    def test_product_and_bom_fill_each_other(self):
        p = self.env['product.product'].create({'name': 'Rakitan ZF'})
        bom = self.env['mrp.bom'].create({'product_tmpl_id': p.product_tmpl_id.id})
        f = Form(self.env['clickerp.eco'])
        f.title = 'Ubah'
        f.product_tmpl_id = p.product_tmpl_id
        self.assertEqual(f.bom_id, bom)
        f.save()
        other = self.env['clickerp.eco'].new({'bom_id': bom.id})
        warning = other._onchange_bom_id()
        self.assertEqual(other.product_tmpl_id, p.product_tmpl_id)
        self.assertIn('ECO', warning['warning']['message'])
