from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCoreSpecs(TransactionCase):

    def test_baris_kosong_untuk_atribut_inti(self):
        category = self.env['product.category'].create({'name': 'Kategori Uji Inti'})
        product = self.env['product.template'].create({'name': 'Alat Uji Inti', 'categ_id': category.id})
        attrs = self.env['pi.spec.attribute'].create([
            {'name': 'Rentang Uji', 'value_type': 'range', 'required': True, 'category_ids': [(6, 0, category.ids)]},
            {'name': 'Tahan Air Uji', 'value_type': 'boolean', 'required': True, 'category_ids': [(6, 0, category.ids)]},
            {'name': 'Opsional Uji', 'value_type': 'text', 'category_ids': [(6, 0, category.ids)]},
        ])
        revision = product.pi_spec_revision
        product.action_pi_prepare_core_specs()
        product.action_pi_prepare_core_specs()
        lines = product.pi_spec_ids.filtered(lambda s: s.attribute_id in attrs)
        self.assertEqual(lines.attribute_id, attrs[0])
        self.assertFalse(lines.filled)
        self.assertFalse(lines.source)
        self.assertEqual(product.pi_spec_revision, revision)

    def test_tanpa_atribut_inti_beri_petunjuk(self):
        self.env['pi.spec.attribute'].search([]).write({'required': False})
        product = self.env['product.template'].create({'name': 'Tanpa Inti'})
        with self.assertRaises(UserError):
            product.action_pi_prepare_core_specs()
