"""Isi dialog konfirmasi dibandingkan dengan yang benar-benar terjadi sesudah tombolnya dijalankan."""
import datetime
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.clickerp_sale_control.models.partner import ResPartner


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestActionClaims(AccountTestInvoicingCommon):

    @classmethod
    def get_default_groups(cls):
        names = ('clickerp_pi_core.group_pi_product_admin', 'sales_team.group_sale_manager', 'purchase.group_purchase_manager', 'stock.group_stock_manager', 'mrp.group_mrp_manager')
        return super().get_default_groups().union(*(cls.env.ref(name) for name in names))

    @classmethod
    def setUpClass(cls):
        with patch.object(ResPartner, '_sale_standard_editable', lambda self: True):       # penyetuju termin sudah ditunjuk di data yang dipakai
            super().setUpClass()
        make = cls.env['product.product'].create
        cls.goods = make({'name': 'Alat Klaim', 'type': 'consu', 'is_storable': True, 'list_price': 100, 'standard_price': 60, 'invoice_policy': 'order'})
        cls.part = make({'name': 'Komponen Klaim', 'type': 'consu', 'is_storable': True, 'standard_price': 10})
        cls.service = make({'name': 'Jasa Klaim', 'type': 'service', 'list_price': 50, 'invoice_policy': 'order'})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1) or cls.env['stock.warehouse'].create({'name': 'Klaim', 'code': 'KLM'})
        cls.stock = cls.warehouse.lot_stock_id

    def told(self, records, name):
        """Isi dialognya sebagai satu teks."""
        brief = self.env['clickerp.guide.service'].action_brief(records._name, name, 'object', records.ids)
        self.assertTrue(brief and brief['known'], f'{records._name} {name} belum dijelaskan')
        self.assertTrue(brief['confirm'].startswith('Ya, '))
        return ' '.join([brief['purpose'], *brief['effects'], *brief['facts']])

    def fill(self, product, qty):
        self.env['stock.quant']._update_available_quantity(product, self.stock, qty)

    def order(self, *products):
        return self.env['sale.order'].create({'partner_id': self.partner_a.id, 'warehouse_id': self.warehouse.id,
                                              'order_line': [Command.create({'product_id': p.id, 'product_uom_qty': 2, 'price_unit': 100}) for p in products]})

    # ------------------------------------------------------------------ penjualan
    def test_confirming_an_order(self):
        """Barang diteruskan ke gudang, layanan tidak, dan faktur belum dibuat."""
        self.fill(self.goods, 5)
        goods, service = self.order(self.goods), self.order(self.service)
        self.assertIn('diteruskan ke gudang: Alat Klaim', self.told(goods, 'action_confirm'))
        self.assertIn('gudang tidak mendapat tugas kirim', self.told(service, 'action_confirm'))
        (goods | service).sudo().action_confirm()
        self.assertEqual([order.state for order in goods | service], ['sale', 'sale'])
        self.assertEqual((goods.picking_ids.product_id, service.picking_ids.ids), (self.goods, []))
        self.assertFalse((goods | service).invoice_ids)
        self.assertEqual(goods.date_order.date(), fields.Date.today())

    def test_cancelling_an_order(self):
        """Yang dikatakan ikut batal memang batal; yang dikatakan tetap memang tetap."""
        self.fill(self.goods, 5)
        order = self.order(self.goods)
        order.sudo().action_confirm()
        first = order.picking_ids
        first.move_ids.write({'quantity': 1, 'picked': True})
        first.with_context(skip_backorder=True, picking_ids_not_to_backorder=[], serial_answered=True)._action_done()
        waiting = order.picking_ids - first
        posted = order.sudo()._create_invoices()
        posted.action_post()
        text = self.told(order, 'action_cancel')
        for name in (*waiting.mapped('name'), first.name, posted.name):
            self.assertIn(name, text)
        self.assertTrue(text.index('ikut dibatalkan: ' + waiting.name) < text.index('tidak ikut dibatalkan: ' + first.name))
        order.sudo().with_context(disable_cancel_warning=True)._action_cancel()
        self.assertEqual((order.state, first.state, waiting.state, posted.state), ('cancel', 'done', 'cancel', 'posted'))

    # ------------------------------------------------------------------ pembelian
    def test_an_order_above_the_limit_waits_for_the_manager(self):
        self.env.company.write({'po_double_validation': 'two_step', 'po_double_validation_amount': 50})
        self.env.user.group_ids -= self.env.ref('purchase.group_purchase_manager')
        self.env.user.group_ids -= self.env['res.groups'].search([('all_implied_ids', 'in', self.env.ref('purchase.group_purchase_manager').ids)])
        self.env.user.group_ids += self.env.ref('purchase.group_purchase_user')
        if self.env.user.has_group('purchase.group_purchase_manager'):
            self.skipTest('Pengguna uji tetap manajer pembelian')
        order = self.env['purchase.order'].create({'partner_id': self.partner_a.id, 'order_line': [Command.create({'product_id': self.goods.id, 'product_qty': 3, 'price_unit': 60})]})
        self.assertIn(f'Menunggu persetujuan manajer dulu: {order.name}', self.told(order, 'button_confirm'))
        order.button_confirm()
        self.assertEqual((order.state, order.picking_ids.ids), ('to approve', []))

    # ------------------------------------------------------------------ stok
    def test_validating_a_transfer_moves_what_the_dialog_says(self):
        self.fill(self.goods, 5)
        order = self.order(self.goods)
        order.sudo().action_confirm()
        picking = order.picking_ids
        picking.move_ids.write({'quantity': 2, 'picked': True})
        text = self.told(picking, 'button_validate')
        self.assertRegex(text, r'Stok berkurang: 2 \S+ Alat Klaim')
        before = self.goods.with_context(location=self.stock.id).qty_available
        picking.sudo()._action_done()
        self.goods.invalidate_recordset()
        self.assertEqual((picking.state, self.goods.with_context(location=self.stock.id).qty_available), ('done', before - 2))

    def test_applying_a_count(self):
        self.fill(self.goods, 5)
        quant = self.env['stock.quant']._gather(self.goods, self.stock)
        quant.with_context(inventory_mode=True).inventory_quantity = 3
        self.told(quant, 'action_apply_inventory')
        quant.sudo().action_apply_inventory()
        self.assertEqual(self.goods.with_context(location=self.stock.id).qty_available, 3)

    # ------------------------------------------------------------------ pembukuan
    def test_posting_an_invoice(self):
        """Nilai dan mitranya sama, dan tanggal yang digeser karena kunci periode disebut lebih dulu."""
        invoice = self.init_invoice('out_invoice', partner=self.partner_a, amounts=[1000], taxes=self.env['account.tax'], post=False)
        text = self.told(invoice, 'action_post')
        self.assertIn('Piutang dari partner_a bertambah', text)
        self.assertNotIn('digeser', text)
        invoice.action_post()
        self.assertEqual((invoice.state, invoice.amount_residual), ('posted', invoice.amount_total))

        today = fields.Date.today()
        lock = today.replace(day=1) - datetime.timedelta(days=1)
        self.env.company.sudo().fiscalyear_lock_date = lock
        late = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.partner_a.id, 'invoice_date': lock - datetime.timedelta(days=5), 'date': lock - datetime.timedelta(days=5), 'ref': 'KLAIM-1',
                                                'invoice_line_ids': [Command.create({'name': 'Biaya', 'quantity': 1, 'price_unit': 70, 'tax_ids': []})]})
        planned = late.date
        text = self.told(late, 'action_post')
        late.action_post()
        self.assertEqual('digeser' in text, late.date != planned and planned <= lock, text)
        self.assertIn(self.env['ir.qweb.field.date'].value_to_html(late.date, {}), text)

    def test_posting_every_draft_of_a_journal(self):
        journal = self.company_data['default_journal_misc'].copy({'name': 'Klaim', 'code': 'KLM'})
        account = self.company_data['default_account_expense']
        self.env['account.move'].create([{'journal_id': journal.id, 'date': fields.Date.today(), 'line_ids': [
            Command.create({'account_id': account.id, 'debit': 5}), Command.create({'account_id': self.company_data['default_account_revenue'].id, 'credit': 5})]} for _number in range(3)])
        self.assertIn('3 draf di Klaim', self.told(journal, 'action_post_all_entries'))

    def test_a_payment_says_whether_it_has_an_entry(self):
        """Jurnal hanya disebut bila memang dibuat."""
        Payment = self.env['account.payment'].with_context(finance_control_test=True)
        for kind in ('inbound', 'outbound'):
            payment = Payment.create({'payment_type': kind, 'partner_type': 'customer' if kind == 'inbound' else 'supplier', 'partner_id': self.partner_a.id, 'amount': 90, 'journal_id': self.company_data['default_journal_bank'].id})
            text = self.told(payment, 'action_post')
            self.assertIn('Uang masuk' if kind == 'inbound' else 'Uang keluar', text)
            payment.sudo().action_post()
            self.assertEqual('Jurnalnya langsung direkam' in text, payment.move_id.state == 'posted', text)

    # ------------------------------------------------------------------ produksi
    def test_finishing_and_reopening_a_production(self):
        self.fill(self.part, 10)
        order = self.env['mrp.production'].create({'product_id': self.goods.id, 'product_qty': 2, 'picking_type_id': self.warehouse.manu_type_id.id,
                                                   'move_raw_ids': [Command.create({'product_id': self.part.id, 'product_uom_qty': 4})]})
        order.action_confirm()
        order.qty_producing = 2
        order._set_qty_producing()
        text = self.told(order, 'button_mark_done')
        self.assertRegex(text, r'Masuk ke stok: 2 \S+ Alat Klaim')
        self.assertRegex(text, r'Komponen yang dipakai: 4 \S+ Komponen Klaim')
        stock = lambda: [product.with_context(location=self.stock.id).qty_available for product in (self.goods, self.part)]     # noqa: E731
        order.with_context(skip_consumption=True, skip_backorder=True).button_mark_done()
        (self.goods | self.part).invalidate_recordset()
        self.assertEqual((order.state, stock()), ('done', [2, 6]))
        text = self.told(order, 'action_reset_to_progress')
        self.assertRegex(text, r'Keluar lagi dari stok: 2 \S+ Alat Klaim')
        order.action_reset_to_progress()
        (self.goods | self.part).invalidate_recordset()
        self.assertEqual((order.state in ('progress', 'to_close'), stock()), (True, [0, 10]))

    # ------------------------------------------------------------------ hak akses
    def test_the_dialog_gives_no_extra_rights(self):
        """Dialog hanya menjelaskan. Yang tidak berhak tetap ditolak server, dan tidak diberi faktanya."""
        user = self.env['res.users'].with_context(no_reset_password=True).create({'name': 'Tanpa Hak', 'login': 'klaim_tanpa_hak', 'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        invoice = self.init_invoice('out_invoice', partner=self.partner_a, amounts=[1000], post=False)
        self.assertIsNone(self.env['clickerp.guide.service'].with_user(user).action_brief('account.move', 'action_post', 'object', invoice.ids))
        with self.assertRaises(Exception):
            invoice.with_user(user).action_post()
        self.assertEqual(invoice.state, 'draft')
