from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestQuotationToOrder(SourcingCommon):
    """Kutipan yang masih berlaku menjadi draf permintaan pembelian dengan satu tombol."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['clickerp.approval.gate'].search([('model_id.model', '=', 'purchase.order')]).active = False
        cls.product = cls.env['product.template'].create({'name': 'Detektor Gas', 'type': 'consu', 'purchase_ok': True, 'standard_price': 5.0})

    def line(self, product=None, price=100.0, min_qty=1.0, moq=0.0, days=14):
        return {'product_tmpl_id': (product or self.product).id, 'unit_price': price, 'min_qty': min_qty, 'moq': moq, 'lead_time_days': days}

    def order_from(self, quotation, user=None):
        action = quotation.with_user(user or self.buyer).action_create_purchase_order()
        self.assertEqual(action['res_model'], 'purchase.order')
        return self.env['purchase.order'].browse(action['res_id'])

    def test_order_is_filled_from_the_quotation(self):
        term = self.env['account.payment.term'].create({'name': 'Net 14 Uji'})
        incoterm = self.env['account.incoterms'].search([], limit=1)
        quotation = self.make_quotation(product=self.product, verify=True, lines=[self.line(price=120.0, moq=5)], payment_term_id=term.id, incoterm_id=incoterm.id)
        order = self.order_from(quotation)
        self.assertEqual((order.state, order.partner_id, order.currency_id, order.user_id), ('draft', self.supplier, self.fcy, self.buyer))
        self.assertEqual((order.payment_term_id, order.incoterm_id, order.pi_quotation_id), (term, incoterm, quotation))
        self.assertIn(quotation.name, order.origin)
        line = order.order_line
        self.assertEqual((line.product_id.product_tmpl_id, line.product_qty, line.price_unit), (self.product, 5, 120.0))
        self.assertEqual((line.date_planned - order.date_order).days, 14)

    def test_vendor_payment_term_is_used_when_the_quotation_has_none(self):
        term = self.env['account.payment.term'].create({'name': 'Net 45 Uji'})
        self.supplier.with_company(self.company).property_supplier_payment_term_id = term
        self.assertEqual(self.order_from(self.make_quotation(product=self.product, verify=True)).payment_term_id, term)

    def test_price_tiers_become_one_line_that_follows_the_quantity(self):
        quotation = self.make_quotation(product=self.product, verify=True, lines=[
            self.line(price=80.0, min_qty=50), self.line(price=100.0, min_qty=1), self.line(price=90.0, min_qty=10)])
        order = self.order_from(quotation)
        self.assertEqual((order.order_line.product_qty, order.order_line.price_unit), (1, 100.0))
        order.order_line.product_qty = 12
        self.assertEqual(order.order_line.price_unit, 90.0)

    def test_minimum_order_picks_its_own_tier(self):
        quotation = self.make_quotation(product=self.product, verify=True, lines=[
            self.line(price=100.0, min_qty=1, moq=10), self.line(price=90.0, min_qty=10, moq=10)])
        order = self.order_from(quotation)
        self.assertEqual((order.order_line.product_qty, order.order_line.price_unit), (10, 90.0))
        self.assertFalse(order.moq_note)

    def test_quotation_price_wins_over_another_price_of_the_same_vendor(self):
        self.env['product.supplierinfo'].create({'partner_id': self.supplier.id, 'product_tmpl_id': self.product.id, 'price': 10.0, 'currency_id': self.fcy.id})
        order = self.order_from(self.make_quotation(product=self.product, verify=True, lines=[self.line(price=100.0)]))
        self.assertEqual(order.order_line.price_unit, 100.0)

    def test_second_click_opens_the_same_draft(self):
        quotation = self.make_quotation(product=self.product, verify=True)
        order = self.order_from(quotation)
        self.assertEqual(self.order_from(quotation), order)
        self.assertEqual(self.env['purchase.order'].search_count([('pi_quotation_id', '=', quotation.id)]), 1)
        order.button_cancel()
        self.assertNotEqual(self.order_from(quotation), order, 'yang dibatalkan tidak dipakai lagi')

    def test_confirmed_order_does_not_block_a_repeat_order(self):
        quotation = self.make_quotation(product=self.product, verify=True)
        order = self.order_from(quotation)
        internal(order).write({'state': 'purchase'})
        self.assertNotEqual(self.order_from(quotation), order)

    def test_only_usable_quotations(self):
        with self.assertRaises(UserError):
            self.make_quotation(product=self.product).action_create_purchase_order()
        expired = self.make_quotation(product=self.product, verify=True)
        internal(expired).write({'valid_from_date': self.today - timedelta(days=30), 'valid_until_date': self.today - timedelta(days=2)})
        with self.assertRaises(UserError):
            expired.with_user(self.buyer).action_create_purchase_order()

    def test_products_that_may_not_be_bought_are_left_out_and_named(self):
        candidate = self.env['product.template'].create({'name': 'Barang Kandidat', 'type': 'consu', 'purchase_ok': False})
        quotation = self.make_quotation(product=self.product, verify=True, lines=[self.line(), self.line(candidate)])
        order = self.order_from(quotation)
        self.assertEqual(order.order_line.product_id.product_tmpl_id, self.product)
        self.assertIn('Barang Kandidat', order.quote_note)
        only = self.make_quotation(product=candidate, verify=True, supplier_reference='K-1')
        with self.assertRaisesRegex(UserError, 'Barang Kandidat'):
            only.with_user(self.buyer).action_create_purchase_order()

    def test_only_purchasing_may_do_it(self):
        quotation = self.make_quotation(product=self.product, verify=True)
        for user in (self.sales, self.finance):
            with self.assertRaises(AccessError):
                quotation.with_user(user).action_create_purchase_order()

    def test_expired_quotation_is_shown_before_confirming(self):
        quotation = self.make_quotation(product=self.product, verify=True)
        order = self.order_from(quotation)
        self.assertFalse(order.quote_note)
        internal(quotation).write({'valid_from_date': self.today - timedelta(days=30), 'valid_until_date': self.today - timedelta(days=2)})
        order.invalidate_recordset(['quote_note'])
        self.assertIn('Detektor Gas', order.quote_note)
        with Form(order) as form:
            self.assertIn('Detektor Gas', form.quote_note)
        order.with_user(self.buyer).button_confirm()
        self.assertEqual(order.state, 'purchase', 'peringatan, bukan larangan')
        self.assertFalse(order.quote_note)
