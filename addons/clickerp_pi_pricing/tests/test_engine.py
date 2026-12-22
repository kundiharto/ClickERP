from datetime import timedelta
from decimal import Decimal as Dec

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import M, PricingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_pricing')
class TestEngine(PricingCommon):

    def price(self, res, kind):
        return res['result'][kind]['price']

    # ------------------------------------------------------------------ biaya
    def test_reference_example_through_odoo(self):
        product = self.make_product()
        self.sheet(product)
        res = self.calc(product, addons=self.addon())
        self.assertEqual([self.price(res, k) for k in ('floor', 'recommended', 'list')], [Dec(12_300_000), Dec(14_000_000), Dec(15_400_000)])
        self.assertEqual(res['confidence'], 'high')

    def test_cost_age_controls_confidence_and_buffer(self):
        for age, level in ((30, 'high'), (31, 'medium'), (90, 'medium'), (91, 'low')):
            product = self.make_product(f'Umur {age}')
            self.sheet(product, age=age)
            res = self.calc(product)
            self.assertEqual(res['confidence'], level, age)
            self.assertEqual(res['requires_reconfirm_cost'], level == 'low')
            self.assertEqual(res['cost']['unit'], Dec(10_000_000) if level == 'high' else Dec(10_200_000))

    def test_today_follows_the_company_not_utc(self):
        """Dini hari WIB tanggal UTC masih kemarin. Zona dipilih supaya kedua tanggal selalu berbeda, kapan pun tes dijalankan."""
        now = self.env.cr.now()
        self.company.tz = 'Pacific/Kiritimati' if now.hour >= 10 else 'Pacific/Pago_Pago'
        today = self.Service._today(self.company)
        self.assertNotEqual(today, now.date())
        product = self.make_product()
        sheet = self.sheet(product, effective_date=today)
        self.assertEqual(self.calc(product)['cost']['id'], sheet.id)
        sheet.effective_date = today + timedelta(days=1)
        self.assertEqual(self.calc(product)['status'], 'pending_sourcing')

    def test_expired_cost_is_low(self):
        product = self.make_product()
        self.sheet(product, age=10, expires_at=self.today - timedelta(days=1))
        res = self.calc(product)
        self.assertEqual((res['confidence'], 'expired' in res['cost']['codes']), ('low', True))

    def test_fx_spike(self):
        product = self.make_product()
        self.sheet(product, cost=100.0, currency_id=self.fcy.id, age=5)
        self.assertEqual(self.calc(product)['cost']['unit'], Dec(1_632_000))   # 100 × 16.000 + penyangga 2%
        rate = self.env['res.currency.rate'].create({'currency_id': self.fcy.id, 'name': self.today, 'inverse_company_rate': 16_640.0,
                                                     'company_id': self.company.id})
        res = self.calc(product)
        self.assertEqual(res['confidence'], 'high')
        self.assertAlmostEqual(float(res['cost']['unit']), 1_697_280, places=2)
        rate.inverse_company_rate = 16_816.0   # +5,1%
        res = self.calc(product)
        self.assertEqual((res['confidence'], res['requires_reconfirm_cost']), ('low', True))
        self.assertIn('fx_spike', res['cost']['codes'])
        rate.inverse_company_rate = 15_500.0   # turun: lantai tidak ikut turun
        self.assertEqual(self.calc(product)['cost']['unit'], Dec(1_632_000))

    def test_missing_rate_is_never_one_to_one(self):
        other = self.env.ref('base.JPY')
        other.active = True
        self.env['res.currency.rate'].search([('currency_id', '=', other.id)]).unlink()
        product = self.make_product()
        self.env['product.supplierinfo'].create({'partner_id': self.supplier.id, 'product_tmpl_id': product.id, 'price': 500.0,
                                                 'currency_id': other.id})
        res = self.calc(product)
        self.assertEqual(res['status'], 'pending_sourcing')
        self.assertIn('JPY', res['message'])
        with self.assertRaises(ValidationError):
            self.sheet(product, cost=10, currency_id=other.id)

    def test_no_cost_is_pending_sourcing(self):
        res = self.calc(self.make_product())
        self.assertEqual((res['status'], res['cost'], res['result']), ('pending_sourcing', None, None))

    def test_approved_analysis_is_used_directly(self):
        analysis = self.approved_analysis()   # 10 × 100 + 200 = 1.200 USD → 120/satuan
        res = self.calc(analysis.product_tmpl_id)
        self.assertEqual(res['cost']['model'], 'pi.cost.analysis')
        self.assertAlmostEqual(float(res['cost']['base']), analysis.landed_unit_cost if 'landed_unit_cost' in analysis._fields else 120 * 16000, places=2)

    def test_raw_supplier_price_is_never_high(self):
        product = self.make_product()
        self.env['product.supplierinfo'].create({'partner_id': self.supplier.id, 'product_tmpl_id': product.id, 'price': 5 * M})
        res = self.calc(product)
        self.assertEqual((res['cost']['source'], res['confidence']), ('supplier_info', 'medium'))

    def test_fifo_stock(self):
        category = self.env['product.category'].create({'name': 'FIFO', 'property_cost_method': 'fifo'})
        product = self.make_product(categ_id=category.id, is_storable=True, standard_price=4 * M)
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        move = self.env['stock.move'].create({
            'product_id': product.product_variant_id.id, 'product_uom_qty': 5, 'price_unit': 4 * M, 'company_id': self.company.id,
            'location_id': self.env.ref('stock.stock_location_suppliers').id, 'location_dest_id': warehouse.lot_stock_id.id})
        move._action_confirm()
        move.quantity, move.picked = 5, True
        move._action_done()
        res = self.calc(product)
        self.assertEqual((res['cost']['source'], res['cost']['base'], res['confidence']), ('stock_fifo', Dec(4_000_000), 'high'))

    def test_uom_conversion(self):
        product = self.make_product()
        self.sheet(product, cost=1 * M)
        dozen = self.env.ref('uom.product_uom_dozen')
        res = self.Service._calculate(self.Service._context(product, 1, dozen, self.company))
        self.assertEqual(res['cost']['unit'], Dec(12_000_000))

    # ------------------------------------------------------------------ profil, termin, aturan
    def test_profile_resolution_order(self):
        parent = self.env['product.category'].create({'name': 'Induk'})
        child = self.env['product.category'].create({'name': 'Anak', 'parent_id': parent.id})
        product = self.make_product(categ_id=child.id, pi_brand='Testo')
        Profile = self.env['pi.pricing.profile']
        self.assertEqual(Profile._resolve(product, self.company), self.profile)
        for vals in ({'brand': 'testo'}, {'category_id': parent.id}, {'category_id': child.id}, {'category_id': child.id, 'brand': 'TESTO'}):
            profile = Profile.create({'name': str(vals), **vals})
            self.assertEqual(Profile._resolve(product, self.company), profile)
        with self.assertRaises(UserError):
            self.profile.unlink()

    def test_profile_rejects_unsafe_values(self):
        for vals in ({'target_margin_pct': 10}, {'target_margin_pct': 84}, {'rounding_step': 0}, {'winloss_window_days': 30}, {'cost_stale_days': 20},
                     {'admin_commission_pct': -1}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.profile.write(vals)

    def test_payment_term_raises_price(self):
        product = self.make_product()
        self.sheet(product)
        cash, credit = self.calc(product), self.calc(product, payment_term=self.term45)
        self.assertEqual((cash['variable'], credit['variable']), (Dec('0.02'), Dec('0.035')))
        self.assertGreater(self.price(credit, 'floor'), self.price(cash, 'floor'))

    def test_rule_conditions_and_line_addon(self):
        product = self.make_product()
        self.sheet(product)
        rule = self.env['pi.pricing.rule'].create({'name': 'Volume', 'delta_margin_pct': -3})
        rule.write({'cond_min_qty': 10, 'cond_brands': 'Testo, Kimo'})
        self.assertEqual(rule.conditions_json, '{"min_qty": 10.0, "brands": ["Testo", "Kimo"]}')
        self.assertFalse(self.calc(product, 9)['result']['applied'])
        self.assertEqual(self.calc(product, 10)['result']['effective_margin'], Dec('0.22'))
        addon = self.addon(cost=1 * M, addon_basis='line')
        self.assertEqual(self.calc(product, 4, addons=addon)['result']['direct_cost'], Dec(10_250_000))
        with self.assertRaises(ValidationError):
            rule.conditions_json = '{"tidak_dikenal": 1}'

    # ------------------------------------------------------------------ menang/kalah
    def sell(self, product, partner, price, days=10):
        order = self.env['sale.order'].create({'partner_id': partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': price, 'tax_ids': [(5, 0, 0)]})]})
        order.action_confirm()
        order.date_order = self.now - timedelta(days=days)
        return order

    def test_winloss_needs_three_customers(self):
        product = self.make_product()
        self.sheet(product)
        partners = self.env['res.partner'].create([{'name': f'Pembeli {i}'} for i in range(3)])
        base = self.price(self.calc(product), 'recommended')
        for partner in partners[:2]:
            self.sell(product, partner, 12.5 * M)
        self.sell(product, partners[2], 12.5 * M, days=200)   # di luar jendela
        res = self.calc(product)
        self.assertEqual((res['winloss'].customers, res['result']['blended'], self.price(res, 'recommended')), (2, False, base))
        self.sell(product, partners[2], 12.5 * M)
        res = self.calc(product)
        self.assertEqual((res['winloss'].customers, res['result']['blended']), (3, True))
        self.assertLess(self.price(res, 'recommended'), base)
        self.assertGreaterEqual(self.price(res, 'recommended'), self.price(res, 'floor'))

    # ------------------------------------------------------------------ hak
    def test_admin_records_follow_roles(self):
        product = self.make_product()
        with self.assertRaises(AccessError):
            self.env['pi.landed.cost.sheet'].with_user(self.sales).create({'product_tmpl_id': product.id, 'fob_unit': 1})
        with self.assertRaises(AccessError):
            self.profile.with_user(self.sales).read(['floor_margin_pct'])
        with self.assertRaises(AccessError):
            self.profile.with_user(self.buyer).write({'floor_margin_pct': 1})
        self.profile.with_user(self.finance).write({'floor_margin_pct': 16})
        addon = self.addon()
        self.assertEqual(addon.with_user(self.sales).name, 'Kalibrasi')
        with self.assertRaises(AccessError):
            addon.with_user(self.sales).read(['fixed_addon_cost'])
