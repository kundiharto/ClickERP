from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_ai_native')
class TestAnomaly(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env['res.partner'])
        cls.Anomaly = cls.env['clickerp.anomaly']

    def _bill(self, partner, amount, days_ago, ref=None):
        m = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': partner.id, 'invoice_date': self.today - timedelta(days=days_ago), 'ref': ref,
            'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _history(self, partner, base=1000000):
        for i, d in enumerate(range(200, 60, -20)):
            self._bill(partner, base + (i % 3 - 1) * 20000, d)

    def test_01_bill_amount_flagged_and_normal_not(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Anomali'})
        self._history(vendor)
        odd = self._bill(vendor, 9000000, 3)
        ok = self._bill(vendor, 1010000, 2)
        self.Anomaly.run_scan()
        found = self.Anomaly.search([('key', '=', f'bill_amount:{odd.id}')])
        self.assertTrue(found)
        self.assertGreater(found.score, 3.5)
        self.assertFalse(self.Anomaly.search([('key', '=', f'bill_amount:{ok.id}')]))

    def test_02_scan_is_idempotent(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Idem'})
        self._history(vendor)
        self._bill(vendor, 9000000, 3)
        self.Anomaly.run_scan()
        count = self.Anomaly.search_count([])
        self.Anomaly.run_scan()
        self.assertEqual(self.Anomaly.search_count([]), count)

    def test_03_false_positive_mutes_group_and_raises_threshold(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Mute'})
        self._history(vendor)
        first = self._bill(vendor, 9000000, 4)
        self.Anomaly.run_scan()
        rec = self.Anomaly.search([('key', '=', f'bill_amount:{first.id}')])
        before = self.Anomaly._threshold('bill_amount')
        rec.action_false_positive()
        self.assertEqual(rec.state, 'false_positive')
        self.assertGreater(self.Anomaly._threshold('bill_amount'), before)
        second = self._bill(vendor, 9500000, 1)
        self.Anomaly.run_scan()
        self.assertFalse(self.Anomaly.search([('key', '=', f'bill_amount:{second.id}')]), 'kelompok mitra ini dibisukan')

    def test_04_duplicate_bill(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Ganda'})
        self._bill(vendor, 777000, 6, ref='A')
        dup = self._bill(vendor, 777000, 4, ref='B')
        self.Anomaly.run_scan()
        self.assertTrue(self.Anomaly.search([('key', '=', f'duplicate_bill:{dup.id}')]))

    def test_05_purchase_price_and_sale_discount(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Harga'})
        product = self.env['product.product'].create({'name': 'Barang Harga', 'type': 'consu', 'standard_price': 10000})
        old = fields.Datetime.to_datetime(self.today - timedelta(days=120))
        for price in (10000, 10100, 9900, 10000, 10200, 9950):
            po = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [(0, 0, {
                'product_id': product.id, 'product_qty': 1, 'price_unit': price, 'tax_ids': [(5,)]})]})
            po.button_confirm()
            po.date_order = old
            old += timedelta(days=5)
        spike = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [(0, 0, {
            'product_id': product.id, 'product_qty': 1, 'price_unit': 25000, 'tax_ids': [(5,)]})]})
        spike.button_confirm()
        spike.date_order = fields.Datetime.now() - timedelta(days=1)
        customer = self.env['res.partner'].create({'name': 'Pelanggan Diskon'})
        sp = self.env['product.product'].create({'name': 'Barang Diskon', 'type': 'consu', 'list_price': 100000})
        old = fields.Datetime.to_datetime(self.today - timedelta(days=100))
        for disc in (5, 5, 6, 5, 5, 6):
            so = self.env['sale.order'].create({'partner_id': customer.id, 'order_line': [(0, 0, {
                'product_id': sp.id, 'product_uom_qty': 1, 'discount': disc, 'tax_ids': [(5,)]})]})
            so.action_confirm()
            so.date_order = old
            old += timedelta(days=5)
        big = self.env['sale.order'].create({'partner_id': customer.id, 'order_line': [(0, 0, {
            'product_id': sp.id, 'product_uom_qty': 1, 'discount': 40, 'tax_ids': [(5,)]})]})
        big.action_confirm()
        self.Anomaly.run_scan()
        self.assertTrue(self.Anomaly.search([('kind', '=', 'purchase_price'), ('res_id', '=', spike.id)]))
        self.assertTrue(self.Anomaly.search([('kind', '=', 'sale_discount'), ('res_id', '=', big.id)]))

    def test_06_expense_spike(self):
        expense = self.env['account.account'].search([('account_type', '=', 'expense')], limit=1)
        other = self.env['account.account'].search([('account_type', '=', 'liability_payable')], limit=1)
        journal = self.env['account.journal'].search([('type', '=', 'general')], limit=1)
        if not (expense and other and journal):
            self.skipTest('akun/jurnal tidak tersedia')
        first_this = self.today.replace(day=1)
        month = first_this
        amounts = []
        for i in range(8):
            month = (month - timedelta(days=1)).replace(day=1)
            amounts.append((month, 1000000 + (i % 3) * 30000))
        amounts[0] = (amounts[0][0], 6000000)  # bulan lalu melonjak
        for m, amt in amounts:
            move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'date': m + timedelta(days=5), 'line_ids': [
                (0, 0, {'account_id': expense.id, 'debit': amt, 'credit': 0}), (0, 0, {'account_id': other.id, 'debit': 0, 'credit': amt})]})
            move.action_post()
        self.Anomaly.run_scan()
        self.assertTrue(self.Anomaly.search([('kind', '=', 'expense_spike'), ('res_id', '=', expense.id)]))

    def test_07_rbac_and_open_record(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Biasa', 'login': 'biasa_an', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        rec = self.Anomaly.create({'name': 'x', 'kind': 'bill_amount', 'key': 'k:rbac', 'company_id': self.env.company.id})
        with self.assertRaises(AccessError):
            rec.with_user(user).read(['name'])
        analyst = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Analis', 'login': 'analis_an', 'group_ids': [(6, 0, [self.env.ref('clickerp_ai_native.group_analyst').id])]})
        rec.with_user(analyst).action_confirm()
        self.assertEqual(rec.state, 'confirmed')
