from odoo.exceptions import RedirectWarning, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval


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

    # ------------------------------------------------------------------ petunjuknya bisa diklik
    def _without_core(self):
        """Produk di kategori turunan: tidak ada atribut inti yang berlaku baginya."""
        self.env['pi.spec.attribute'].search([]).write({'required': False})
        parent = self.env['product.category'].create({'name': 'Anemometer Uji'})
        child = self.env['product.category'].create({'name': 'Thermo-Anemometer Uji', 'parent_id': parent.id})
        return parent, child, self.env['product.template'].create({'name': 'Alat Uji Turunan', 'categ_id': child.id})

    def test_tombol_membuka_atribut_kategorinya(self):
        parent, child, product = self._without_core()
        admin = new_test_user(self.env, 'inti_admin', groups='base.group_user,clickerp_pi_core.group_pi_product_admin')
        with self.assertRaises(RedirectWarning) as caught:
            product.with_user(admin).action_pi_prepare_core_specs()
        message, action, button, context = caught.exception.args
        self.assertIn(child.display_name, message)
        self.assertEqual((action, button), (self.env.ref('clickerp_pi_dossier.action_pi_spec_attribute').id, 'Buka Atribut Spesifikasi'))
        self.assertEqual((context['spec_category_ids'], context['default_category_ids'], context['default_required']), ([child.id, parent.id], child.ids, True))

        # tujuannya benar-benar terbuka, dan saringannya hanya memuat atribut yang berlaku bagi kategorinya
        Attribute = self.env['pi.spec.attribute'].with_user(admin).with_context(**context)
        own, inherited, other = Attribute.create([
            {'name': 'Khusus Uji'}, {'name': 'Induk Uji', 'category_ids': [(6, 0, parent.ids)]},
            {'name': 'Lain Uji', 'category_ids': [(6, 0, self.env['product.category'].create({'name': 'Lain Uji'}).ids)]}])
        self.assertEqual((own.category_ids, own.required), (child, True))
        node = Attribute.get_views([(False, 'search')])['views']['search']['arch'].split('name="for_category"')[1].split('/>')[0]
        domain = safe_eval(node.split('domain="')[1].split('"')[0], {'context': context})
        self.assertEqual((own | inherited | other).filtered_domain(domain), own | inherited)
        # sesudah ditandai inti, pekerjaannya bisa dilanjutkan
        self.assertTrue(product.with_user(admin).action_pi_prepare_core_specs())

    def test_yang_tidak_berhak_tahu_siapa_yang_mengerjakan(self):
        _parent, _child, product = self._without_core()
        reader = new_test_user(self.env, 'inti_pembaca', groups='base.group_user,clickerp_pi_core.group_pi_user')
        with self.assertRaises(UserError) as caught:
            product.with_user(reader).action_pi_prepare_core_specs()
        self.assertNotIsInstance(caught.exception, RedirectWarning)
        self.assertIn('dikerjakan oleh', str(caught.exception))
        self.assertNotIn('Tandai atributnya di', str(caught.exception))
