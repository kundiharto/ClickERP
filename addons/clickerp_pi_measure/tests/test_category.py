from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import MeasureCommon


@tagged('post_install', '-at_install')
class TestCategory(MeasureCommon):

    def propose(self, name, user=None, **vals):
        return self.env['pi.category.proposal'].with_user(user or self.sales).create({'name': name, **vals})

    def test_only_product_admin_creates_categories(self):
        for user in (self.buyer, self.sales, self.tech):
            with self.assertRaises(AccessError):
                self.env['product.category'].with_user(user).create({'name': 'Alat Baru Sekali'})
        category = self.env['product.category'].with_user(self.admin_product).create({'name': 'Alat Baru Sekali'})
        self.assertTrue(category.id)

    def test_manager_of_products_without_the_role_is_refused_kindly(self):
        self.buyer.group_ids += self.env.ref('product.group_product_manager')
        with self.assertRaisesRegex(AccessError, 'Usulkan Kategori'):
            self.env['product.category'].with_user(self.buyer).name_create('Alat Lain Lagi')

    def test_own_categories_may_share_a_name(self):
        """Seperti bawaan Odoo: "Aksesori" boleh ada di bawah dua induk. Yang dijaga hanya kategori katalog."""
        Category = self.env['product.category'].with_user(self.admin_product)
        first = Category.create({'name': 'Rak Kvartal', 'parent_id': self.category('pressure_gauge').id})
        twin = Category.create({'name': 'Rak Kvartal'})
        twin.name = 'rak kvartal'
        self.assertEqual(self.env['product.category']._pi_same_terms(['Rak Kvartal']), first | twin)

    def test_admin_cannot_create_a_synonym_twin(self):
        Category = self.env['product.category'].with_user(self.admin_product)
        for name in ('Manometer', 'GAUGE  tekanan', 'pressure gauge'):
            with self.assertRaisesRegex(ValidationError, 'Pressure Gauge'):
                Category.create({'name': name})
        with self.assertRaises(ValidationError):
            self.category('barometer').with_user(self.admin_product).write({'name': 'Manometer'})
        self.category('barometer').with_user(self.admin_product).write({'name': 'Barometer Digital'})

    def test_proposal_finds_similar_ones(self):
        proposal = self.propose('Manometer tekanan rendah')
        self.assertIn(self.category('pressure_gauge'), proposal.similar_ids)
        self.assertEqual((proposal.state, proposal.proposed_by), ('candidate', self.sales))

    def test_existing_or_waiting_names_are_answered_at_once(self):
        with self.assertRaisesRegex(UserError, 'Pressure Gauge'):
            self.propose('manometer')
        self.propose('Pengukur Kelistrikan Otak')
        with self.assertRaisesRegex(UserError, 'menunggu'):
            self.propose('pengukur kelistrikan otak', user=self.buyer)

    def test_approve_creates_the_category_with_a_code(self):
        proposal = self.propose('Pengukur Kelistrikan Otak', name_en='Brain Wave Meter', parent_id=self.category('electrical_instruments').id)
        with self.assertRaises(AccessError):
            proposal.with_user(self.buyer).action_approve()
        proposal.with_user(self.admin_product).action_approve()
        self.assertEqual((proposal.state, proposal.category_id.code, proposal.category_id.parent_id.code), ('approved', 'brain_wave_meter', 'electrical_instruments'))
        with self.assertRaises(UserError):
            proposal.with_user(self.admin_product).action_reject()

    def test_merge_turns_the_name_into_a_synonym(self):
        proposal = self.propose('Penunjuk Tekanan Pipa').with_user(self.admin_product)
        with self.assertRaises(UserError):
            proposal.action_merge()
        proposal.use_category_id = self.category('pressure_gauge')
        proposal.action_merge()
        self.assertEqual(self.env['product.category']._pi_same_terms(['penunjuk tekanan pipa']).code, 'pressure_gauge')
        self.assertIn('manometer', self.category('pressure_gauge').synonyms)

    def test_reject_needs_a_note_and_status_is_protected(self):
        proposal = self.propose('Sesuatu yang Aneh')
        with self.assertRaises(UserError):
            proposal.with_user(self.admin_product).action_reject()
        with self.assertRaises(AccessError):
            proposal.write({'state': 'approved'})
        proposal.with_user(self.admin_product).decision_note = 'Bukan alat ukur.'
        proposal.with_user(self.admin_product).action_reject()
        self.assertEqual((proposal.state, proposal.decided_by), ('rejected', self.admin_product))

    def test_one_main_and_many_secondary_categories(self):
        product = self.make_product(categ_id=self.category('thermohygrometer').id, pi_secondary_categ_ids=[
            (6, 0, (self.category('multifunction_environment') | self.category('temperature_data_logger')).ids)])
        codes = product._pi_all_categories().mapped('code')
        self.assertEqual(codes[0], 'thermohygrometer')
        self.assertLessEqual({'measuring_instruments', 'environment_safety', 'temperature_data_logger'}, set(codes))

    def test_products_share_the_contact_industries(self):
        industries = self.env.ref('base.res_partner_industry_A') | self.env['res.partner.industry'].search([('code', '=', 'food_beverage')])
        product = self.make_product(pi_industry_ids=[(6, 0, industries.ids)])
        self.assertEqual(product.pi_industry_ids, industries)
        self.assertEqual(self.env['product.template']._fields['pi_industry_ids'].comodel_name, self.env['res.partner']._fields['industry_id'].comodel_name)
