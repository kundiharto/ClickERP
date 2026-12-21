from datetime import timedelta

from odoo import fields

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


class SourcingCommon(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users']

        def user(login, *groups):
            return Users.create({'name': login, 'login': login, 'email': f'{login}@example.com', 'company_id': cls.company.id,
                                 'company_ids': [(6, 0, cls.company.ids)],
                                 'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.finance = user('src_finance', 'clickerp_pi_core.group_pi_finance')
        cls.finance2 = user('src_finance2', 'clickerp_pi_core.group_pi_finance')
        cls.manager = user('src_manager', 'purchase.group_purchase_manager')
        cls.finance_pricer = user('src_fin_pricer', 'clickerp_pi_core.group_pi_finance', 'clickerp_pi_core.group_pi_pricing_approver')
        usd, eur = cls.env.ref('base.USD'), cls.env.ref('base.EUR')
        cls.fcy = eur if cls.company.currency_id == usd else usd
        cls.fcy.active = True
        cls.today = fields.Date.context_today(cls.env['res.users'])
        cls.env['res.currency.rate'].create({'currency_id': cls.fcy.id, 'name': cls.today - timedelta(days=30),
                                             'inverse_company_rate': 16000.0, 'company_id': cls.company.id})
        cls.supplier = cls.env['res.partner'].create({'name': 'PT Sumber Alat Jaya', 'is_company': True})
        cls.supplier2 = cls.env['res.partner'].create({'name': 'CV Mitra Instrumen Nusantara', 'is_company': True})

    # ---- pembantu
    def make_quotation(self, partner=None, price=100.0, product=None, days=90, currency=None, verify=False, lines=None, **vals):
        product = product or self.make_product('Detektor Gas H2S')
        partner = partner or self.supplier
        quotation = self.env['pi.supplier.quotation'].with_user(self.buyer).create({
            'partner_id': partner.id, 'supplier_reference': vals.pop('supplier_reference', f'Q-{partner.id}-{product.id}-{days}'),
            'valid_from_date': self.today, 'valid_until_date': self.today + timedelta(days=days),
            'currency_id': (currency or self.fcy).id,
            'line_ids': [(0, 0, line) for line in (lines if lines is not None else [
                {'product_tmpl_id': product.id, 'min_qty': 1.0, 'unit_price': price, 'lead_time_days': 14, 'warranty_months': 12,
                 'description_supplier': 'H2S-100'}])],
            **vals})
        if verify:
            quotation.action_verify()
        return quotation

    def make_analysis(self, quotation=None, qty=10.0, fx=16000.0, **vals):
        quotation = quotation or self.make_quotation(verify=True)
        return self.env['pi.cost.analysis'].with_user(self.buyer).create({
            'quotation_line_id': quotation.line_ids[:1].id, 'qty': qty, 'fx_mode': 'manual', 'fx_rate': fx,
            'fx_manual_reason': 'Kurs kontrak Finance', **vals})

    def add_component(self, analysis, **vals):
        return self.env['pi.cost.component'].with_user(self.buyer).create({'analysis_id': analysis.id, **vals})

    def approved_analysis(self, **kw):
        analysis = self.make_analysis(**kw)
        self.add_component(analysis, kind='freight', basis='fixed', amount=200.0, currency_id=self.fcy.id)
        analysis.action_submit()
        analysis.approval_request_id.with_user(self.finance).action_approve()
        self.assertEqual(analysis.state, 'approved')
        return analysis

    def process_events(self):
        self.env['clickerp.domain.event']._cron_process()
