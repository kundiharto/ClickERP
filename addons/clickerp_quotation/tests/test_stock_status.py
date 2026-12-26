from datetime import timedelta

from odoo import Command, fields
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

SALES = 'base.group_user,sales_team.group_sale_salesman_all_leads'


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestStockStatus(TransactionCase):
    """Stock Status di draf mengikuti stok saat dibaca, dibekukan saat dikirim, dan hari indentnya menjadi jadwal kirim."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True, 'skip_dedupe_check': True})
        cls.seller = new_test_user(cls.env, 'stok_sales', groups=SALES)
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Stok', 'is_company': True, 'email': 'stok@example.com'})
        cls.vendor = cls.env['res.partner'].create({'name': 'PT Pemasok Stok', 'is_company': True})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.product = cls._product('Alat Stok A', sale_delay=45)
        cls.layout = cls.env['clickerp.quotation.layout']._for(cls.env.company) or cls.env['clickerp.quotation.layout'].create({'company_id': cls.env.company.id})

    @classmethod
    def _product(cls, name, **vals):
        return cls.env['product.product'].create({'name': name, 'type': 'consu', 'is_storable': True, 'list_price': 1000, 'taxes_id': [(5,)], **vals})

    def _stock(self, qty, product=None):
        self.env['stock.quant']._update_available_quantity(product or self.product, self.warehouse.lot_stock_id, qty)
        self.env.invalidate_all()

    def _order(self, *lines):
        return self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, 'order_line': [
            Command.create({'product_id': product.id, 'product_uom_qty': qty, 'price_unit': 1000}) for product, qty in lines or [(self.product, 2)]]})

    def _confirm(self, order):
        order.with_context(skip_price=True, skip_duplicate_check=True).action_confirm()
        self.env.invalidate_all()

    def _days(self, order):
        return (order.sudo().order_line.move_ids.filtered(lambda m: m.state != 'cancel')[:1].date - order.date_order).days

    # ------------------------------------------------------------------ draf mengikuti stok
    def test_01_draft_follows_stock_without_touching_the_line(self):
        self._stock(2)
        order = self._order()
        self.assertEqual(order.order_line.quote_stock_status, 'Ready')
        self._confirm(self._order())
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari', 'habis dipesan orang lain')
        self._stock(5)
        self.assertEqual(order.order_line.quote_stock_status, 'Ready', 'barangnya sudah datang')

    def test_02_document_prints_the_current_status(self):
        self._stock(2)
        order = self._order()
        self._stock(-2)
        html = self.env['ir.actions.report']._render_qweb_html('sale.report_saleorder', order.ids)[0].decode()
        self.assertIn('Indent 45 hari', html)
        self.assertNotIn('Ready', html)

    def test_03_partial_stock_is_named(self):
        self._stock(2)
        order = self._order((self.product, 5))
        self.assertEqual(order.order_line.quote_stock_status, 'Ready 2, sisanya Indent 45 hari')
        self.layout.stock_partial = False
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari')

    def test_04_same_product_twice_shares_the_stock(self):
        self._stock(5)
        order = self._order((self.product, 4), (self.product, 4))
        self.assertEqual(order.order_line.mapped('quote_stock_status'), ['Ready', 'Ready 1, sisanya Indent 45 hari'])

    def test_05_partial_in_another_unit_counts_whole_units(self):
        dozen = self.env.ref('uom.product_uom_dozen')
        self._stock(30)
        order = self._order((self.product, 4))
        order.order_line.product_uom_id = dozen
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Ready 2, sisanya Indent 45 hari')

    # ------------------------------------------------------------------ lama indent
    def test_10_lead_time_order_version_product_vendor(self):
        product = self._product('Alat Stok B', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((product, 1))
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 21 hari', 'dari pemasok')
        product.sale_delay = 30
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 30 hari', 'lama waktu produk lebih dulu')
        offer = self.env['pi.offer'].create({'product_tmpl_id': product.product_tmpl_id.id})
        version = self.env['pi.offer.version'].create({'offer_id': offer.id, 'selling_price': 1000, 'lead_time_days': 60})
        self.env.flush_all()
        self.env.cr.execute("UPDATE pi_offer_version SET state = 'active' WHERE id = %s", [version.id])
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 60 hari', 'versi penawaran paling dulu')

    def test_11_vendor_lead_time_can_be_turned_off(self):
        product = self._product('Alat Stok C', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((product, 1))
        self.layout.stock_vendor_lead = False
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent')

    def test_12_untouched_vendor_default_is_not_a_promise(self):
        """Lama kirim 1 hari adalah bawaan kolomnya, bukan janji pemasok."""
        product = self._product('Alat Stok D', seller_ids=[Command.create({'partner_id': self.vendor.id, 'price': 1})])
        self.assertEqual(self._order((product, 1)).order_line.quote_stock_status, 'Indent')

    # ------------------------------------------------------------------ teks ketikan sales
    def test_20_typed_text_is_kept(self):
        order = self._order()
        for text in ('Indent 10 hari', 'Ready di gudang pemasok', 'Ready 2 unit, sisanya indent'):
            order.order_line.quote_stock_status = text
            self.env.invalidate_all()
            self.assertEqual(order.order_line.quote_stock_status, text)
            order.order_line.product_uom_qty += 1
            self.assertEqual(order.order_line.quote_stock_status, text)
        order.order_line.quote_stock_status = False
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari', 'dikosongkan berarti otomatis lagi')

    def test_21_ready_cannot_be_pinned_by_accident(self):
        """Layar mengirim balik “Ready” yang dihitungnya beberapa detik lalu; itu bukan ketikan sales."""
        order = self._order()
        order.order_line.quote_stock_status = 'Ready'
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari')

    def test_22_new_product_drops_the_typed_text(self):
        order = self._order()
        order.order_line.quote_stock_status = 'Indent 10 hari'
        order.order_line.product_id = self._product('Alat Stok E', sale_delay=7)
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 7 hari')

    def test_24_goods_without_stock_tracking(self):
        """Jasa dan barang yang stoknya tidak dihitung tidak diisi otomatis, tetapi ketikan sales tetap tercetak dan tetap dihitung harinya."""
        order = self._order((self._product('Barang Tanpa Stok', is_storable=False), 1))
        self.assertFalse(order.order_line.quote_stock_status)
        for text in ('Ready', 'Indent 10 hari'):
            order.order_line.quote_stock_status = text
            self.env.invalidate_all()
            self.assertEqual(order.order_line.quote_stock_status, text)
        self._confirm(order)
        self.assertEqual((order.order_line.quote_stock_status, self._days(order)), ('Indent 10 hari', 10))

    def test_23_form(self):
        self._stock(2)
        with Form(self.env['sale.order'].with_user(self.seller)) as form:
            form.partner_id = self.partner
            with form.order_line.new() as line:
                line.product_id = self.product
                line.product_uom_qty = 2
                self.assertEqual(line.quote_stock_status, 'Ready')
                line.product_uom_qty = 3
                self.assertEqual(line.quote_stock_status, 'Ready 2, sisanya Indent 45 hari')
        order = form.record
        self._stock(-2)
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari', 'isian otomatis layar tidak terpaku')
        with Form(order) as form, form.order_line.edit(0) as line:
            line.quote_stock_status = 'Indent 10 hari'
            line.product_uom_qty = 4
            self.assertEqual(line.quote_stock_status, 'Indent 10 hari')
        self.env.invalidate_all()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 10 hari')
        with Form(order) as form, form.order_line.edit(0) as line:
            line.quote_stock_status = False
            self.assertEqual(line.quote_stock_status, 'Indent 45 hari', 'langsung terlihat kembali otomatis')

    # ------------------------------------------------------------------ dibekukan saat dikirim
    def test_30_sent_quotation_keeps_what_the_customer_holds(self):
        self._stock(2)
        order = self._order()
        order.action_quotation_sent()
        self.assertFalse(order.quote_stock_notice)
        self._stock(-2)
        self.assertEqual(order.order_line.quote_stock_status, 'Ready')
        self.assertEqual(order.sudo().version_ids.line_ids.stock_status, 'Ready')
        self.assertIn('Alat Stok A', order.quote_stock_notice)
        self.assertIn('Indent 45 hari', order.quote_stock_notice)
        order.action_quote_revise()
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari', 'revisi mengikuti stok lagi')
        self.assertFalse(order.quote_stock_notice)

    def test_31_better_stock_is_not_a_warning(self):
        order = self._order()
        order.action_quotation_sent()
        self._stock(9)
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 45 hari')
        self.assertFalse(order.quote_stock_notice)

    def test_32_revision_can_be_cancelled_after_stock_moved(self):
        self._stock(2)
        order = self._order()
        order.action_quotation_sent()
        order.action_quote_revise()
        self._stock(-2)
        order.action_quote_cancel_revision()
        self.assertEqual((order.state, order.order_line.quote_stock_status), ('sent', 'Ready'))
        order.action_quote_revise()
        order.order_line.quote_stock_status = 'Indent 10 hari'
        with self.assertRaisesRegex(Exception, 'sudah berbeda'):
            order.action_quote_cancel_revision()

    def test_34_customer_changes_the_quantity_on_the_portal(self):
        self._stock(2)
        order = self._order()
        order.action_quotation_sent()
        order.sudo().order_line.product_uom_qty = 5
        self.assertEqual(order.order_line.quote_stock_status, 'Ready 2, sisanya Indent 45 hari')
        typed = self._order()
        typed.order_line.quote_stock_status = 'Indent 10 hari'
        typed.action_quotation_sent()
        typed.sudo().order_line.product_uom_qty = 5
        self.assertEqual(typed.order_line.quote_stock_status, 'Indent 10 hari', 'janji yang diketik sales tetap')

    def test_33_copy_starts_fresh(self):
        self._stock(2)
        order = self._order()
        order.action_quotation_sent()
        self._stock(-2)
        self.assertEqual(order.copy().order_line.quote_stock_status, 'Indent 45 hari')

    # ------------------------------------------------------------------ jadwal kirim
    def test_40_indent_days_become_the_delivery_date(self):
        version_free = self._product('Alat Stok F', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((version_free, 1))
        self.assertEqual((order.expected_date.date() - fields.Datetime.now().date()).days, 21, 'sudah terlihat sebelum dikonfirmasi')
        self._confirm(order)
        self.assertEqual(self._days(order), 21)
        self.assertEqual(order.order_line.customer_lead, 21)
        self.assertEqual(order.order_line.quote_stock_status, 'Indent 21 hari')

    def test_41_ready_ships_now(self):
        product = self._product('Alat Stok G', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        self._stock(1, product)
        order = self._order((product, 1))
        self._confirm(order)
        self.assertEqual(self._days(order), 0)
        self.assertEqual(order.order_line.quote_stock_status, 'Ready', 'reservasinya sendiri tidak mengubah statusnya')

    def test_42_the_promise_sent_to_the_customer_counts(self):
        product = self._product('Alat Stok H', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((product, 1))
        order.action_quotation_sent()
        product.seller_ids.delay = 90
        self._confirm(order)
        self.assertEqual(self._days(order), 21)

    def test_43_typed_promise_counts(self):
        cases = {'Indent 10 hari': 10, 'Indent 2-3 minggu': 21, 'Indent 2 bulan': 60, 'Indent 10 hari kerja': 14, 'Menunggu konfirmasi': 0}
        for text, days in cases.items():
            order = self._order((self._product('Alat Stok I'), 1))
            order.order_line.quote_stock_status = text
            self._confirm(order)
            self.assertEqual(self._days(order), days, text)

    def test_44_typed_lead_time_wins(self):
        order = self._order()
        order.order_line.customer_lead = 5
        self._confirm(order)
        self.assertEqual(self._days(order), 5)

    def test_45_delivery_date_on_the_order_wins(self):
        order = self._order()
        order.commitment_date = fields.Datetime.now() + timedelta(days=12, minutes=5)
        self._confirm(order)
        self.assertEqual((order.sudo().order_line.move_ids.date - order.date_order).days, 12)

    def test_48_delivery_date_before_the_indent_warns(self):
        product = self._product('Alat Stok L', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((product, 1))
        order.commitment_date = fields.Datetime.now() + timedelta(days=12)
        self.assertTrue(order._onchange_commitment_date(), 'janji kirimnya lebih cepat dari hari indent')
        order.commitment_date = fields.Datetime.now() + timedelta(days=30)
        self.assertFalse(order._onchange_commitment_date())

    def test_46_reopened_order_counts_again(self):
        product = self._product('Alat Stok J', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order = self._order((product, 1))
        self._confirm(order)
        order.with_context(disable_cancel_warning=True).action_cancel()
        order.action_draft()
        self._stock(1, product)
        self._confirm(order)
        self.assertEqual(self._days(order), 0)

    def test_47_line_added_to_a_confirmed_order(self):
        order = self._order()
        self._confirm(order)
        product = self._product('Alat Stok K', seller_ids=[Command.create({'partner_id': self.vendor.id, 'delay': 21, 'price': 1})])
        order.write({'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1, 'price_unit': 1000})]})
        line = order.order_line.filtered(lambda l: l.product_id == product)
        self.assertEqual((line.quote_stock_status, line.customer_lead), ('Indent 21 hari', 21))
        self.assertEqual(self._days(order), 45, 'baris lama tidak ikut bergeser')
        order.order_line[:1].product_uom_qty = 3
        self.assertEqual(order.order_line[:1].customer_lead, 45)
