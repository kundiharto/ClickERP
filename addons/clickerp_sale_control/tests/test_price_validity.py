from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestPriceValidity(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = cls.env.company._clickerp_local_day()
        cls.past, cls.ahead = cls.today - timedelta(days=5), cls.today + timedelta(days=5)
        cls.manager = new_test_user(cls.env, 'harga_manajer', 'base.group_user,sales_team.group_sale_manager,product.group_product_manager')
        cls.seller = new_test_user(cls.env, 'harga_sales', 'base.group_user,sales_team.group_sale_salesman')
        cls.old, cls.good, cls.free = cls.env['product.template'].create([
            {'name': 'Alat Harga Lama', 'type': 'consu', 'list_price': 100.0, 'sale_ok': False, 'price_valid_until': cls.past}, {'name': 'Alat Harga Baru', 'type': 'consu', 'list_price': 100.0, 'price_valid_until': cls.ahead},
            {'name': 'Alat Tanpa Batas', 'type': 'consu', 'list_price': 100.0}])
        cls.three = cls.old | cls.good | cls.free

    def extend(self, products, user=None):
        return self.env['clickerp.price.extend'].with_user(user or self.manager).browse(products.with_user(user or self.manager).action_extend_price()['res_id'])

    def test_expired_ones_are_found(self):
        self.assertEqual(self.three.mapped('price_expired'), [True, False, False])
        mine = [('id', 'in', self.three.ids)]
        self.assertEqual(self.env['product.template'].search([*mine, ('price_expired', '=', True)]), self.old)
        self.assertEqual(self.env['product.template'].search([*mine, ('price_expired', '=', False)]), self.good | self.free)

    def test_many_are_extended_at_once_and_sold_again(self):
        wizard = self.extend(self.old | self.good)
        self.assertEqual((wizard.count, wizard.stopped, wizard.refused, wizard.valid_until), (2, 1, 0, self.today + timedelta(days=90)))
        wizard.valid_until = self.ahead
        wizard.action_apply()
        self.assertEqual((self.old.sale_ok, self.old.price_valid_until, self.old.list_price), (True, self.ahead, 100.0))

    def test_what_must_not_be_sold_stays_closed(self):
        self.good.write({'pi_blocked': True, 'pi_block_reason': 'Ditarik produsen', 'sale_ok': False})
        wizard = self.extend(self.old | self.good)
        self.assertEqual((wizard.count, wizard.refused), (1, 1))
        wizard.action_apply()
        self.assertFalse(self.good.sale_ok)
        wizard = self.extend(self.old)
        wizard.valid_until = self.past
        with self.assertRaises(UserError):
            wizard.action_apply()

    def test_a_copied_quotation_cannot_bring_back_the_old_price(self):
        """Menggandakan pesanan lama ikut membawa barang yang penjualannya sudah dihentikan karena harganya lewat."""
        customer = self.env['res.partner'].create({'name': 'Pelanggan Uji Harga Lama'})
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': customer.id, 'order_line': [(0, 0, {'product_id': self.old.product_variant_id.id, 'price_unit': 100.0})]})      # membuatnya boleh, mengirimnya tidak
        for act in (order.action_quotation_send, order.action_confirm):
            with self.assertRaisesRegex(UserError, 'Alat Harga Lama'):
                act()
        self.assertTrue(order.copy())
        order.sudo().state = 'sent'
        order._quote_check_hold()      # yang sudah terkirim tetap boleh disetujui pelanggannya
        order.sudo().state = 'draft'
        self.extend(self.old).action_apply()
        order.action_quotation_send()

    def test_what_cannot_be_bought_anymore_is_left_out(self):
        """Tanpa centang “Pembelian” berarti barangnya tidak bisa dibeli lagi: tidak ikut, kecuali diminta, masih ada stoknya, atau memang jasa."""
        gone, stocked, service = self.env['product.template'].create([
            {'name': 'Alat Berhenti Produksi', 'type': 'consu', 'is_storable': True, 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past},
            {'name': 'Alat Sisa Stok', 'type': 'consu', 'is_storable': True, 'tracking': False, 'serial_rule': 'none', 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past},
            {'name': 'Jasa Setel', 'type': 'service', 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past}] if 'serial_rule' in self.env['product.template']._fields else [
            {'name': 'Alat Berhenti Produksi', 'type': 'consu', 'is_storable': True, 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past},
            {'name': 'Alat Sisa Stok', 'type': 'consu', 'is_storable': True, 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past},
            {'name': 'Jasa Setel', 'type': 'service', 'purchase_ok': False, 'sale_ok': False, 'price_valid_until': self.past}])
        self.env['stock.quant']._update_available_quantity(stocked.product_variant_id, self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id, 2)
        self.assertEqual((gone | stocked | service | self.old)._no_longer_supplied(), gone)
        codes = lambda product: [guide['code'] for guide in self.env['clickerp.guide.service'].with_user(self.manager).for_record('product.template', product.id)]
        self.assertIn('guide_product_not_purchasable', codes(gone))
        self.assertNotIn('guide_product_not_purchasable', codes(stocked))
        wizard = self.extend(gone | stocked | service | self.old)
        self.assertEqual((wizard.count, wizard.unsupplied, wizard.refused), (3, 1, 0))
        wizard.action_apply()
        self.assertEqual([product.sale_ok for product in (gone, stocked, service, self.old)], [False, True, True, True])
        self.assertFalse(gone.purchase_ok, 'centangnya tidak disentuh')
        alone = self.extend(gone)
        with self.assertRaisesRegex(UserError, 'tidak bisa dibeli lagi'):
            alone.action_apply()
        alone.with_unsupplied = True
        self.assertEqual((alone.count, alone.unsupplied), (1, 1))
        alone.action_apply()
        self.assertTrue(gone.sale_ok)

    def test_a_seller_cannot_extend(self):
        with self.assertRaises(AccessError):
            self.old.with_user(self.seller).action_extend_price()

    def test_stopping_is_a_choice(self):
        self.good.price_valid_until = self.past
        control = self.env['clickerp.sale.control']
        mine = control._for(self.env.company) or control.create({'company_id': self.env.company.id})
        mine.price_expiry = False
        self.env['product.template']._cron_price_expiry()
        self.assertTrue(self.good.sale_ok)
        mine.price_expiry = True
        self.env['product.template']._cron_price_expiry()
        self.assertEqual((self.good.sale_ok, self.free.sale_ok), (False, True))

    def test_lowest_price_replaces_the_list_price_as_limit(self):
        self.good.sale_price_floor = 80.0
        with Form(self.env['sale.order']) as form:
            form.partner_id = self.env['res.partner'].create({'name': 'PT Pembeli Uji'})
            with form.order_line.new() as line:
                line.product_id = self.good.product_variant_id
                line.price_unit = 85.0
        line = form.record.order_line
        if line._quote_limit()['known']:
            self.skipTest('Batas dari biaya sudah ada di database ini.')
        self.assertEqual((line._quote_limit()['below'], line._quote_limit()['limit']), (False, 80.0))
        self.assertEqual((line._quote_limit(price=70.0)['below'], line._quote_limit(price=70.0)['tier']), (True, 'l2'))
        self.good.sale_price_floor = 0
        self.assertTrue(line._quote_limit()['below'], 'tanpa harga terendah, pembandingnya harga jual')
