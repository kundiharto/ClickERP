from datetime import timedelta

from odoo.addons.clickerp_pi_sourcing.tests.common import SourcingCommon

M = 1_000_000.0


class PricingCommon(SourcingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')
        cls.env['pi.pricing.rule'].search([]).active = False
        cls.env['pi.pricing.profile'].search([('id', '!=', cls.env.ref('clickerp_pi_pricing.profile_global').id)]).active = False
        cls.profile = cls.env.ref('clickerp_pi_pricing.profile_global')
        cls.profile.write({'floor_margin_pct': 15, 'target_margin_pct': 25, 'list_uplift_pct': 10, 'admin_commission_pct': 2,
                           'cost_of_money_monthly_pct': 1, 'rounding_step': 100_000, 'fx_buffer_pct': 2, 'stale_buffer_pct': 2,
                           'cost_fresh_days': 30, 'cost_stale_days': 90, 'fx_spike_threshold_pct': 5})
        cls.Service = cls.env['pi.pricing.service']
        cls.today = cls.Service._today(cls.company)   # hari perusahaan; `context_today` bisa berbeda antara 00.00 dan 07.00 WIB
        cls.term45 = cls.env['account.payment.term'].create({'name': '45 hari', 'line_ids': [(0, 0, {
            'value': 'percent', 'value_amount': 100, 'nb_days': 45, 'delay_type': 'days_after'})]})
        role = cls.env.ref('clickerp_pi_pricing.group_discount_approver')
        cls.approver = cls.tech.copy({'login': 'price_approver', 'name': 'price_approver', 'email': 'price_approver@example.com',
                                         'group_ids': [(6, 0, (role | cls.env.ref('base.group_user')).ids)]})

    def sheet(self, product, cost=10 * M, age=0, **vals):
        return self.env['pi.landed.cost.sheet'].with_user(self.finance).create({
            'product_tmpl_id': product.id, 'fob_unit': cost, 'effective_date': self.today - timedelta(days=age), **vals})

    def addon(self, cost=200_000.0, **vals):
        return self.env['pi.pricing.rule'].create({'name': 'Kalibrasi', 'trigger': 'addon', 'fixed_addon_cost': cost, **vals})

    def ready_product(self, approved=5 * M, name='Anemometer Uji Harga'):
        """Produk yang boleh ditawarkan: terverifikasi dan punya versi penawaran disetujui."""
        product = self.make_product(name)
        self.verify(product)
        self.make_version(product, price=approved, approve=True)
        return product

    def inquiry(self, *lines, user=None, **vals):
        return self.env['pi.inquiry'].with_user(user or self.sales).create({
            'origin': 'customer', 'partner_id': self.partner.id, **vals, 'line_ids': [(0, 0, dict({'name': 'Kebutuhan'}, **line)) for line in lines]})

    def line(self, product, **vals):
        return self.inquiry({'product_tmpl_id': product.id, **vals}).line_ids

    def calc(self, product, qty=1, **kw):
        return self.Service._calculate(self.Service._context(product, qty, None, self.company, partner=self.partner, **kw))

    def quote(self, inquiry, user=None):
        return self.env['pi.quote.builder'].with_user(user or self.sales)._from_inquiry(inquiry.with_user(user or self.sales))
