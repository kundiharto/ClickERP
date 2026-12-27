from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestQuoteCost(SourcingCommon):
    """Harga beli naik lewat revisi kutipan pemasok: penawaran pelanggan yang masih terbuka diberi tanda, tanpa angka modal."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.seller = cls.env['res.users'].create({'name': 'Sales Uji Modal', 'login': 'src_seller', 'email': 'src_seller@example.com', 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                                  'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', 'sales_team.group_sale_salesman')])]})
        cls.product = cls.env['product.template'].create({'name': 'Detektor Gas', 'type': 'consu', 'purchase_ok': True, 'sale_ok': True, 'list_price': 5000000})
        cls.quotation = cls.make_quotation(cls, product=cls.product, price=100.0, verify=True)

    def offer(self, qty=1, product=None, state='sent'):
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, 'user_id': self.seller.id, 'order_line': [
            (0, 0, {'product_id': (product or self.product).product_variant_id.id, 'product_uom_qty': qty, 'price_unit': 5000000})]})
        if state != 'draft':
            order.sudo().action_quotation_sent()
        if state == 'sale':
            order.sudo().action_confirm()
        return order

    def revise(self, price, quotation=None, **vals):
        quotation = quotation or self.quotation
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(quotation.with_user(self.buyer).action_revise()['res_id'])
        revision.line_ids.write({'unit_price': price, **vals})
        revision.action_verify()
        self.process_events()
        return revision

    def test_open_quotes_are_marked_and_confirmed_orders_are_not(self):
        draft, sent, sold = self.offer(state='draft'), self.offer(), self.offer(state='sale')
        self.revise(120.0)
        self.assertTrue(draft.order_line.pi_cost_raised_at)
        self.assertTrue(sent.order_line.pi_cost_raised_at)
        self.assertFalse(sold.order_line.pi_cost_raised_at)
        self.assertIn('Detektor Gas', sent.pi_cost_note)
        self.assertFalse(sold.pi_cost_note)

    def test_the_note_never_shows_the_buying_price_or_vendor(self):
        order = self.offer()
        self.revise(123.45)
        note = order.with_user(self.seller).pi_cost_note
        for hidden in ('123', '100', self.supplier.name, self.quotation.name):
            self.assertNotIn(hidden, note)

    def test_same_or_lower_price_leaves_no_mark(self):
        order = self.offer()
        lower = self.revise(100.0)
        self.revise(80.0, quotation=lower)
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def test_quote_made_after_the_change_has_no_mark(self):
        self.revise(120.0)
        self.env.cr.execute("UPDATE clickerp_domain_event SET occurred_at = occurred_at - interval '1 hour', state = 'pending' WHERE code = 'pi.purchase.price.changed'")
        self.env.cr.execute("DELETE FROM clickerp_domain_event_handled WHERE event_id IN (SELECT id FROM clickerp_domain_event WHERE code = 'pi.purchase.price.changed')")
        self.env.invalidate_all()
        order = self.offer()
        self.process_events()
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def test_only_the_tier_that_went_up_counts(self):
        product = self.env['product.template'].create({'name': 'Termometer Uji', 'type': 'consu', 'purchase_ok': True, 'sale_ok': True})
        quotation = self.make_quotation(product=product, verify=True, lines=[{'product_tmpl_id': product.id, 'min_qty': 1, 'unit_price': 100.0}, {'product_tmpl_id': product.id, 'min_qty': 10, 'unit_price': 90.0}])
        few, many = self.offer(qty=2, product=product), self.offer(qty=20, product=product)
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(quotation.with_user(self.buyer).action_revise()['res_id'])
        revision.line_ids.filtered(lambda l: l.min_qty == 10).unit_price = 95.0
        revision.action_verify()
        self.process_events()
        self.assertFalse(few.order_line.pi_cost_raised_at)
        self.assertTrue(many.order_line.pi_cost_raised_at)

    def test_cheaper_vendor_already_in_use_means_no_mark(self):
        self.make_quotation(partner=self.supplier2, product=self.product, price=70.0, verify=True)
        order = self.offer()
        self.revise(120.0)
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def test_weaker_quote_currency_is_compared_in_company_money(self):
        """120 dalam mata uang perusahaan jauh di bawah 100 mata uang asing."""
        order = self.offer()
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(self.quotation.with_user(self.buyer).action_revise()['res_id'])
        revision.currency_id = self.company.currency_id
        revision.line_ids.unit_price = 120.0
        revision.action_verify()
        self.process_events()
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def test_new_price_clears_the_mark(self):
        order = self.offer(state='draft')
        self.revise(120.0)
        line = order.order_line.with_user(self.seller)
        line.price_unit = line.price_unit
        self.assertTrue(line.pi_cost_raised_at, 'harga yang sama belum berarti ditinjau')
        line.price_unit = 5500000
        self.assertFalse(line.pi_cost_raised_at)
        self.assertFalse(order.pi_cost_note)

    def test_keep_price_clears_the_mark_and_is_recorded(self):
        order = self.offer()
        revision = self.revise(120.0)
        order.with_user(self.seller).action_pi_keep_price()
        self.assertFalse(order.order_line.pi_cost_raised_at)
        self.assertIn('Detektor Gas', order.message_ids[0].body)
        self.assertEqual(order.message_ids[0].author_id, self.seller.partner_id)
        self.assertEqual(order.state, 'sent', 'penawarannya tetap bisa disetujui pelanggan')
        self.revise(130.0, quotation=revision)
        self.assertTrue(order.order_line.pi_cost_raised_at, 'kenaikan berikutnya kabar baru')

    def test_other_salespeople_cannot_keep_the_price(self):
        other = self.seller.copy({'login': 'src_seller2', 'email': 'src_seller2@example.com'})
        order = self.offer()
        self.revise(120.0)
        with self.assertRaises(AccessError):
            order.with_user(other).action_pi_keep_price()

    def test_mark_is_written_only_by_the_system(self):
        order = self.offer()
        self.revise(120.0)
        with self.assertRaises(AccessError):
            order.order_line.with_user(self.seller).write({'pi_cost_raised_at': False})

    def test_copied_quote_starts_clean(self):
        order = self.offer()
        self.revise(120.0)
        self.assertFalse(order.copy().order_line.pi_cost_raised_at)

    # ------------------------------------------------------------------ batas dan sumber lain
    def limit(self, percent):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi_sourcing.cost_rise_pct', str(percent))

    def test_small_rises_stay_quiet_below_the_limit(self):
        self.limit(10)
        order = self.offer()
        small = self.revise(109.0)
        self.assertFalse(order.order_line.pi_cost_raised_at)
        self.revise(125.0, quotation=small)
        self.assertTrue(order.order_line.pi_cost_raised_at)

    def test_every_rise_is_told_by_default(self):
        order = self.offer()
        self.revise(100.5)
        self.assertTrue(order.order_line.pi_cost_raised_at)

    def test_limit_is_a_finance_setting(self):
        Settings = self.env['pi.sourcing.settings']
        self.assertEqual(Settings.with_user(self.finance).default_get(['cost_rise_pct'])['cost_rise_pct'], 0)
        Settings.with_user(self.finance).create({'cost_rise_pct': 7.5}).action_save()
        self.assertEqual(Settings.with_user(self.finance).default_get(['cost_rise_pct'])['cost_rise_pct'], 7.5)
        with self.assertRaises(AccessError):
            Settings.with_user(self.buyer).create({'cost_rise_pct': 1.0}).action_save()

    def landed(self, quotation=None, freight=200.0, fx=16000.0):
        analysis = self.make_analysis(quotation=quotation or self.quotation, fx=fx)
        self.add_component(analysis, kind='freight', basis='fixed', amount=freight, currency_id=self.fcy.id)
        analysis.action_submit()
        analysis.approval_request_id.with_user(self.finance).action_approve()
        self.process_events()
        return analysis

    def test_dearer_landed_cost_is_told(self):
        order = self.offer()
        self.landed()
        self.assertFalse(order.order_line.pi_cost_raised_at, 'analisis pertama belum punya pembanding')
        self.landed(freight=150.0)
        self.assertFalse(order.order_line.pi_cost_raised_at, 'lebih murah')
        self.landed(freight=400.0)
        self.assertTrue(order.order_line.pi_cost_raised_at)

    def test_one_rise_is_told_once(self):
        """Harga kutipan naik sudah dikabarkan; analisis biaya atas kutipan yang sama tidak mengabarkannya lagi."""
        order = self.offer()
        self.landed()
        revision = self.revise(120.0)
        order.with_user(self.seller).action_pi_keep_price()
        self.landed(quotation=revision)
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def test_landed_cost_of_a_vendor_not_in_use(self):
        self.landed()
        self.make_quotation(partner=self.supplier2, product=self.product, price=40.0, verify=True)
        order = self.offer()
        self.landed(freight=900.0)
        self.assertFalse(order.order_line.pi_cost_raised_at)

    def drift(self, rate):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi_sourcing.fx_drift_pct', '5')
        analysis = self.env['pi.cost.analysis'].with_user(self.buyer).create({'quotation_line_id': self.quotation.line_ids.id, 'fx_mode': 'odoo', 'fx_date': self.today})
        analysis.action_submit()
        analysis.approval_request_id.with_user(self.finance).action_approve()
        order = self.offer()
        self.env['res.currency.rate'].create({'currency_id': self.fcy.id, 'name': self.today - timedelta(days=1), 'inverse_company_rate': rate, 'company_id': self.company.id})
        self.env.invalidate_all()
        self.env['pi.cost.analysis']._cron_check_fx_drift()
        self.process_events()
        self.assertTrue(analysis.fx_drift_flagged)
        return order

    def test_rate_going_up_is_told(self):
        self.assertTrue(self.drift(17600.0).order_line.pi_cost_raised_at)

    def test_rate_going_down_is_not(self):
        self.assertFalse(self.drift(14400.0).order_line.pi_cost_raised_at)
