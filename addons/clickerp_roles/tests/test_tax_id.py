from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestTaxIdIntegration(TransactionCase):
    """Integrasi A10 (Pajak Indonesia) dengan Peran, Persetujuan, dan Insight."""

    def test_01_roles(self):
        accountant = self.env.ref('clickerp_roles.role_accountant')
        admin = self.env.ref('clickerp_roles.role_admin') if self.env.ref('clickerp_roles.role_admin', raise_if_not_found=False) else None
        self.assertIn(self.env.ref('clickerp_l10n_id_tax.group_tax_user'), accountant.all_implied_ids)
        self.assertNotIn(self.env.ref('clickerp_l10n_id_tax.group_tax_manager'), accountant.all_implied_ids)
        if admin:
            self.assertIn(self.env.ref('clickerp_l10n_id_tax.group_tax_manager'), admin.all_implied_ids)

    def test_02_approval_gate_blocks_closing(self):
        p = self.env['clickerp.tax.vat.period'].create({'year': 2045, 'month': '1'})
        self.assertFalse(p._approval_required())  # nonaktif bawaan
        self.env.ref('clickerp_roles.gate_vat_period').active = True
        self.assertTrue(p._approval_required())
        with self.assertRaises(UserError):
            p.action_close()
        self.assertEqual(p.state, 'draft')

    def test_03_insight_rules_registered(self):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        codes = {r['code'] for r in RULES}
        self.assertTrue({'tax_vat_period_overdue', 'tax_withholding_draft_old'} <= codes)

    def test_04_insight_overdue_period(self):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        self.env['clickerp.tax.vat.period'].create({'year': 2020, 'month': '1'})
        fn = next(r['fn'] for r in RULES if r['code'] == 'tax_vat_period_overdue')
        result = fn(self.env)
        self.assertTrue(result)
