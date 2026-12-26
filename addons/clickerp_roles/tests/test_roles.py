from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

# peran -> (grup yang HARUS dimiliki, grup yang TIDAK boleh dimiliki)
MATRIX = {
    'role_sales': (
        ['base.group_user', 'sales_team.group_sale_salesman_all_leads', 'clickerp_marketing_automation.group_marketing_automation_user',
         'clickerp_sign.group_sign_user', 'clickerp_appointment.group_appointment_user', 'clickerp_sales_marketing_report.group_self'],
        ['clickerp_roles.group_sale_edit_all', 'clickerp_roles.group_business_view', 'clickerp_help.group_help_manager', 'clickerp_sales_marketing_report.group_org', 'clickerp_sales_marketing_report.group_export', 'account.group_account_user', 'hr.group_hr_user', 'clickerp_payroll.group_payroll_user', 'mrp.group_mrp_user',
         'sales_team.group_sale_manager', 'clickerp_helpdesk.group_helpdesk_user']),
    'role_sales_manager': (
        ['clickerp_help.group_help_manager', 'clickerp_roles.role_sales', 'sales_team.group_sale_manager', 'clickerp_pi_core.group_pi_cost', 'clickerp_sales_marketing_report.group_org', 'clickerp_sales_marketing_report.group_targets', 'clickerp_sales_marketing_report.group_export'],
        ['clickerp_sales_marketing_report.group_lock', 'clickerp_pi_pricing.group_discount_approver', 'clickerp_pi_core.group_pi_pricing_approver', 'account.group_account_user', 'base.group_system']),
    'role_accountant': (
        ['account.group_account_user', 'base.group_allow_export', 'clickerp_sign.group_sign_user'],
        ['clickerp_help.group_help_manager', 'clickerp_payroll.group_payroll_user', 'hr.group_hr_user', 'mrp.group_mrp_user', 'account.group_account_manager']),
    'role_sales_admin': (
        ['clickerp_roles.role_sales', 'clickerp_roles.group_sale_edit_all'],
        ['sales_team.group_sale_manager', 'clickerp_pi_core.group_pi_cost', 'clickerp_sales_marketing_report.group_org', 'account.group_account_user']),
    'role_supply': (
        ['purchase.group_purchase_user', 'clickerp_pi_core.group_pi_purchasing'],
        ['stock.group_stock_user', 'clickerp_barcode.group_barcode_user', 'clickerp_help.group_help_manager', 'purchase.group_purchase_manager', 'account.group_account_user']),
    'role_warehouse': (
        ['stock.group_stock_user', 'clickerp_barcode.group_barcode_user'],
        ['purchase.group_purchase_user', 'clickerp_pi_core.group_pi_cost', 'stock.group_stock_manager', 'clickerp_barcode.group_barcode_manager', 'account.group_account_invoice', 'clickerp_help.group_help_manager']),
    'role_supply_manager': (
        ['clickerp_roles.role_supply', 'clickerp_roles.role_warehouse', 'purchase.group_purchase_manager', 'stock.group_stock_manager', 'clickerp_barcode.group_barcode_manager', 'clickerp_help.group_help_manager'],
        ['account.group_account_user', 'clickerp_payroll.group_payroll_user', 'base.group_system']),
    'role_finance_manager': (
        ['clickerp_roles.role_accountant', 'account.group_account_manager', 'clickerp_l10n_id_tax.group_tax_manager', 'clickerp_help.group_help_manager'],
        ['clickerp_payroll.group_payroll_user', 'hr.group_hr_user', 'purchase.group_purchase_manager', 'base.group_system']),
    'role_production': (
        ['mrp.group_mrp_user', 'stock.group_stock_user', 'clickerp_quality.group_quality_user', 'clickerp_planning.group_planning_user'],
        ['clickerp_help.group_help_manager', 'mrp.group_mrp_manager', 'clickerp_quality.group_quality_manager', 'hr.group_hr_user']),
    'role_production_manager': (
        ['clickerp_help.group_help_manager', 'mrp.group_mrp_user', 'mrp.group_mrp_manager', 'clickerp_quality.group_quality_manager', 'stock.group_stock_manager',
         'clickerp_barcode.group_barcode_manager'],
        ['hr.group_hr_manager', 'account.group_account_user']),
    'role_hr': (
        ['hr.group_hr_user', 'hr_holidays.group_hr_holidays_user', 'clickerp_payroll.group_payroll_user',
         'clickerp_appraisals.group_appraisal_user', 'clickerp_planning.group_planning_user'],
        ['clickerp_help.group_help_manager', 'hr.group_hr_manager', 'clickerp_payroll.group_payroll_manager', 'account.group_account_user', 'mrp.group_mrp_user']),
    'role_hr_manager': (
        ['clickerp_help.group_help_manager', 'hr.group_hr_user', 'hr.group_hr_manager', 'clickerp_payroll.group_payroll_manager', 'clickerp_appraisals.group_appraisal_manager',
         'clickerp_planning.group_planning_manager', 'clickerp_performance.group_kpi_org', 'clickerp_performance.group_kpi_targets', 'clickerp_performance.group_kpi_reviews'],
        ['account.group_account_user', 'clickerp_helpdesk.group_helpdesk_user', 'clickerp_performance.group_kpi_policies']),
    'role_director': (
        ['clickerp_roles.group_business_view', 'account.group_account_readonly', 'clickerp_pi_core.group_pi_cost', 'clickerp_help.group_help_manager', 'clickerp_performance.group_kpi_org', 'clickerp_performance.group_kpi_policies', 'clickerp_performance.group_kpi_adjustments', 'clickerp_sales_marketing_report.group_org', 'clickerp_sales_marketing_report.group_lock', 'clickerp_sales_marketing_report.group_export'],
        ['clickerp_sales_marketing_report.group_admin', 'clickerp_performance.group_kpi_targets', 'clickerp_payroll.group_payroll_user', 'account.group_account_invoice', 'account.group_account_user', 'sales_team.group_sale_salesman', 'purchase.group_purchase_user', 'stock.group_stock_user', 'mrp.group_mrp_user', 'hr.group_hr_user', 'base.group_system']),
    'role_service': (
        ['clickerp_helpdesk.group_helpdesk_user', 'project.group_project_user', 'clickerp_planning.group_planning_user',
         'clickerp_appointment.group_appointment_user'],
        ['clickerp_help.group_help_manager', 'clickerp_helpdesk.group_helpdesk_manager', 'account.group_account_user', 'hr.group_hr_user']),
    'role_service_manager': (
        ['clickerp_help.group_help_manager', 'clickerp_helpdesk.group_helpdesk_manager', 'project.group_project_manager', 'clickerp_planning.group_planning_manager'],
        ['clickerp_project.group_project_see_all', 'account.group_account_user', 'clickerp_payroll.group_payroll_user']),
    'role_admin': (
        ['clickerp_project.group_project_see_all', 'sales_team.group_sale_manager', 'purchase.group_purchase_manager', 'account.group_account_manager', 'mrp.group_mrp_manager',
         'hr.group_hr_manager', 'clickerp_helpdesk.group_helpdesk_manager', 'clickerp_payroll.group_payroll_manager',
         'clickerp_approvals.group_approval_manager', 'clickerp_documents.group_documents_manager', 'clickerp_sign.group_sign_manager',
         'clickerp_roles.role_sales_manager', 'clickerp_subscriptions.group_subscription_manager', 'clickerp_pi_core.group_pi_pricing_approver',
         'base.group_system'],
        ['base.group_portal', 'clickerp_pi_pricing.group_discount_approver']),   # ditunjuk per orang, tidak otomatis
}


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestRoleMatrix(TransactionCase):

    def _user(self, role):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': role, 'login': 'u_' + role, 'email': role + '@example.com',
            'group_ids': [(6, 0, [self.env.ref('clickerp_roles.' + role).id])]})

    def test_01_role_grants_exact_group_sets(self):
        for role, (must, must_not) in MATRIX.items():
            user = self._user(role)
            for xmlid in must:
                self.assertTrue(user.has_group(xmlid), '%s harus punya %s' % (role, xmlid))
            for xmlid in must_not:
                self.assertFalse(user.has_group(xmlid), '%s tidak boleh punya %s' % (role, xmlid))

    def test_02_removing_role_removes_its_bundle(self):
        user = self._user('role_hr')
        self.assertTrue(user.has_group('clickerp_payroll.group_payroll_user'))
        user.group_ids = [(3, self.env.ref('clickerp_roles.role_hr').id), (4, self.env.ref('base.group_user').id)]
        self.assertFalse(user.has_group('clickerp_payroll.group_payroll_user'))
        self.assertFalse(user.has_group('hr.group_hr_user'))

    def test_03_only_admin_role_opens_settings(self):
        settings = self.env.ref('base.menu_administration').id
        for role in MATRIX:
            user = self._user(role)
            menus, is_admin = self.env['ir.ui.menu'].with_user(user), role == 'role_admin'
            self.assertEqual(settings in menus._visible_menu_ids(), is_admin, role)
            self.assertEqual(user.has_group('base.group_system'), is_admin, role)
            self.assertEqual(user.has_group('base.group_erp_manager'), is_admin, role)
        admin = self.env.ref('base.user_admin')
        self.assertTrue(admin.has_group('clickerp_roles.role_admin'))
        self.assertTrue(admin.has_group('account.group_account_manager'))

    def test_04_functional_access_by_role(self):
        Ticket, Move, Slip, Order, MO = (self.env['clickerp.helpdesk.ticket'], self.env['account.move'], self.env['hr.payslip.run'],
                                         self.env['sale.order'], self.env['mrp.production'])
        agent, accountant, hr, sales, prod = (self._user(r) for r in ('role_service', 'role_accountant', 'role_hr', 'role_sales', 'role_production'))
        Ticket.with_user(agent).check_access('create')
        with self.assertRaises(AccessError):
            Move.with_user(agent).check_access('read')
        with self.assertRaises(AccessError):
            Slip.with_user(agent).check_access('read')
        Move.with_user(accountant).check_access('read')
        Move.with_user(accountant).check_access('create')
        with self.assertRaises(AccessError):
            Ticket.with_user(accountant).check_access('read')
        with self.assertRaises(AccessError):
            Slip.with_user(accountant).check_access('read')
        Slip.with_user(hr).check_access('read')
        with self.assertRaises(AccessError):
            Order.with_user(hr).check_access('read')
        Order.with_user(sales).check_access('create')
        with self.assertRaises(AccessError):
            Slip.with_user(sales).check_access('read')
        MO.with_user(prod).check_access('write')
        with self.assertRaises(AccessError):
            Move.with_user(prod).check_access('read')
