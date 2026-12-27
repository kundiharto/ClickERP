"""Pengingat sampai penawaran: satu baris per pelanggan, satu draf untuk semua alatnya."""
from datetime import timedelta

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.clickerp_insights.models.insight_rules import RULES

from .common import UnitCommon


@tagged('post_install', '-at_install', 'clickerp_customer_calibration')
class TestOffer(UnitCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.near = cls.sold(serial='SN-1', months_ago=11)
        cls.near2 = cls.sold(cls.bulk, qty=2, months_ago=11)
        cls.far = cls.sold(serial='SN-3', months_ago=2)
        cls.rule_fn = staticmethod(next(r['fn'] for r in RULES if r['code'] == 'recal_due'))

    def work(self, user):
        return [i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items'] if i['model'] == 'clickerp.customer.unit']

    def test_steps(self):
        self.assertEqual((self.near.step, self.far.step), ('soon', 'ok'))
        self.near.last_calibrated = self.today - timedelta(days=400)
        self.assertEqual(self.near.step, 'late')

    def test_one_reminder_per_customer(self):
        items = self.work(self.sales)
        self.assertEqual(len(items), 1)
        self.assertIn('3 alat', items[0]['title'])
        self.assertIn(self.customer.name, items[0]['title'])
        self.assertEqual(items[0]['date'], str(min(self.near.due_date, self.near2.due_date)))
        self.assertFalse(self.work(self.mate))
        self.policy.ahead_days = 5
        self.assertFalse(self.work(self.sales), 'jaraknya mengikuti pengaturan')
        self.policy.write({'ahead_days': 60, 'remind': False})
        self.assertFalse(self.work(self.sales), 'bisa dimatikan')

    def test_sales_menu_opens_their_own_customers(self):
        opened = lambda user: self.env.ref('clickerp_customer_calibration.action_unit_sale').with_user(user).run()['context']
        self.assertTrue(opened(self.sales).get('search_default_mine'))
        self.assertFalse(opened(self.boss).get('search_default_mine'), 'manajer melihat semuanya')
        self.assertFalse(opened(self.mate).get('search_default_mine'), 'belum punya pelanggan dengan alat')
        self.assertTrue(opened(self.sales).get('search_default_needs_offer'))

    def test_many_customers_do_not_flood_the_list(self):
        Partner = self.env['res.partner'].with_context(skip_dedupe_check=True)
        for index in range(7):
            partner = Partner.create({'name': f'Pelanggan Uji {index}', 'is_company': True, 'user_id': self.sales.id})
            self.Unit.create({'partner_id': partner.id, 'product_id': self.device.id, 'serial': f'X-{index}', 'last_calibrated': self.today - timedelta(days=350 - index)})
        items = self.work(self.sales)
        self.assertEqual(len(items), 6, 'lima pelanggan terdekat dan satu ringkasan')
        rest = [i for i in items if i.get('action')]
        self.assertEqual(len(rest), 1)
        self.assertIn('3 pelanggan lain', rest[0]['title'])
        found = self.Unit.with_user(self.sales).search(rest[0]['action']['domain'])
        self.assertEqual(len(found.partner_id), 8, 'daftarnya memuat semua yang perlu ditawarkan')

    def test_one_draft_for_the_whole_customer(self):
        action = self.near.with_user(self.sales).action_quote()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual((order.state, order.partner_id.commercial_partner_id, order.user_id), ('draft', self.customer, self.sales))
        self.assertEqual(order.order_line.product_id, self.service)
        self.assertEqual(sorted(order.order_line.mapped('product_uom_qty')), [1, 2])
        self.assertEqual(order.order_line[0].price_unit, 650000)
        text = '\n'.join(order.order_line.mapped('name'))
        self.assertIn('SN-1', text)
        self.assertNotIn('SN-3', text, 'yang belum jatuh tempo tidak ikut')
        self.assertEqual((self.near.step, self.near2.step), ('quoted', 'quoted'))
        self.assertEqual(self.near.service_order_name, order.name)
        self.assertFalse(self.work(self.sales), 'sudah ditawarkan')
        again = self.near.with_user(self.sales).action_quote()
        self.assertEqual(again['res_id'], order.id, 'klik kedua membuka draf yang sama')

    def test_cancelled_or_expired_offer_comes_back(self):
        order = self.env['sale.order'].browse(self.near.action_quote()['res_id'])
        order.validity_date = self.today - timedelta(days=1)
        self.assertEqual(self.near.step, 'soon')
        self.assertTrue(self.work(self.sales))
        order.validity_date = self.today + timedelta(days=5)
        self.assertEqual(self.near.step, 'quoted')
        order._action_cancel()
        self.assertEqual(self.near.step, 'soon')
        self.assertNotEqual(self.near.action_quote()['res_id'], order.id)

    def test_confirmed_order_waits_for_the_result(self):
        order = self.env['sale.order'].browse(self.near.action_quote()['res_id'])
        order.with_context(skip_duplicate_check=True).action_confirm()
        self.assertEqual(self.near.step, 'ordered')
        items = self.work(self.sales)
        self.assertEqual(len(items), 1)
        self.assertIn('sertifikat', items[0]['sub'].lower())
        with self.assertRaises(UserError):
            self.near.action_quote()

    def test_selection_from_two_customers_makes_two_drafts(self):
        elsewhere = self.sold(serial='SN-9', partner=self.other)
        action = (self.near | self.far | elsewhere).action_quote()
        orders = self.env['sale.order'].search(action['domain'])
        self.assertEqual(orders.partner_id.commercial_partner_id, self.customer | self.other)
        self.assertEqual(self.far.step, 'quoted', 'yang dipilih sendiri ikut walau belum jatuh tempo')
        self.assertEqual(self.near2.step, 'soon', 'yang tidak dipilih tidak ikut')

    def test_missing_service_says_where_to_set_it(self):
        self.policy.service_product_id = False
        with self.assertRaisesRegex(UserError, 'Kalibrasi Ulang'):
            self.near.action_quote()

    def test_hold(self):
        wizard = self.env['clickerp.customer.unit.hold'].with_user(self.sales).with_context(active_model='clickerp.customer.unit', active_ids=(self.near | self.near2).ids)
        later = wizard.create({'choice': 'pause', 'until': self.today + timedelta(days=30), 'reason': 'Anggaran bulan depan'})
        later.action_apply()
        self.assertEqual((self.near.step, self.near.hold_reason), ('paused', 'Anggaran bulan depan'))
        self.assertFalse(self.work(self.sales))
        self.near.pause_until = self.today
        self.assertEqual(self.near.step, 'soon', 'muncul lagi pada tanggalnya')
        wizard.create({'choice': 'stop', 'reason': 'Alatnya rusak'}).action_apply()
        self.assertFalse((self.near | self.near2).filtered('active'))
        with self.assertRaises(UserError):
            wizard.create({'choice': 'pause', 'until': self.today, 'reason': 'x'}).action_apply()

    def test_insight_card(self):
        card = self.rule_fn(self.env(user=self.sales))
        self.assertEqual((card['count'], card['severity']), (2, 'warning'))
        self.assertIsNone(self.rule_fn(self.env(user=self.mate)))
        self.near.last_calibrated = self.today - timedelta(days=400)
        self.assertEqual(self.rule_fn(self.env(user=self.boss))['severity'], 'critical')
        self.policy.remind = False
        self.assertIsNone(self.rule_fn(self.env(user=self.sales)))
