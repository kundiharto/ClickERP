from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tools import BinaryBytes

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestPriceCheck(SupplyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Check = cls.env['clickerp.price.check']
        cls.past = cls.company._clickerp_local_day() - timedelta(days=5)
        cls.tool = cls.item('ZK-100', list_price=1_000_000).product_tmpl_id
        cls.tool.write({'price_valid_until': cls.past, 'sale_ok': False, 'sale_price_floor': 800_000})
        cls.tool.seller_ids.write({'price': 400_000, 'date_end': cls.past})
        cls.other_sales = cls.person('Sales Kedua Cek', 'role_sales')
        cls.manager = cls.person('Manajer Cek', 'role_sales_manager')
        cls.env.company.price_check_direct = True

    def draft(self, user=None, product=None, **line):
        return self.env['sale.order'].with_user(user or self.sales).create({'partner_id': self.partner.id, 'order_line': [(0, 0, {'product_id': (product or self.tool).product_variant_id.id, **line})]})

    def told(self, record, user):
        return user.partner_id in record.sudo().message_ids.partner_ids

    def test_one_question_for_everybody(self):
        first, second = self.draft(), self.draft(self.other_sales)
        self.assertTrue(first.price_check_ready)
        first.action_price_check()
        second.action_price_check()
        first.action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        self.assertEqual((len(check), check.state, check.ask_count, check.asker_ids), (1, 'waiting', 2, self.sales | self.other_sales))
        self.env.invalidate_all()
        self.assertFalse(first.price_check_ready)
        self.assertIn('menunggu pembelian', first.price_check_text)
        check.with_user(self.supply).action_same()
        self.assertEqual((check.state, self.tool.sale_ok, self.tool.price_expired, self.tool.list_price), ('done', True, False, 1_000_000))
        self.assertEqual(self.tool.seller_ids.date_end, check.valid_until, 'harga pemasoknya ikut diperpanjang')
        self.assertTrue(self.told(first, self.sales) and self.told(second, self.other_sales))
        self.env.invalidate_all()
        self.assertFalse(first.price_check_text)
        first.action_quotation_sent()
        self.assertEqual(first.state, 'sent')

    def test_expired_goods_wait_before_sending(self):
        order = self.draft()
        with self.assertRaisesRegex(UserError, 'masa berlaku'):
            order.action_quotation_sent()
        names = [number for number, _name in self.env['product.product'].with_user(self.sales).name_search('ZK100', self.env['sale.order.line']._domain_product_id())]
        self.assertIn(self.tool.product_variant_id.id, names, 'bisa dipilih di draf')

    def test_a_new_price_needs_the_one_who_sets_it(self):
        order, touched = self.draft(), self.draft(price_unit=900_000)
        (order | touched).mapped(lambda each: each.action_price_check())
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        buyer = check.with_user(self.supply)
        with self.assertRaisesRegex(UserError, 'Harga Beli Baru'):
            buyer.action_changed()
        with self.assertRaises(AccessError):
            buyer.sale_price = 5
        with Form(buyer) as form:
            form.buy_price = 500_000
        buyer.evidence_ids = [(0, 0, {'name': 'bukti.txt', 'mimetype': 'text/plain', 'file': BinaryBytes(b'hai', 'bukti.txt')})]
        buyer.action_changed()
        self.assertEqual((check.state, check.sale_price, check.sale_floor), ('pricing', 1_250_000, 1_000_000), 'perbandingannya sama')
        rows = self.tool.seller_ids.sorted('id')
        self.assertEqual(rows.mapped('price'), [400_000, 500_000], 'yang lama tetap jadi riwayat')
        self.assertEqual(rows[1].evidence_ids.mapped('name'), ['bukti.txt'])
        self.assertFalse(self.tool.sale_ok)
        with self.assertRaises(AccessError):
            buyer.action_set_price()
        setter = check.with_user(self.manager)
        setter.sale_price = 1_200_000
        setter.action_set_price()
        self.assertEqual((check.state, self.tool.list_price, self.tool.sale_price_floor, self.tool.sale_ok), ('done', 1_200_000, 1_000_000, True))
        self.assertEqual((order.order_line.price_unit, touched.order_line.price_unit), (1_200_000, 900_000), 'yang sudah diubah orang tidak diganti')

    def test_same_price_can_still_be_reviewed(self):
        self.env.company.price_check_direct = False
        self.draft().action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        check.with_user(self.supply).action_same()
        self.assertEqual((check.state, self.tool.sale_ok), ('pricing', False))
        check.with_user(self.manager).action_set_price()
        self.assertEqual((check.state, self.tool.sale_ok), ('done', True))

    def test_waiting_for_the_vendor(self):
        order = self.draft()
        order.action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        window = self.env['clickerp.price.check.answer'].with_user(self.supply).browse(check.with_user(self.supply).action_wait()['res_id'])
        window.write({'until': self.day(2), 'note': 'Pemasok libur'})
        window.action_apply()
        self.assertEqual((check.state, check.wait_until), ('supplier', self.day(2)))
        self.assertIn('Pemasok libur', ' '.join(order.message_ids.mapped('body')))
        self.Check._cron_back_to_queue()
        self.assertEqual(check.state, 'supplier')
        check.sudo().wait_until = self.past
        self.Check._cron_back_to_queue()
        self.assertEqual(check.state, 'waiting')

    def test_refused_with_a_reason(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'ZK100', 'product_tmpl_id': self.tool.id})]})
        self.assertEqual(inquiry.line_ids.match_status, 'expired')
        inquiry.action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        window = self.env['clickerp.price.check.answer'].with_user(self.supply).browse(check.with_user(self.supply).action_refuse()['res_id'])
        with self.assertRaises(UserError):
            window.action_apply()
        window.reason = 'discontinued'
        window.action_apply()
        self.assertEqual((check.state, check.refuse_reason), ('refused', 'discontinued'))
        self.assertIn('tidak diproduksi lagi', inquiry.line_ids.unfulfillable_reason)
        self.assertTrue(self.told(inquiry, self.sales))
        inquiry.action_price_check()
        self.assertEqual(self.Check.search_count([('product_tmpl_id', '=', self.tool.id)]), 2, 'boleh ditanyakan lagi')

    def test_from_inquiry_to_quotation(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'ZK100', 'product_tmpl_id': self.tool.id, 'qty': 2})]})
        inquiry.line_ids.action_request_revalidation()
        self.Check.search([('product_tmpl_id', '=', self.tool.id)]).with_user(self.supply).action_same()
        self.assertEqual(inquiry.line_ids.match_status, 'ready')
        order = self.env['sale.order'].browse(inquiry.action_quick_quote()['res_id'])
        self.assertEqual((order.order_line.product_id.product_tmpl_id, order.order_line.product_uom_qty, order.order_line.price_unit), (self.tool, 2, 1_000_000))

    def test_extending_elsewhere_answers_the_question(self):
        order = self.draft()
        order.action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        self.tool.write({'price_valid_until': self.day(30), 'sale_ok': True})
        self.assertEqual((check.state, check.outcome, check.valid_until), ('done', 'same', self.day(30)))
        self.assertTrue(self.told(order, self.sales))

    def test_who_may_do_what(self):
        order = self.draft()
        order.action_price_check()
        check = self.Check.search([('product_tmpl_id', '=', self.tool.id)])
        mine = check.with_user(self.sales)
        for act in (mine.action_same, mine.action_changed, mine.action_set_price):
            with self.assertRaises(AccessError):
                act()
        with self.assertRaises(AccessError):
            mine.read(['old_buy_price'])
        with self.assertRaises(AccessError):
            self.Check.with_user(self.sales).create({'product_tmpl_id': self.tool.id})
        mine.action_withdraw()
        self.assertEqual(check.state, 'cancelled')
        with self.assertRaisesRegex(UserError, 'sudah diproses'):
            check.with_user(self.supply).action_same()

    def test_my_work_counts_the_queue(self):
        self.draft().action_price_check()
        rows = [row for row in self.env['clickerp.my.work'].with_user(self.supply)._documents(set()) if row.get('model') == 'clickerp.price.check']
        self.assertEqual(len(rows), 1)
        self.assertIn('ZK-100', rows[0]['sub'])
        self.assertFalse([row for row in self.env['clickerp.my.work'].with_user(self.sales)._documents(set()) if row.get('model') == 'clickerp.price.check'])
