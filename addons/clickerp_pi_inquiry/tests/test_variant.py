from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from . import test_inquiry


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestVariant(test_inquiry.PiCommon):
    """Produk bervarian masuk ke Penawaran Cepat tanpa diketik ulang."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')
        cls.attribute = cls.env['product.attribute'].create({'name': 'Rentang', 'create_variant': 'always', 'value_ids': [
            (0, 0, {'name': '10 bar'}), (0, 0, {'name': '100 bar'}), (0, 0, {'name': '250 bar', 'default_extra_price': 0})]})

    customer_inquiry = test_inquiry.TestInquiry.customer_inquiry
    ready_product = test_inquiry.TestInquiry.ready_product

    def variant_product(self, name='Manometer Uji'):
        product = self.make_product(name, pi_part_number='MN-1', attribute_line_ids=[
            (0, 0, {'attribute_id': self.attribute.id, 'value_ids': [(6, 0, self.attribute.value_ids.ids)]})])
        self.verify(product)
        self.make_version(product, approve=True)
        self.assertEqual(len(product.product_variant_ids), 3)
        return product

    def variant(self, product, name):
        return product.product_variant_ids.filtered(lambda v: v.product_template_attribute_value_ids.name == name)

    def quote(self, inquiry):
        return self.env['sale.order'].browse(inquiry.with_user(self.sales).action_quick_quote()['res_id'])

    def test_simple_and_variant_lines_reach_the_quotation(self):
        simple, product = self.ready_product(), self.variant_product()
        inquiry = self.customer_inquiry([{'name': 'Testo 425', 'product_tmpl_id': simple.id, 'qty': 2},
                                         {'name': 'Manometer rentang 100 bar', 'product_tmpl_id': product.id, 'qty': 3}])
        chosen = self.variant(product, '100 bar')
        self.assertEqual(inquiry.line_ids[1].product_id, chosen, 'terisi dari teks, dan 10 bar tidak keliru cocok')
        self.assertEqual(inquiry.line_ids.mapped('match_status'), ['ready', 'ready'])
        lines = self.quote(inquiry).order_line
        self.assertEqual(lines.product_id, simple.product_variant_id | chosen)
        self.assertEqual([(l.product_uom_qty, l.price_unit) for l in lines], [(2, 1000.0), (3, 1000.0)])
        self.assertEqual(inquiry.line_ids.sale_line_id, lines)

    def test_unclear_variant_is_asked_and_named_when_left_behind(self):
        simple, product = self.ready_product(), self.variant_product()
        inquiry = self.customer_inquiry([{'name': 'Testo 425', 'product_tmpl_id': simple.id}, {'name': 'Manometer', 'product_tmpl_id': product.id}])
        line = inquiry.line_ids[1]
        self.assertFalse(line.product_id)
        self.assertEqual((line.match_status, line.next_action), ('pending', 'Pilih varian.'))
        order = self.quote(inquiry)
        self.assertEqual(order.order_line.product_id, simple.product_variant_id)
        self.assertTrue(any('Manometer' in (m.body or '') and 'Pilih varian' in m.body for m in order.message_ids))
        line.with_user(self.sales).product_id = self.variant(product, '250 bar')
        self.assertEqual(line.match_status, 'ready')
        self.assertEqual(self.quote(inquiry).order_line.product_id, self.variant(product, '250 bar'))

    def test_extra_price_and_foreign_variant(self):
        simple, product = self.ready_product(), self.variant_product()
        chosen = self.variant(product, '250 bar')
        chosen.product_template_attribute_value_ids.price_extra = 150
        inquiry = self.customer_inquiry([{'name': 'Manometer 250 bar', 'product_tmpl_id': product.id}])
        self.assertEqual(self.quote(inquiry).order_line.price_unit, 1150.0)
        with self.assertRaises(ValidationError):
            self.customer_inquiry([{'name': 'x', 'product_tmpl_id': simple.id, 'product_id': chosen.id}])

    def test_changing_product_drops_the_old_variant(self):
        simple, product = self.ready_product(), self.variant_product()
        line = self.customer_inquiry([{'name': 'Manometer 10 bar', 'product_tmpl_id': product.id}]).line_ids
        self.assertEqual(line.product_id, self.variant(product, '10 bar'))
        line.product_tmpl_id = simple
        self.assertFalse(line.product_id)
        self.assertEqual(line.match_status, 'ready')

    def test_new_customer_becomes_a_contact_once(self):
        product = self.ready_product()
        rows = [{'name': 'Testo 425', 'product_tmpl_id': product.id}]
        inquiry = self.customer_inquiry(rows, partner_id=False, customer_name='CV Rintis Zamrud', email_from='beli@rintiszamrud.test')
        order = self.quote(inquiry)
        self.assertEqual((order.partner_id.name, order.partner_id.email), ('CV Rintis Zamrud', 'beli@rintiszamrud.test'))
        self.assertEqual(inquiry.partner_id, order.partner_id)
        self.assertEqual(inquiry.lead_id.partner_id, order.partner_id)
        other = self.customer_inquiry(rows, partner_id=False, customer_name='CV Rintis Zamrud')
        with self.assertRaises(UserError) as error:
            self.quote(other)
        self.assertIn('CV Rintis Zamrud', str(error.exception))
        self.assertFalse(other.sale_order_ids)

    def test_wizard_from_lead_carries_the_variant(self):
        product = self.variant_product()
        inquiry = self.customer_inquiry([{'name': 'Manometer 100 bar', 'product_tmpl_id': product.id}])
        action = inquiry.lead_id.with_user(self.sales).action_pi_quick_quote()
        wizard = self.env['pi.quick.quote'].with_user(self.sales).browse(action['res_id'])
        order = self.env['sale.order'].browse(wizard.action_create()['res_id'])
        self.assertEqual(order.order_line.product_id, self.variant(product, '100 bar'))
