import base64
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import product
from .test_products import TestProducts

WHEN = {'write_date': '2026-01-01 00:00:00'}
PDF = b'%PDF-1.4 uji'


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestTrade(TestProducts):
    """Pesanan, pembelian, kiriman, faktur, dan riwayatnya dari sumber tiruan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['account.chart.template'].try_loading('id', cls.company, install_demo=False)
        today = fields.Date.today()
        cls.ahead, cls.lately = fields.Date.to_string(today + timedelta(days=20)), f'{today - timedelta(days=30)} 03:00:00'
        so = lambda number, name, state, **kw: {'id': number, 'name': name, 'state': state, 'active': True, 'date_order': '2023-05-06 03:00:00', 'validity_date': '2023-06-06', 'commitment_date': False, 'create_date': '2023-05-05 02:00:00', 'partner_id': [20, 'CV Kopi Sudut'],
                                                 'partner_invoice_id': [20, 'x'], 'partner_shipping_id': [20, 'x'], 'user_id': [8, 'Sari'], 'client_order_ref': f'PO-{number}', 'origin': False, 'note': '<p><br></p>', 'payment_term_id': [1, '30 Hari Lama'], 'opportunity_id': False,
                                                 'inquiry_id': False, 'amount_total': 0.0, 'amount_untaxed': 0.0, 'amount_tax': 1.0, 'currency_id': [13, 'IDR'], 'order_line.write_date': '2026-01-01 00:00:00', **WHEN, **kw}
        line = lambda number, order, item, qty, done, billed, **kw: {'id': number, 'order_id': [order, 'x'], 'sequence': 10, 'display_type': False, 'product_id': [item, 'x'], 'name': f'Baris {number}', 'product_uom': [1, 'Units'], 'product_uom_qty': qty, 'qty_delivered': done,
                                                                    'qty_invoiced': billed, 'price_unit': 1000.0, 'discount': 10.0, 'tax_id': [7], 'customer_lead': 0.0, 'is_delivery': False, 'is_downpayment': False, **kw}
        pol = lambda number, order, item, qty, done, billed: {'id': number, 'order_id': [order, 'x'], 'sequence': 10, 'display_type': False, 'product_id': [item, 'x'], 'name': f'Beli {number}', 'product_uom': [1, 'Units'], 'product_qty': qty, 'qty_received': done, 'qty_invoiced': billed,
                                                              'price_unit': 20.0, 'taxes_id': [], 'date_planned': '2023-05-20 00:00:00'}
        pick = lambda number, name, kind, state='done', **kw: {'id': number, 'name': name, 'state': state, 'picking_type_id': [kind, 'x'], 'partner_id': [20, 'x'], 'date_done': '2023-05-10 04:00:00', 'scheduled_date': '2023-05-09 04:00:00', 'origin': False, 'note': False,
                                                               'carrier_id': False, 'create_date': '2023-05-08 04:00:00', **WHEN, **kw}
        move = lambda number, picking, item, qty, start, end, **kw: {'id': number, 'picking_id': [picking, 'x'], 'state': 'done', 'product_id': [item, 'x'], 'product_uom': [1, 'Units'], 'product_uom_qty': qty, 'location_id': [start, 'x'], 'location_dest_id': [end, 'x'], 'sale_line_id': False,
                                                                     'purchase_line_id': False, 'origin_returned_move_id': False, 'to_refund': False, 'date': '2023-05-10 04:00:00', **kw}
        bill = lambda number, name, kind, state='posted', **kw: {'id': number, 'name': name, 'move_type': kind, 'state': state, 'payment_state': 'paid', 'partner_id': [20, 'x'], 'currency_id': [13, 'IDR'], 'invoice_date': '2023-05-11', 'date': '2023-05-11', 'invoice_date_due': '2023-06-11',
                                                                 'ref': False, 'payment_reference': False, 'invoice_origin': False, 'invoice_user_id': [8, 'Sari'], 'narration': False, 'amount_total': 0.0, 'amount_untaxed': 0.0, 'amount_residual': 0.0, 'reversed_entry_id': False,
                                                                 'create_date': '2023-05-11 01:00:00', **WHEN, **kw}
        bline = lambda number, move_id, item, qty, **kw: {'id': number, 'move_id': [move_id, 'x'], 'exclude_from_invoice_tab': False, 'sequence': 10, 'display_type': False, 'product_id': [item, 'x'], 'name': f'Tagih {number}', 'quantity': qty, 'product_uom_id': [1, 'Units'], 'price_unit': 1000.0,
                                                          'discount': 10.0, 'tax_ids': [7], 'sale_line_ids': [], 'purchase_line_id': False, **kw}
        cls.tables['product.product'] += [product(105, 'Alat Massal', tracking='none', product_tmpl_id=[1105, 'x'])]
        cls.tables.update({
            'account.tax': [{'id': 7, 'name': '11%', 'amount': 11.0, 'type_tax_use': 'sale', 'price_include': False, 'active': True}, {'id': 1, 'name': '10%', 'amount': 10.0, 'type_tax_use': 'sale', 'price_include': False, 'active': False}],
            'account.payment.term': [{'id': 1, 'name': '30 Hari Lama', 'active': True, 'line_ids': [1], **WHEN}, {'id': 2, 'name': 'Sekali Pakai', 'active': True, 'line_ids': [], **WHEN}],
            'account.payment.term.line': [{'id': 1, 'value': 'balance', 'value_amount': 0, 'days': 30, 'option': 'day_after_invoice_date'}],
            'crm.stage': [{'id': 1, 'name': 'New', 'is_won': False, 'sequence': 1}, {'id': 2, 'name': 'Negosiasi Akhir', 'is_won': False, 'sequence': 5}, {'id': 3, 'name': 'Won', 'is_won': True, 'sequence': 9}, {'id': 4, 'name': 'Lost', 'is_won': False, 'sequence': 10}],
            'crm.tag': [{'id': 1, 'name': 'Pameran'}],
            'crm.lead': [{'id': number, 'name': name, 'type': 'opportunity', 'active': True, 'stage_id': [stage, 'x'], 'user_id': [8, 'Sari'], 'partner_id': [20, 'x'], 'partner_name': False, 'contact_name': 'Rina', 'email_from': 'rina@contoh.example.com', 'phone': False, 'mobile': '0812 0000 1234',
                          'function': False, 'street': False, 'street2': False, 'city': 'Garut', 'zip': False, 'website': False, 'description': '<p>Minta tiga alat</p>', 'tag_ids': [1], 'lost_reason': False, 'source_id': False, 'medium_id': False, 'campaign_id': False, 'expected_revenue': 5000.0,
                          'date_deadline': False, 'date_closed': False, 'priority': '1', 'create_date': made, 'referred': False, **WHEN}
                         for number, name, stage, made in ((1, 'Peluang Baru', 2, cls.lately), (2, 'Peluang Lama', 1, '2022-01-01 00:00:00'), (3, 'Peluang Kalah', 4, cls.lately), (4, 'Peluang Menang', 3, '2022-01-01 00:00:00'))],
            'product.inquiry': [{'id': 1, 'name': 'INQ-LAMA-1', 'state': 'done', 'customer_id': [20, 'x'], 'opportunity_id': [1, 'x'], 'create_date': '2023-05-01 00:00:00', 'create_uid': [8, 'Sari'], 'responded_by_id': False, 'done_at': False, 'product_description_text': 'Butuh alat ukur gula', 'note': False, **WHEN},
                                {'id': 2, 'name': 'INQ-LAMA-2', 'state': 'done', 'customer_id': [20, 'x'], 'opportunity_id': False, 'create_date': '2023-05-01 00:00:00', 'create_uid': [8, 'Sari'], 'responded_by_id': False, 'done_at': False, 'product_description_text': False, 'note': False, **WHEN}],
            'product.inquiry.products_requested': [{'id': 1, 'inquiry_id': [1, 'x'], 'name': 'Refraktometer digital', 'product_id': [1100, 'x'], 'spesification': '<p>0-90 brix</p>', 'price_range': '1-2 juta', 'state': 'done'}],
            'sale.order': [
                so(1, 'SO/LAMA/1', 'sale', amount_untaxed=5400.0, amount_tax=594.0, amount_total=5994.0, inquiry_id=[1, 'x'], opportunity_id=[4, 'x']),
                so(2, 'SO/LAMA/2', 'sale', date_order=cls.lately, amount_untaxed=2700.0, amount_tax=297.0, amount_total=2997.0), so(3, 'SO/LAMA/3', 'sent', validity_date=cls.ahead, date_order=cls.lately, amount_untaxed=900.0, amount_tax=99.0, amount_total=999.0),
                so(4, 'SO/LAMA/4', 'cancel', amount_untaxed=900.0, amount_tax=0.0, amount_total=900.0)],
            'sale.order.line': [line(1, 1, 105, 5, 5, 5), line(2, 1, 102, 1, 1, 1), line(3, 2, 105, 3, 1, 1), line(4, 3, 105, 1, 0, 0), line(5, 4, 105, 1, 0, 0)],
            'purchase.order': [{'id': number, 'name': name, 'state': 'purchase', 'date_order': '2023-05-06 03:00:00', 'date_approve': '2023-05-06 03:00:00', 'date_planned': False, 'create_date': '2023-05-05 02:00:00', 'partner_id': [20, 'x'], 'user_id': [7, 'Dimas'], 'partner_ref': False, 'origin': False,
                                'notes': False, 'payment_term_id': False, 'currency_id': [3, 'THB'], 'amount_total': total, 'amount_untaxed': total, 'amount_tax': 0.0, 'order_line.write_date': '2026-01-01 00:00:00', **WHEN} for number, name, total in ((1, 'P00041', 100.0), (2, 'P00042', 40.0))],
            'purchase.order.line': [pol(1, 1, 105, 5, 2, 5), pol(2, 2, 105, 2, 2, 2)],
            'stock.picking.type': [{'id': 1, 'code': 'outgoing', 'warehouse_id': [1, 'x'], 'active': True}, {'id': 2, 'code': 'incoming', 'warehouse_id': [1, 'x'], 'active': True}, {'id': 3, 'code': 'internal', 'warehouse_id': [1, 'x'], 'active': True}],
            'stock.picking': [pick(1, 'PSL/OUT/00077', 1), pick(2, 'PSL/OUT/00078', 1), pick(3, 'PSL/IN/00005', 2), pick(4, 'PSL/INT/00001', 3), pick(5, 'PSL/OUT/00079', 1, state='assigned'), pick(6, 'PSL/IN/00006', 2), pick(7, 'PSL/OUT/00080', 1)],
            'stock.move': [move(1, 1, 105, 5, 8, 4, sale_line_id=[1, 'x']), move(2, 2, 105, 1, 8, 4, sale_line_id=[3, 'x']), move(3, 3, 105, 2, 5, 8, purchase_line_id=[1, 'x']), move(4, 4, 105, 9, 8, 11), move(5, 6, 105, 2, 5, 8, purchase_line_id=[2, 'x']), move(6, 7, 100, 1, 8, 4)],
            'stock.move.line': [{'id': number, 'move_id': [number, 'x'], 'state': 'done', 'lot_id': lot, 'qty_done': qty} for number, lot, qty in ((1, False, 5), (2, False, 1), (3, False, 2), (4, False, 9), (5, False, 2), (6, [3, '2301-C'], 1))],
            'account.move': [bill(1, 'INV/2023/00001', 'out_invoice', amount_untaxed=5400.0, amount_total=5994.0), bill(2, 'INV/2023/00002', 'out_invoice', payment_state='partial', amount_untaxed=900.0, amount_total=999.0, amount_residual=400.0), bill(3, 'RINV/2023/00001', 'out_refund', reversed_entry_id=[1, 'x'], amount_untaxed=900.0, amount_total=999.0),
                             bill(4, 'BILL/2023/00001', 'in_invoice', currency_id=[3, 'THB'], amount_untaxed=100.0, amount_total=100.0), bill(5, 'INV/2023/00003', 'out_invoice', state='cancel'), {**bill(6, 'MISC/1', 'entry')}, bill(7, 'BILL/2023/00002', 'in_invoice', currency_id=[3, 'THB'], amount_untaxed=40.0, amount_total=40.0)],
            'account.move.line': [bline(1, 1, 105, 5, sale_line_ids=[1]), bline(2, 1, 102, 1, sale_line_ids=[2]), bline(3, 2, 105, 1, sale_line_ids=[3]), bline(4, 3, 105, 1), bline(5, 4, 105, 5, purchase_line_id=[1, 'x'], price_unit=20.0, discount=0.0, tax_ids=[]),
                                  bline(6, 7, 105, 2, purchase_line_id=[2, 'x'], price_unit=20.0, discount=0.0, tax_ids=[])],
            'product.warranty': [{'id': 1, 'partner_id': [20, 'x'], 'product_id': [100, 'x'], 'product_serial_id': [3, '2301-C'], 'serial_no': '2301-C', 'warranty_create_date': '2023-05-10', 'warranty_end_date': '2026-05-09', 'renew_no': 0, 'state': 'in_progress', **WHEN}],
            'repair.order': [{'id': number, 'name': f'RMA/{number}', 'state': state, 'description': 'Layar mati', 'internal_notes': False, 'quotation_notes': False, 'product_id': [100, 'x'], 'product_qty': 1.0, 'product_uom': [1, 'Units'], 'lot_id': [3, '2301-C'], 'partner_id': [20, 'x'],
                              'user_id': [7, 'Dimas'], 'schedule_date': False, 'priority': '0', 'amount_total': 50.0, 'create_date': '2024-02-02 00:00:00', **WHEN} for number, state in ((1, 'done'), (2, 'under_repair'))],
            'repair.fee': [{'id': 1, 'repair_id': [1, 'x'], 'name': 'Ganti layar', 'product_id': [102, 'x'], 'product_uom_qty': 1.0, 'price_subtotal': 50.0}],
            'product.template': [{'id': 1105, 'brochure_filename': 'Brosur Massal', 'active': True}],
        })
        cls.tables['hr.employee'] = [{'id': 1, 'user_id': [7, 'Dimas'], 'job_title': 'Sales Staff', 'job_id': False}]
        cls.tables['stock.location'] += [{'id': 5, 'name': 'Vendors', 'usage': 'supplier', 'active': True, 'location_id': False, **WHEN}]
        cls.tables['ir.model.fields'] = [*cls.tables['ir.model.fields'], {'id': 56, 'model': 'sale.order', 'name': 'user_id'}]
        cls.tables['mail.tracking.value'] = [*cls.tables['mail.tracking.value'], {'id': 9, 'field': [56, 'Salesperson'], 'create_date': '2023-07-01 01:00:00', 'create_uid': [7, 'Dimas'], 'old_value_integer': 7, 'new_value_integer': 8, 'old_value_char': 'Dimas', 'new_value_char': 'Sari', 'mail_message_id': [910, 'x']}]
        note = lambda number, model, res_id, body: {'id': number, 'model': model, 'res_id': res_id, 'date': '2023-05-07 02:00:00', 'body': body, 'subject': False, 'author_id': [80, 'Sari'], 'email_from': 'sari@lama.example.com', 'message_type': 'comment', 'create_uid': [8, 'Sari'], **WHEN}
        cls.tables['mail.message'] = [*cls.tables['mail.message'], {'id': 910, 'model': 'sale.order', 'res_id': 1}, note(920, 'sale.order', 2, '<p>Sisanya minggu depan</p>'), note(921, 'sale.order', 1, '<p>Sudah selesai</p>'), note(922, 'crm.lead', 1, '<p>Minta diskon</p>')]
        paper = lambda number, model, res_id, name, field=False, **kw: {'id': number, 'name': name, 'mimetype': 'application/pdf', 'file_size': 12, 'type': 'binary', 'url': False, 'res_model': model, 'res_field': field, 'res_id': res_id, 'datas': base64.b64encode(PDF).decode(), **WHEN, **kw}
        cls.tables['ir.attachment'] = [*cls.tables['ir.attachment'], paper(10, 'product.template', 1105, 'brochure_pdf', field='brochure_pdf'), paper(11, 'sale.order', 1, 'po-pelanggan.pdf'), paper(12, 'sale.order', 4, 'batal.pdf'), paper(13, 'purchase.order', 1, 'invoice-pemasok.pdf')]

    def rest(self, mine, kind):
        return self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id), ('kind', '=', kind)])

    def answer(self, question, choice):
        question.with_user(self.admin).with_company(self.company).answer_rest({str(row['id']): choice for row in question.rows})

    # ------------------------------------------------------------------ dokumen
    def test_orders_keep_number_date_price_and_salesperson(self):
        with self.source():
            mine = self.loaded()
        first, running, offer, cancelled = (self.here(mine, number, 'sale') for number in (1, 2, 3, 4))
        self.assertEqual((first.name, str(first.date_order), first.user_id.name, first.user_id.active, first.client_order_ref, first.locked), ('SO/LAMA/1', '2023-05-06 03:00:00', 'Sari', False, 'PO-1', True))
        self.assertEqual([(order.amount_untaxed, order.amount_total) for order in (first, running, offer, cancelled)], [(1800.0 * 3, 5994.0), (2700.0, 2997.0), (900.0, 999.0), (900.0, 900.0)])
        self.assertEqual([order.state for order in (first, running, offer, cancelled)], ['sale', 'sale', 'sent', 'cancel'])
        self.assertEqual((first.payment_term_id.name, first.opportunity_id.name, str(first.create_date)[:10]), ('30 Hari Lama', 'Peluang Menang', '2023-05-05'))
        self.assertEqual([(line.qty_delivered, line.qty_invoiced) for line in first.order_line], [(5, 5), (1, 1)])
        self.assertEqual((first.invoice_status, first.delivery_status, running.order_line.qty_delivered, running.order_line.qty_invoiced), ('invoiced', 'full', 1, 1))
        self.assertFalse(first.order_line.tax_ids.filtered('active'), 'tarif lama tidak bisa dipilih lagi')
        self.assertEqual(offer.order_line.tax_ids, self.company.account_sale_tax_id, 'yang masih berlaku memakai pajak sekarang')
        row = self.report(mine, 'sale')
        self.assertEqual((row['loaded'], row['settled']), (4, True), row)

    def test_a_private_address_with_an_order_still_has_its_customer(self):
        order = self.tables['sale.order'][3]
        self.addCleanup(order.update, dict(order))
        order['partner_id'] = [30, 'Rumah Dimas']
        with self.source():
            mine = self.loaded()
        self.assertEqual((self.here(mine, 30).name, self.here(mine, 4, 'sale').partner_id), ('Rumah Dimas', self.here(mine, 30)))
        self.assertEqual(self.report(mine)['failed'], 0)

    def test_a_tax_that_was_never_added_is_not_added_now(self):
        """Di baris tertulis 10% dan 11%, tetapi totalnya dulu hanya memuat 11%."""
        line = self.tables['sale.order.line'][4]
        self.addCleanup(line.update, dict(line))
        line['tax_id'] = [1, 7]
        order = self.tables['sale.order'][3]
        self.addCleanup(order.update, dict(order))
        order.update(amount_tax=99.0, amount_total=999.0)
        with self.source():
            mine = self.loaded()
        self.assertEqual(self.here(mine, 4, 'sale').amount_total, 999.0)

    def test_deliveries_and_invoices_wait_for_their_order(self):
        """Pesanannya tertahan karena produk lain di dalamnya masih ditanyakan; kirimannya tidak boleh masuk lebih dulu."""
        for name, rows in (('product.product', [product(110, 'Kembar'), product(111, 'kembar')]), ('sale.order.line', [{**self.tables['sale.order.line'][0], 'id': 50, 'order_id': [1, 'x'], 'product_id': [110, 'x'], 'state': 'sale'}]),
                           ('purchase.order.line', [{**self.tables['purchase.order.line'][0], 'id': 50, 'order_id': [99, 'x'], 'product_id': [111, 'x'], 'state': 'purchase'}])):
            self.tables[name] += rows
            self.addCleanup(self.tables[name].__delitem__, slice(-len(rows), None))
        with self.source():
            mine = self.loaded()
            self.assertFalse(self.here(mine, 1, 'sale') or self.here(mine, 1, 'picking') or self.here(mine, 1, 'invoice'))
            self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id), ('kind', '=', 'product')]).with_user(self.admin).with_company(self.company).answer_same([])
            self.work(mine)
        self.assertEqual([(line.qty_delivered, line.qty_invoiced) for line in self.here(mine, 1, 'sale').order_line.filtered(lambda line: line.old_ref in (1, 2))], [(5, 5), (1, 1)])

    def test_purchases_keep_currency_and_receipts(self):
        with self.source():
            mine = self.loaded()
        order = self.here(mine, 1, 'purchase')
        self.assertEqual((order.name, order.currency_id.name, order.amount_total, order.order_line.qty_received, order.order_line.qty_invoiced), ('P00041', 'THB', 100.0, 2, 5))
        self.assertEqual(self.here(mine, 2, 'purchase').invoice_status, 'invoiced')

    def test_nothing_touches_stock_or_the_books(self):
        posted = self.env['account.move'].search_count([('state', '=', 'posted')])
        with self.source():
            mine = self.loaded()
        self.assertFalse(self.env['stock.quant'].search([('company_id', '=', self.company.id), ('location_id.usage', 'in', ('internal', 'transit')), ('quantity', '!=', 0)]))
        self.assertEqual(self.env['account.move'].search_count([('state', '=', 'posted')]), posted)
        out = self.here(mine, 1, 'picking')
        self.assertEqual((out.name, out.state, str(out.date_done), out.move_ids.value), ('PSL/OUT/00077', 'done', '2023-05-10 04:00:00', 0))
        row = self.report(mine, 'picking')
        self.assertEqual((row['loaded'], row['skipped'], row['settled']), (5, 2, True), row)
        self.assertGreaterEqual(out.picking_type_id.sequence_id.number_next_actual, 81, 'nomor berikutnya menyambung')
        self.assertFalse(['%s %s' % (m.message_type, m.body) for m in self.env['mail.message'].search([('model', 'in', ('sale.order', 'account.move', 'stock.picking')), ('res_id', 'in', (self.here(mine, 1, 'sale') | self.here(mine, 4, 'sale')).ids), ('create_date', '>=', fields.Datetime.now() - timedelta(minutes=5)), ('message_type', '!=', 'comment')])])

    def test_old_invoices_are_history_only(self):
        with self.source():
            mine = self.loaded()
        invoice, partial, refund = (self.here(mine, number, 'invoice') for number in (1, 2, 3))
        self.assertEqual((invoice.name, invoice.amount_total, invoice.payment_state, invoice.old_paid, str(invoice.invoice_date)), ('INV/2023/00001', 5994.0, 'invoicing_legacy', 'paid', '2023-05-11'))
        self.assertEqual((partial.old_paid, partial.old_residual, refund.reversed_entry_id), ('partial', 400.0, invoice))
        self.assertEqual(self.report(mine, 'invoice')['skipped'], 1)
        for act in ('button_draft', 'action_post', 'button_cancel', 'unlink'):
            with self.assertRaisesRegex(UserError, 'sistem lama'):
                getattr(invoice, act)()
        self.assertEqual((invoice._old_title(), invoice.show_reset_to_draft_button), ('Faktur', False))

    def test_finished_orders_stay_closed_and_returns_go_to_the_warehouse(self):
        with self.source():
            mine = self.loaded()
        order, bought = self.here(mine, 1, 'sale'), self.here(mine, 2, 'purchase')
        for act in (order.action_unlock, order.action_reopen_order, order._action_cancel, order.unlink, bought.button_unlock, bought.button_cancel, bought.unlink):
            with self.assertRaisesRegex(UserError, 'sistem lama'):
                act()
        stock = self.here(mine, 8, 'place')
        back = self.here(mine, 1, 'picking')._create_return()
        self.assertEqual(back.move_ids.location_dest_id, stock, 'retur pelanggan masuk gudang')
        away = self.here(mine, 6, 'picking')._create_return()
        self.assertEqual(away.move_ids.location_id, stock, 'retur ke pemasok keluar dari gudang')

    def test_running_twice_keeps_everything_single(self):
        names = ('sale.order', 'sale.order.line', 'purchase.order', 'stock.picking', 'stock.move', 'account.move', 'crm.lead', 'pi.inquiry', 'clickerp.customer.unit', 'clickerp.ownership.history', 'mail.message', 'clickerp.documents.document', 'ir.attachment', 'account.payment.term', 'account.tax')
        with self.source():
            mine = self.loaded()
            before = [self.env[name].with_context(active_test=False).search_count([]) for name in names]
            lines = self.tables['sale.order.line']
            self.addCleanup(lines[2].update, dict(lines[2]))
            lines[2]['price_unit'] = 1100.0
            order = self.tables['sale.order'][1]
            self.addCleanup(order.update, dict(order))
            order['write_date'] = '2026-06-01 00:00:00'
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual(dict(zip(names, [self.env[name].with_context(active_test=False).search_count([]) for name in names])), dict(zip(names, before)))
        self.assertEqual(self.here(mine, 2, 'sale').order_line.price_unit, 1100.0)

    # ------------------------------------------------------------------ peluang, riwayat, garansi, berkas
    def test_leads_and_inquiries(self):
        with self.source():
            mine = self.loaded()
        fresh, old, lost, won = (self.here(mine, number, 'lead') for number in (1, 2, 3, 4))
        self.assertEqual([lead.active for lead in (fresh, old, lost, won)], [True, False, False, True])
        self.assertEqual((fresh.stage_id.name, fresh.phone, fresh.tag_ids.name, lost.lost_reason_id.name, bool(old.lost_reason_id), won.stage_id.is_won), ('Negosiasi Akhir', '0812 0000 1234', 'Pameran', 'Kalah di sistem lama', False, True))
        first, second = self.here(mine, 1, 'inquiry'), self.here(mine, 2, 'inquiry')
        self.assertEqual((first.name, first.state, first.lead_id, first.line_ids.product_tmpl_id, second.state, second.lead_id.id), ('INQ-LAMA-1', 'won', fresh, self.here(mine, 100, 'product').product_tmpl_id, 'lost', False))
        self.assertIn('0-90 brix', first.line_ids.notes)
        self.assertEqual(first.sale_order_ids, self.here(mine, 1, 'sale'), 'penawarannya terbaca dari Inquiry')

    def test_who_handled_the_order_is_kept(self):
        with self.source():
            mine = self.loaded()
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', 'sale.order'), ('res_id', '=', self.here(mine, 1, 'sale').id)])
        self.assertEqual([(line.summary, str(line.changed_at)[:10]) for line in history], [('Dimas → Sari', '2023-07-01')])

    def test_warranty_card_follows_the_old_date(self):
        with self.source():
            mine = self.loaded()
        card = self.here(mine, 1, 'warranty')
        self.assertEqual((card.serial, card.partner_id, card.warranty_end), ('2301-C', self.here(mine, 20), date(2026, 5, 10)))

    def test_repairs_follow_the_tool(self):
        with self.source():
            mine = self.loaded()
        done, running = self.here(mine, 1, 'repair'), self.here(mine, 2, 'repair')
        self.assertEqual((done.name, done.state, done.lot_id.name, str(done.create_date)[:10], running.state), ('RMA/1', 'done', '2301-C', '2024-02-02', 'confirmed'))
        self.assertIn('Layar mati', done.internal_notes)
        self.assertIn('Ganti layar', done.internal_notes)
        self.assertFalse(done.move_id)

    def test_new_documents_continue_the_old_numbers(self):
        sequence = self.env['ir.sequence'].search([('code', '=', 'purchase.order'), ('company_id', 'in', (self.company.id, False))], order='company_id', limit=1)
        sequence.write({'prefix': 'P%(y)s/', 'number_next_actual': 3})
        layout = self.env['clickerp.quotation.layout'].search([('company_id', '=', self.company.id)], limit=1) or self.env['clickerp.quotation.layout'].create({'company_id': self.company.id})
        layout.write({'number_format': 'SO/{tahun}/{nomor}', 'next_number': 2})
        orders, buys = self.tables['sale.order'], self.tables['purchase.order']
        before = orders[0]['name'], buys[0]['name']
        self.addCleanup(lambda: (orders[0].update(name=before[0]), buys[0].update(name=before[1])))
        orders[0]['name'], buys[0]['name'] = 'SO/2026/77', 'P26/00541'
        with self.source():
            self.loaded()
        layout.invalidate_recordset()
        self.assertEqual((sequence.number_next_actual, layout.next_number), (542, 78))

    def test_a_customer_shows_every_order(self):
        """Daftar umum menyembunyikan penawaran lama yang lewat; dari halaman pelanggan semuanya harus tampil."""
        with self.source():
            self.loaded()
        actions = self.env['ir.actions.act_window'].with_user(self.admin)
        self.assertIn('old_hidden', actions._for_xml_id('sale.action_quotations')['context'])
        self.assertNotIn('old_hidden', actions._for_xml_id('sale.act_res_partner_2_sale_order')['context'])

    def test_old_orders_are_not_todays_tasks(self):
        with self.source():
            order = self.here(self.loaded(), 1, 'sale')
        from ..models.quiet import HUSHED
        self.env.cr.cache[HUSHED] = True
        self.addCleanup(self.env.cr.cache.pop, HUSHED, None)
        self.assertFalse(order.activity_schedule('mail.mail_activity_data_todo', summary='Tawarkan lagi'))

    def test_talk_only_on_running_documents(self):
        with self.source():
            mine = self.loaded()
        self.assertEqual(self.here(mine, 920, 'talk').res_id, self.here(mine, 2, 'sale').id)
        self.assertEqual(self.report(mine, 'talk')['loaded'], 2)

    def test_old_brochure_goes_out_with_the_quotation(self):
        """Permintaan pemilik: brosur ikut terlampir saat penawaran dikirim."""
        with self.source():
            mine = self.loaded()
        found, missing = self.here(mine, 3, 'sale')._quotation_brochures()
        self.assertEqual(([document.name for document, _products in found], missing), (['Brosur Massal.pdf'], []))
        self.assertEqual(found[0][0]._quote_file(), ('Brosur Massal.pdf', PDF, 'application/pdf'))

    def test_papers_of_real_orders_only(self):
        with self.source():
            mine = self.loaded()
        self.assertEqual((self.here(mine, 11, 'paper').res_id, self.here(mine, 13, 'paper').res_model, self.report(mine, 'paper')['loaded']), (self.here(mine, 1, 'sale').id, 'purchase.order', 2))

    # ------------------------------------------------------------------ yang belum selesai
    def test_unfinished_work_is_asked_once(self):
        with self.source():
            mine = self.loaded()
            sale, buy = self.rest(mine, 'sale'), self.rest(mine, 'purchase')
            self.assertEqual([(row['name'], row['goods'], row['billed'], row['choice']) for row in sale.rows], [('SO/LAMA/2', ['2 Alat Massal'], False, 'open')])
            self.assertEqual([(row['name'], row['choice']) for row in buy.rows], [('P00041', 'done')])
            self.answer(sale, 'open')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
            self.assertEqual((self.rest(mine, 'sale').state, len(self.rest(mine, 'sale'))), ('answered', 1), 'jawabannya tetap')
            with self.assertRaisesRegex(UserError, 'belum dijawab|belum beres'):
                self.api().finish()

    def closed(self, mine, choice):
        self.count_all()
        self.sheet().post()
        for question in self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)]):
            self.answer(question, choice)
        self.api().finish()

    def test_open_orders_continue_here(self):
        with self.source():
            mine = self.loaded()
            order, bought = self.here(mine, 2, 'sale'), self.here(mine, 1, 'purchase')
            self.closed(mine, 'open')
        waiting = order.picking_ids.filtered(lambda picking: picking.state not in ('done', 'cancel'))
        self.assertEqual((waiting.move_ids.product_uom_qty, order.invoice_status, order.old_live), (2, 'to invoice', True))
        self.assertEqual(order.order_line.tax_ids, self.company.account_sale_tax_id)
        self.assertEqual(bought.picking_ids.filtered(lambda picking: picking.state not in ('done', 'cancel')).move_ids.product_uom_qty, 3)
        order.action_unlock()

    def test_finished_orders_are_completed_as_history(self):
        with self.source():
            mine = self.loaded()
            order, bought = self.here(mine, 2, 'sale'), self.here(mine, 1, 'purchase')
            self.closed(mine, 'done')
        self.assertEqual((order.order_line.qty_delivered, order.invoice_status, bought.order_line.qty_received), (3, 'invoiced', 5))
        self.assertFalse((order.picking_ids | bought.picking_ids).filtered(lambda picking: picking.state not in ('done', 'cancel')))

    def test_a_quotation_already_sent_is_not_judged_again(self):
        """Pelanggan sudah memegang suratnya. Syaratnya tidak diminta disetujui lagi, tetapi mengubahnya tetap lewat revisi."""
        with self.source():
            mine = self.loaded()
            quote = self.here(mine, 3, 'sale')
            self.assertFalse(quote.version_ids)
            self.closed(mine, 'done')
        version = quote._quote_sent_version()
        self.assertEqual((quote.state, len(quote.version_ids), version.sent_at, quote.order_line.mapped('quote_cleared_price')), ('sent', 1, quote.date_order, [900.0]))

    def test_an_update_repairs_what_was_already_loaded(self):
        """Orang yang sudah memasang versi lama cukup memperbarui; datanya dibetulkan di tempat."""
        with self.source():
            mine = self.loaded()
            order, kopi = self.here(mine, 1, 'sale'), self.here(mine, 20)
            wrong = self.env['account.fiscal.position'].create({'name': 'Luar Negeri Keliru', 'company_id': self.company.id})
            order.partner_shipping_id.country_id = False
            self.env.cr.execute("UPDATE sale_order SET fiscal_position_id = %s WHERE id = %s; UPDATE res_partner SET name = %s WHERE id = %s", [wrong.id, order.id, kopi.name + ',', kopi.id])
            item = self.env['clickerp.migration.item'].search([('migration_id', '=', mine.id), ('kind', '=', 'partner'), ('res_id', '=', kopi.id)], limit=1)
            item.written = {**item.written, 'name': kopi.name + ','}
            self.env.invalidate_all()
            taxes, total = order.order_line.tax_ids, order.amount_total
            mine._repair_loaded()
            self.work(mine)
        self.assertEqual((order.fiscal_position_id, order.order_line.tax_ids, order.amount_total), (self.env['account.fiscal.position'].browse(), taxes, total))
        self.assertEqual(kopi.name, 'CV Kopi Sudut')

    def test_each_salesperson_keeps_their_own_letter(self):
        letter = lambda number, name, body, **kw: {'id': number, 'name': name, 'model': 'sale.order', 'subject': False, 'body_html': body, 'create_uid': [1, 'x'], **WHEN, **kw}
        self.tables['mail.template'] = [letter(1, 'Sales Order:Dimas', '<p>Best Regards,<br>Dimas, 0811</p>'), letter(2, 'Reminder (Mas Dimas)', '<p>x</p>'), letter(3, 'Sales Order: Sari', '<p>Dear Ibu,</p>'), letter(4, 'Quotation : Dimas', '<t t-foreach="object.order_line" t-as="l">x</t>')]
        self.addCleanup(self.tables.pop, 'mail.template')
        with self.source():
            mine = self.loaded()
        template, seller = self.here(mine, 1, 'letter'), self.here(mine, 7, 'user')
        self.assertEqual((template.user_id, template.channel, template.subject), (seller, 'email', 'Penawaran {{nomor}} dari {{perusahaan}}'))
        self.assertIn('Yth. {{nama}}', template.body_html)
        self.assertIn('Dimas, 0811', template.body_html)
        self.assertNotIn('Hormat kami', template.body_html, 'tanda tangannya sendiri yang dipakai')
        row = self.report(mine, 'letter')
        self.assertEqual((row['loaded'], row['skipped'], row['settled']), (1, 3, True), row)
        quote = self.here(mine, 3, 'sale')
        self.assertEqual(quote.with_user(seller)._sales_templates('email') if quote.user_id == seller else template, template)

    def test_history_is_not_todays_work(self):
        """Ribuan draf lama pernah memenuhi Pekerjaan Saya dan menutupi yang baru."""
        with self.source():
            mine = self.loaded()
        old, seller = self.here(mine, 4, 'sale'), self.here(mine, 7, 'user')
        old.with_context(tracking_disable=True).write({'state': 'draft', 'user_id': seller.id})
        fresh = self.env['sale.order'].create({'partner_id': old.partner_id.id, 'user_id': seller.id, 'company_id': self.company.id})
        mine_now = lambda: {item['res_id'] for item in self.env['clickerp.my.work'].with_user(seller).with_company(self.company).get_items()['items'] if item['model'] == 'sale.order'}
        self.assertEqual(mine_now(), {fresh.id})
        old.old_live = True
        self.assertEqual(mine_now(), {fresh.id, old.id})

    def test_a_copy_uses_the_tax_of_today(self):
        with self.source():
            mine = self.loaded()
        order, bought = self.here(mine, 1, 'sale'), self.here(mine, 1, 'purchase')
        self.assertFalse(order.order_line.tax_ids.filtered('active'))
        again = order.copy()
        self.assertEqual((again.order_line.filtered('product_id').tax_ids, again.old_system, again.amount_untaxed), (self.company.account_sale_tax_id, False, order.amount_untaxed))
        self.assertFalse(bought.copy().order_line.tax_ids, 'yang dulu tanpa pajak tetap tanpa pajak')

    def test_cancelled_rest_is_taken_off(self):
        with self.source():
            mine = self.loaded()
            order, bought = self.here(mine, 2, 'sale'), self.here(mine, 1, 'purchase')
            self.closed(mine, 'cancel')
        self.assertEqual((order.order_line.product_uom_qty, order.invoice_status, bought.order_line.product_qty), (1, 'invoiced', 2))
