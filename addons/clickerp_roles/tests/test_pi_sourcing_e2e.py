"""E2E Sourcing: Inquiry tak terpenuhi → Discovery → kutipan → analisis biaya → verifikasi → hasil kembali ke Inquiry, memakai paket peran."""
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiSourcingEndToEnd(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

        def user(login, *groups):
            return cls.env['res.users'].create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.sales = user('pse_sales', 'clickerp_roles.role_sales')
        cls.supply = user('pse_supply', 'clickerp_roles.role_supply')
        cls.admin = user('pse_admin', 'clickerp_roles.role_admin')
        cls.finance = user('pse_finance', 'clickerp_pi_core.group_pi_finance')
        cls.tech = user('pse_tech', 'clickerp_pi_core.group_pi_technical')
        cls.partner = cls.env['res.partner'].create({'name': 'PT E2E Sourcing Pelanggan'})
        cls.supplier = cls.env['res.partner'].create({'name': 'PT E2E Pemasok Alat', 'is_company': True})
        cls.fcy = cls.env.ref('base.EUR') if cls.env.company.currency_id == cls.env.ref('base.USD') else cls.env.ref('base.USD')
        cls.fcy.active = True
        cls.env['res.currency.rate'].create({'currency_id': cls.fcy.id, 'name': cls.env.cr.now().date() - timedelta(days=30),
                                             'inverse_company_rate': 16000.0, 'company_id': cls.env.company.id})

    def test_unmatched_inquiry_to_discovery_to_resolution(self):
        today = self.env.cr.now().date()
        lead = self.env['crm.lead'].with_user(self.sales).create({'name': 'Butuh detektor H2S', 'partner_id': self.partner.id})
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'lead_id': lead.id, 'line_ids': [(0, 0, {'name': 'detektor gas hidrogen sulfida portabel xq', 'qty': 3})]})
        inquiry.action_analyze()
        line = inquiry.line_ids
        self.assertEqual(line.match_status, 'unmatched')
        line.with_user(self.sales).action_request_discovery()
        discovery = self.env['pi.discovery.request'].search([('origin_ids.res_id', '=', line.id), ('origin_ids.res_model', '=', 'pi.inquiry.line')])
        self.assertEqual(len(discovery), 1, 'peristiwa dari Inquiry membuat satu Permintaan Discovery')
        self.assertEqual(discovery.with_user(self.sales).state, 'new', 'Sales dapat melihat status discovery')

        # Purchasing mencari: kandidat, kutipan, analisis biaya
        discovery = discovery.with_user(self.supply)
        discovery.action_start_search()
        candidate = self.env['product.template'].with_user(self.admin).with_context(default_pi_state='candidate').create({
            'name': 'Detektor Gas H2S Portabel XQ', 'pi_brand': 'XQ', 'pi_model': 'H2S-1', 'type': 'consu'})
        quotation = self.env['pi.supplier.quotation'].with_user(self.supply).create({
            'partner_id': self.supplier.id, 'supplier_reference': 'E2E-1', 'currency_id': self.fcy.id,
            'valid_until_date': today + timedelta(days=90),
            'line_ids': [(0, 0, {'product_tmpl_id': candidate.id, 'unit_price': 700.0, 'lead_time_days': 21, 'warranty_months': 24})]})
        quotation.action_verify()
        analysis = self.env['pi.cost.analysis'].with_user(self.supply).create({
            'quotation_line_id': quotation.line_ids.id, 'qty': 3.0, 'fx_mode': 'manual', 'fx_rate': 16000.0, 'fx_manual_reason': 'Kurs kontrak'})
        self.env['pi.cost.component'].with_user(self.supply).create({'analysis_id': analysis.id, 'kind': 'freight', 'basis': 'fixed', 'amount': 150.0,
                                                                     'currency_id': self.fcy.id})
        analysis.action_submit()
        with self.assertRaises(AccessError):
            analysis.approval_request_id.with_user(self.sales).action_approve()
        analysis.approval_request_id.with_user(self.finance).action_approve()
        self.assertEqual(analysis.state, 'approved')
        with self.assertRaises(AccessError):
            analysis.with_user(self.sales).read(['landed_per_unit'])

        option = self.env['pi.discovery.option'].with_user(self.supply).create({
            'discovery_id': discovery.id, 'product_tmpl_id': candidate.id, 'quotation_line_id': quotation.line_ids.id, 'cost_analysis_id': analysis.id})
        discovery.action_candidates_found()
        discovery.action_start_verification()
        option.action_select()
        discovery.resolution = 'found'
        verification = self.env['pi.verification'].search([('product_tmpl_id', '=', candidate.id), ('kind', '=', 'technical'), ('result', '=', 'pending')])
        verification.with_user(self.tech).action_pass()
        discovery.action_resolve()
        self.env['clickerp.domain.event']._cron_process()
        self.assertEqual(discovery.state, 'resolved')
        bodies = ' '.join(inquiry.message_ids.mapped('body'))
        self.assertIn('Discovery selesai', bodies, 'hasil discovery kembali ke Inquiry')
