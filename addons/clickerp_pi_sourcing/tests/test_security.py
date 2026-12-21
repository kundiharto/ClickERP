from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

from .common import SourcingCommon

MODELS = ('pi.supplier.profile', 'pi.supplier.quotation', 'pi.supplier.quotation.line', 'pi.cost.analysis', 'pi.cost.component',
          'pi.discovery.request', 'pi.discovery.option', 'pi.verification.item')


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestSecurity(SourcingCommon):

    def test_sales_cannot_read_cost_data(self):
        quotation = self.make_quotation(verify=True)
        for name in ('pi.supplier.quotation', 'pi.supplier.quotation.line', 'pi.cost.analysis', 'pi.supplier.profile'):
            with self.assertRaises(AccessError, msg=name):
                self.env[name].with_user(self.sales).search([])
        with self.assertRaises(AccessError):
            quotation.with_user(self.sales).read(['name'])
        version_fields = self.env['pi.offer.version'].with_user(self.sales).fields_get(['cost_analysis_id', 'quotation_line_id'])
        self.assertFalse(version_fields, 'Sales tidak melihat sumber biaya pada versi penawaran')

    def test_ai_cannot_write_sourcing_models(self):
        for name in MODELS + ('pi.discovery.origin', 'pi.supplier.role', 'pi.verification.template'):
            self.assertIn(name, WRITE_DENIED_MODELS, name)
        self.assertEqual({'quotation_line_id', 'cost_analysis_id'} - WRITE_DENIED_FIELDS['pi.offer.version'], set())

    def test_module_dependency_graph_is_a_dag(self):
        Module = self.env['ir.module.module']
        pi = Module.search([('name', '=like', 'clickerp_pi_%')])
        deps = {m.name: set(m.dependencies_id.mapped('name')) for m in pi}
        self.assertNotIn('clickerp_pi_inquiry', deps['clickerp_pi_sourcing'])
        self.assertFalse(deps['clickerp_pi_core'] & {m for m in deps if m != 'clickerp_pi_core'}, 'pi_core tidak bergantung pada modul PI lain')
        self.assertFalse(deps.get('clickerp_pi_inquiry', set()) & {'clickerp_pi_sourcing'})

    def test_company_rule_isolates_data(self):
        quotation = self.make_quotation(verify=True)
        other = self.env['res.company'].create({'name': 'PT Perusahaan Lain'})
        stranger = self.env['res.users'].create({
            'name': 'stranger', 'login': 'src_stranger', 'email': 'x@example.com', 'company_id': other.id, 'company_ids': [(6, 0, other.ids)],
            'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'clickerp_pi_core.group_pi_purchasing')])]})
        for model in ('pi.supplier.quotation', 'pi.supplier.quotation.line'):
            self.assertEqual(self.env[model].with_user(stranger).with_company(other).search_count([]), 0, model)
        self.assertTrue(quotation.with_user(self.buyer).exists())
        for model in MODELS:
            self.assertIn('company_id', self.env[model]._fields, f'{model} wajib punya company_id (DK-15)')

    def test_settings_dialog_saves_parameters_for_finance_only(self):
        Settings = self.env['pi.sourcing.settings']
        defaults = Settings.with_user(self.finance).default_get(['require_approved_supplier', 'fx_drift_pct', 'default_ppn_pct'])
        self.assertEqual((defaults['require_approved_supplier'], defaults['default_ppn_pct']), (False, 11.0))
        Settings.with_user(self.finance).create({'require_approved_supplier': True, 'fx_drift_pct': 4.5, 'sod_min_amount': 1000.0,
                                                 'default_ppn_pct': 12.0, 'default_pph22_pct': 2.5}).action_save()
        params = self.env['ir.config_parameter'].sudo()
        self.assertEqual((params.get_str('clickerp_pi_sourcing.require_approved_supplier'), params.get_float('clickerp_pi_sourcing.fx_drift_pct')), ('1', 4.5))
        with self.assertRaises(AccessError):
            Settings.with_user(self.buyer).create({'fx_drift_pct': 1.0})

    def test_sales_and_technical_cannot_read_supplier_or_commercial_verifications(self):
        profile = self.env['pi.supplier.profile'].with_user(self.buyer).create({'partner_id': self.supplier.id})
        profile.action_start_review()
        supplier_check = profile.verification_ids
        product = self.make_product('Alat Aturan Verifikasi')
        technical = self.env['pi.verification'].with_user(self.buyer).create({'product_tmpl_id': product.id})
        for user in (self.sales, self.tech):
            visible = self.env['pi.verification'].with_user(user).search([('id', 'in', (supplier_check + technical).ids)])
            self.assertEqual(visible, technical, user.login)
            with self.assertRaises(AccessError):
                supplier_check.with_user(user).read(['notes'])
        self.assertEqual(self.env['pi.verification'].with_user(self.buyer).search_count([('id', 'in', (supplier_check + technical).ids)]), 2)
