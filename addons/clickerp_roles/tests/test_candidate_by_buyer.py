from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_insights_adapter import AdapterCase


@tagged('post_install', '-at_install', 'clickerp_roles', 'candidate_by_buyer')
class TestCandidateByBuyer(AdapterCase):
    """Staf Pembelian mengusulkan produk baru; yang lain tetap diputuskan orang lain."""

    def candidate(self, **vals):
        return self.env['product.template'].with_user(self.supply).with_context(default_pi_state='candidate').create({'name': 'Detektor Usulan', **vals})

    def test_a_candidate_cannot_be_sold_or_bought(self):
        product = self.candidate(sale_ok=True, purchase_ok=True)
        self.assertEqual((product.pi_state, product.sale_ok, product.purchase_ok), ('candidate', False, False))
        self.assertEqual(len(product.product_variant_ids), 1)
        product.write({'name': 'Detektor Usulan A', 'pi_brand': 'Merek A', 'pi_model': 'X1'})
        self.assertEqual(product.name, 'Detektor Usulan A')

    def test_only_candidates_can_be_created(self):
        Product = self.env['product.template'].with_user(self.supply)
        with self.assertRaisesRegex(AccessError, 'Kandidat Produk'):
            Product.create({'name': 'Langsung Aktif'})
        with self.assertRaises(AccessError):
            self.env['product.product'].with_user(self.supply).create({'name': 'Lewat Varian'})
        with self.assertRaises((AccessError, UserError)):
            Product.create({'name': 'Status Titipan', 'pi_state': 'active'})

    def test_the_proposer_cannot_release_it(self):
        product = self.candidate(pi_brand='Merek A', pi_model='X1')
        for vals in ({'pi_state': 'active'}, {'sale_ok': True}, {'purchase_ok': True}):
            with self.assertRaises((AccessError, UserError)), self.env.cr.savepoint():
                product.write(vals)
            product.invalidate_recordset()
            self.assertFalse(product.sale_ok or product.purchase_ok)
        product.action_pi_submit_review()
        self.assertEqual(product.pi_state, 'under_review')
        with self.assertRaises(AccessError):
            product.write({'name': 'Diganti saat ditinjau'})
        for action in (product.action_pi_approve, product.action_pi_activate):
            with self.assertRaises((AccessError, UserError)):
                action()
        self.assertFalse(product.sudo().purchase_ok)

    def test_other_products_stay_read_only(self):
        peer = self.person('Pembelian Rekan', 'role_supply')
        product = self.candidate()
        with self.assertRaises(AccessError):
            product.with_user(peer).write({'name': 'Diubah rekan'})
        with self.assertRaises(AccessError):
            self.product.product_tmpl_id.with_user(self.supply).write({'list_price': 1})
        with self.assertRaises(AccessError):
            product.unlink()

    def test_sales_still_cannot_create_products(self):
        with self.assertRaisesRegex(AccessError, 'Staf Pembelian'):
            self.env['product.template'].with_user(self.sales).with_context(default_pi_state='candidate').create({'name': 'Usulan Sales'})

    def test_new_candidate_joins_the_search_it_came_from(self):
        request = self.env['pi.discovery.request'].sudo().create({'requirement_summary': 'Detektor gas H2S portabel\nRentang 0-100 ppm'}).with_user(self.supply)
        action = request.action_new_candidate()
        self.assertEqual((action['res_model'], action['context']['default_name']), ('product.template', 'Detektor gas H2S portabel'))
        product = self.env['product.template'].with_user(self.supply).with_context(**action['context']).create({'name': action['context']['default_name']})
        self.assertEqual(request.option_ids.product_tmpl_id, product)
        with self.assertRaises(AccessError):
            request.with_user(self.sales).action_new_candidate()
