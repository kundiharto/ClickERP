from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_pi_core.models.util import internal


@tagged('post_install', '-at_install', 'clickerp_landed_cost')
class TestLandedCost(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.landed_cost_active = True
        cls.buyer = new_test_user(cls.env, 'impor_beli', 'base.group_user,purchase.group_purchase_user', email='impor_beli@example.com')
        cls.accountant = new_test_user(cls.env, 'impor_akun', 'base.group_user,account.group_account_user,account.group_account_invoice', email='impor_akun@example.com')
        Account = cls.env['account.account']
        cls.valuation = Account.create({'code': '998301', 'name': 'Persediaan Uji', 'account_type': 'asset_current'})
        cls.freight_account = Account.create({'code': '998302', 'name': 'Ongkos Kirim Uji', 'account_type': 'expense'})
        cls.duty_account = Account.create({'code': '998303', 'name': 'Bea Masuk Uji', 'account_type': 'expense'})
        cls.category = cls.env['product.category'].create({'name': 'Alat Impor Uji', 'property_cost_method': 'average', 'property_valuation': 'real_time',
                                                           'property_stock_valuation_account_id': cls.valuation.id})
        Product = cls.env['product.product']
        cls.light, cls.heavy = [Product.create({'name': name, 'is_storable': True, 'categ_id': cls.category.id, 'weight': weight, 'list_price': 500_000,
                                                'taxes_id': [(5,)], 'supplier_taxes_id': [(5,)]}) for name, weight in (('Alat Ringan', 1), ('Alat Berat', 6))]
        foreign = cls.env['res.country'].search([('id', '!=', cls.company.country_id.id)], limit=1)
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Luar', 'country_id': foreign.id})
        cls.forwarder = cls.env['res.partner'].create({'name': 'Ekspedisi Uji'})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Uji'})
        cls.picking = cls.receive([(cls.light, 10, 100_000), (cls.heavy, 5, 200_000)])
        cls.freight = cls.env.ref('clickerp_landed_cost.product_freight')
        cls.duty = cls.env.ref('clickerp_landed_cost.product_duty')

    @classmethod
    def receive(cls, lines, vendor=None):
        order = cls.env['purchase.order'].create({'partner_id': (vendor or cls.vendor).id, 'order_line': [
            Command.create({'product_id': product.id, 'product_qty': qty, 'price_unit': price, 'tax_ids': [(5,)]}) for product, qty, price in lines]})
        order.button_confirm()
        picking = order.picking_ids
        picking.move_ids.picked = True
        picking.button_validate()
        return picking

    def bill(self, amount, account=None, move_type='in_invoice'):
        move = self.env['account.move'].create({'move_type': move_type, 'partner_id': self.forwarder.id, 'invoice_date': fields.Date.today(), 'invoice_line_ids': [
            Command.create({'name': 'Ongkos', 'quantity': 1, 'price_unit': amount, 'account_id': (account or self.freight_account).id, 'tax_ids': [(5,)]})]})
        move.action_post()
        return move.invoice_line_ids

    def cost(self, *lines, picking=None):
        """lines: (jenis, baris tagihan, dasar pembagian)"""
        return self.env['stock.landed.cost'].with_user(self.buyer).create({'picking_ids': [Command.set((picking or self.picking).ids)], 'cost_lines': [
            Command.create({'product_id': product.id, 'name': product.name, 'source_line_id': source.id, 'split_method': method, 'price_unit': 0}) for product, source, method in lines]})

    def extra(self, cost):
        totals = {}
        for line in cost.sudo().valuation_adjustment_lines:
            totals[line.product_id] = totals.get(line.product_id, 0) + line.additional_landed_cost
        return totals.get(self.light, 0), totals.get(self.heavy, 0)

    def stock_value(self):
        self.env.flush_all()
        products = self.env['product.product'].browse((self.light | self.heavy).ids)
        products.invalidate_recordset()
        return round(sum(products.mapped('total_value')), 2)

    def ledger(self, account):
        self.env.flush_all()
        return round(sum(self.env['account.move.line'].search([('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance')), 2)

    def sell(self, product, qty):
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': qty, 'tax_ids': [(5,)]})]})
        order.action_confirm()
        order.picking_ids.move_ids.quantity = qty
        order.picking_ids.move_ids.picked = True
        order.picking_ids.button_validate()
        invoice = order._create_invoices()
        invoice.action_post()
        return order

    # ------------------------------------------------------------------ pembagian
    def test_01_two_products_two_bases(self):
        value, ledger = self.stock_value(), self.ledger(self.valuation)
        cost = self.cost((self.freight, self.bill(400_000), 'by_weight'), (self.duty, self.bill(150_000, self.duty_account), 'by_current_cost_price'))
        # berat 10 : 30; nilai 1.000.000 : 1.000.000
        preview = cost.split_preview
        cost.with_user(self.accountant).button_validate()
        self.assertEqual(self.extra(cost), (100_000 + 75_000, 300_000 + 75_000))
        self.assertEqual(self.stock_value() - value, 550_000)
        self.assertEqual(self.ledger(self.valuation) - ledger, 550_000)
        # biaya di tagihan tepat habis pindah ke persediaan
        self.assertEqual((self.ledger(self.freight_account), self.ledger(self.duty_account)), (0, 0))
        self.assertAlmostEqual(self.light.standard_price, 117_500)
        self.assertIn('Alat Berat', preview)
        self.assertIn('Bea Masuk Uji', preview)

    def test_02_preview_equals_posting(self):
        cost = self.cost((self.freight, self.bill(100_001), 'by_quantity'))
        values = [(move.product_id, extra) for _line, move, _former, extra in cost._preview_values(cost.cost_lines)]
        cost.with_user(self.accountant).button_validate()
        self.assertEqual(sorted(value for _p, value in values), sorted(cost.sudo().valuation_adjustment_lines.mapped('additional_landed_cost')))
        self.assertAlmostEqual(sum(value for _p, value in values), 100_001)

    def test_03_part_already_sold(self):
        self.sell(self.light, 4)
        cogs = self.env['account.move.line'].search([('product_id', '=', self.light.id), ('display_type', '=', 'cogs')])
        gap = self.stock_value() - self.ledger(self.valuation)
        cost = self.cost((self.freight, self.bill(400_000), 'by_current_cost_price'))
        cost.with_user(self.accountant).button_validate()
        # Alat Ringan mendapat 200.000 untuk 10 unit; 4 sudah terjual, jadi 80.000 menjadi harga pokok.
        self.assertEqual(self.stock_value(), 600_000 + 120_000 + 1_000_000 + 200_000)
        self.assertEqual(self.stock_value() - self.ledger(self.valuation), gap, 'nilai stok dan buku besar bergerak bersama')
        self.assertTrue(cogs)
        cost.with_user(self.accountant).action_reverse()
        self.assertEqual(self.stock_value(), 1_600_000)
        self.assertEqual(self.stock_value() - self.ledger(self.valuation), gap)

    def test_04_reverse_restores_everything(self):
        value, ledger, freight = self.stock_value(), self.ledger(self.valuation), self.bill(400_000)
        cost = self.cost((self.freight, freight, 'by_weight'))
        cost.with_user(self.accountant).button_validate()
        with self.assertRaisesRegex(UserError, 'sudah masuk ke nilai stok'):
            freight.move_id.button_draft()
        cost.with_user(self.accountant).action_reverse()
        self.assertEqual((self.stock_value(), self.ledger(self.valuation), self.ledger(self.freight_account)), (value, ledger, 400_000))
        self.assertTrue(cost.reversed_by_id)
        self.assertFalse(self.picking.landed_cost_ids)
        with self.assertRaises(UserError):
            cost.with_user(self.accountant).action_reverse()
        # tagihannya bebas lagi
        self.cost((self.freight, freight, 'equal')).with_user(self.accountant).button_validate()
        self.assertEqual(self.stock_value(), value + 400_000)

    # ------------------------------------------------------------------ pengaman
    def test_10_one_bill_once(self):
        freight = self.bill(400_000)
        self.cost((self.freight, freight, 'equal'))
        with self.assertRaisesRegex(ValidationError, 'hanya bisa dibagi sekali'):
            self.cost((self.freight, freight, 'equal'))
        self.assertNotIn(freight, self.env['account.move.line'].search([('landed_cost_used', '=', False)]))

    def test_11_amount_follows_the_bill(self):
        cost = self.cost((self.freight, self.bill(400_000), 'equal'))
        cost.cost_lines.write({'price_unit': 5, 'split_method': 'by_quantity'})
        self.assertEqual((cost.cost_lines.price_unit, cost.cost_lines.split_method, cost.cost_lines.account_id), (400_000, 'by_quantity', self.freight_account))
        credit = self.cost((self.freight, self.bill(50_000, move_type='in_refund'), 'equal'))
        self.assertEqual(credit.cost_lines.price_unit, -50_000)

    def test_12_roles(self):
        cost = self.cost((self.freight, self.bill(400_000), 'equal'))
        with self.assertRaisesRegex(AccessError, 'Akuntan'):
            cost.with_user(self.buyer).button_validate()
        with self.assertRaises(AccessError):
            cost.with_user(self.buyer).write({'state': 'done'})
        with self.assertRaises(AccessError):
            cost.with_user(self.accountant).write({'state': 'done'})
        cost.with_user(self.accountant).button_validate()
        with self.assertRaises((AccessError, UserError)):
            cost.with_user(self.buyer).cost_lines.write({'split_method': 'by_weight'})
        with self.assertRaises((AccessError, UserError)):
            cost.with_user(self.accountant).cost_lines.write({'split_method': 'by_weight'})
        with self.assertRaises((AccessError, UserError)):
            cost.with_user(self.accountant).unlink()

    def test_13_off_until_finance_agrees(self):
        cost = self.cost((self.freight, self.bill(400_000), 'equal'))
        self.company.landed_cost_active = False
        with self.assertRaisesRegex(UserError, 'belum diaktifkan'):
            cost.with_user(self.accountant).button_validate()
        with self.assertRaisesRegex(UserError, 'belum diaktifkan'):
            self.receive([(self.light, 1, 1)]).with_user(self.buyer).action_landed_cost()
        self.assertFalse(self.env['stock.picking'].search([('landed_cost_state', '=', 'needed')]))

    def test_14_estimate_cannot_be_posted(self):
        cost = self.env['stock.landed.cost'].with_user(self.buyer).create({'picking_ids': [Command.set(self.picking.ids)], 'cost_lines': [
            Command.create({'product_id': self.freight.id, 'name': 'Ongkos', 'split_method': 'equal', 'price_unit': 10_000})]})
        self.assertEqual(cost.missing_source_count, 1)
        with self.assertRaisesRegex(UserError, 'masih perkiraan'):
            cost.with_user(self.accountant).button_validate()

    def test_15_missing_weight_is_said(self):
        self.light.weight = 0
        self.assertIn('Alat Ringan', self.cost((self.freight, self.bill(1_000), 'by_weight')).warning)

    # ------------------------------------------------------------------ dari penerimaan dan Analisis Biaya
    def test_16_button_on_the_bill(self):
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.forwarder.id, 'invoice_date': fields.Date.today(), 'invoice_line_ids': [
            Command.create({'product_id': self.freight.id, 'quantity': 1, 'price_unit': 300_000, 'account_id': self.freight_account.id, 'tax_ids': [(5,)], 'is_landed_costs_line': True})]})
        self.assertFalse(bill.landed_costs_visible, 'tagihan draf belum bisa dibagi')
        bill.action_post()
        self.assertTrue(bill.landed_costs_visible)
        self.company.landed_cost_active = False
        self.assertFalse(bill.landed_costs_visible)
        self.company.landed_cost_active = True
        line = self.env['stock.landed.cost'].browse(bill.button_create_landed_costs()['res_id']).cost_lines
        self.assertEqual((line.source_line_id, line.price_unit), (bill.invoice_line_ids, 300_000))
        self.assertFalse(bill.landed_costs_visible)

    def test_20_from_receipt_with_estimates(self):
        quotation = self.env['pi.supplier.quotation'].create({'partner_id': self.vendor.id, 'currency_id': self.company.currency_id.id,
                                                              'valid_until_date': fields.Date.today() + timedelta(days=60),
                                                              'line_ids': [Command.create({'product_tmpl_id': self.light.product_tmpl_id.id, 'unit_price': 100_000})]})
        analysis = self.env['pi.cost.analysis'].create({'quotation_line_id': quotation.line_ids.id, 'qty': 20, 'component_ids': [
            Command.create({'kind': 'freight', 'basis': 'fixed', 'amount': 300_000}), Command.create({'kind': 'duty', 'basis': 'pct_cif', 'rate_pct': 5}),
            Command.create({'kind': 'vat_import', 'basis': 'pct_import_value', 'rate_pct': 11}), Command.create({'kind': 'pph22', 'basis': 'pct_import_value', 'rate_pct': 2.5})]})
        internal(analysis).write({'state': 'approved'})
        self.assertEqual(self.picking.landed_cost_state, 'needed')
        self.assertIn(self.picking, self.env['stock.picking'].search([('landed_cost_state', '=', 'needed')]))
        cost = self.env['stock.landed.cost'].browse(self.picking.with_user(self.buyer).action_landed_cost()['res_id'])
        # bea 5% × (2.000.000 + 300.000) untuk 20 unit = 115.000; yang diterima 10 unit
        self.assertEqual({line.product_id: (line.estimate, line.apply_on_product_ids) for line in cost.cost_lines},
                         {self.freight: (300_000, self.env['product.product']), self.duty: (57_500, self.light)})
        self.picking.invalidate_recordset()
        self.assertEqual(self.picking.landed_cost_state, 'draft')
        self.assertEqual(self.picking.with_user(self.buyer).action_landed_cost()['res_id'], cost.id, 'tidak membuat dokumen kedua')
        freight = self.bill(320_000)
        with Form(cost.with_user(self.buyer)) as form:
            with form.cost_lines.edit(0) as line:
                line.source_line_id = freight
                self.assertEqual(line.price_unit, 320_000)
            self.assertIn('Alat Berat', form.split_preview)
            form.cost_lines.remove(1)
        self.assertEqual((cost.cost_lines.price_unit, cost.cost_lines.estimate), (320_000, 300_000))
        with Form(cost.with_user(self.accountant)):
            pass
        cost.with_user(self.accountant).button_validate()
        self.picking.invalidate_recordset()
        self.assertEqual(self.picking.landed_cost_state, 'done')

    def test_21_local_receipt_is_not_flagged(self):
        local = self.env['res.partner'].create({'name': 'Pemasok Lokal', 'country_id': self.company.country_id.id})
        self.assertFalse(self.receive([(self.light, 1, 1_000)], local).landed_cost_state)
