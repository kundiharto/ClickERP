"""Celah paket peran: apa yang boleh dan tidak boleh dilakukan tiap peran (docs/IZIN_DAN_PERAN.md)."""
import json
from datetime import date, timedelta
from unittest.mock import patch

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

COST = 7_654_321
SECRETS = {
    'product.template': ['standard_price'],
    'product.product': ['standard_price', 'avg_cost', 'total_value'],
    'product.supplierinfo': ['price', 'price_discounted', 'discount'],
    'stock.lot': ['standard_price', 'avg_cost', 'total_value'],
    'stock.move': ['price_unit', 'standard_price', 'value', 'remaining_value'],
    'account.invoice.report': ['price_margin', 'inventory_value'],
    'sale.order': ['margin', 'margin_percent'],
    'sale.order.line': ['purchase_price', 'margin', 'margin_percent'],
    'sale.order.template.line': ['purchase_price'],
    'sale.report': ['purchase_price', 'margin', 'margin_percent'],
    'pi.eligibility.policy': ['margin_floor_pct'],
}


class RoleGapCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))

    @classmethod
    def _role(cls, login, *groups):
        return cls.env['res.users'].create({
            'name': login, 'login': f'gap_{login}', 'email': f'gap_{login}@example.com',
            'group_ids': [(6, 0, [cls.env.ref(g if '.' in g else f'clickerp_roles.{g}').id for g in ('base.group_user', *groups)])]})


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCostPrivacy(RoleGapCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sales = cls._role('sales', 'role_sales')
        cls.accountant = cls._role('accountant', 'role_accountant')
        cls.supply = cls._role('supply', 'role_supply')
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Celah'})
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Celah'})
        cls.product = cls.env['product.product'].create({
            'name': 'Alat Celah', 'type': 'consu', 'list_price': 10_000_000, 'standard_price': COST, 'description_sale': 'Alat',
            'pi_brand': 'XQ', 'pi_model': 'C-1', 'seller_ids': [(0, 0, {'partner_id': cls.vendor.id, 'price': COST})]})

    def _order(self, user):
        return self.env['sale.order'].with_user(user).create({
            'partner_id': self.partner.id, 'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 2, 'price_unit': 10_000_000})]})

    def test_01_sales_cannot_reach_cost_through_the_server(self):
        for model, names in SECRETS.items():
            Model = self.env[model].with_user(self.sales)
            for name in names:
                with self.subTest(model=model, field=name):
                    self.assertFalse(Model.has_field_access(Model._fields[name], 'read'))
                    self.assertNotIn(name, Model.fields_get())
                    with self.assertRaises(AccessError):
                        Model.search_read([], [name], limit=1)
        product = self.product.with_user(self.sales)
        self.sales.group_ids += self.env.ref('base.group_allow_export')
        with self.assertRaises(AccessError):
            product.export_data(['name', 'standard_price'])
        for attempt in (lambda: product.search([('standard_price', '>', 1)]),
                        lambda: product.search([('product_tmpl_id.standard_price', '>', 1)]),
                        lambda: product.search([], order='standard_price'),
                        lambda: product.formatted_read_group([], ['categ_id'], ['standard_price:sum']),
                        lambda: product.web_read({'product_tmpl_id': {'fields': {'standard_price': {}}}})):
            with self.assertRaises(AccessError):
                attempt()

    def test_02_cost_holders_still_see_it(self):
        for user in (self.accountant, self.supply):
            for model, names in SECRETS.items():
                Model = self.env[model].with_user(user)
                for name in names:
                    self.assertTrue(Model.has_field_access(Model._fields[name], 'read') or model == 'sale.order.template.line', (user.name, model, name))
            self.assertEqual(self.product.with_user(user).standard_price, COST)
        margin = self._order(self.sales).with_user(self.accountant)
        self.assertEqual(margin.margin, 2 * (10_000_000 - COST))

    def test_03_screens_do_not_carry_cost(self):
        for model, view_type in (('product.template', 'list'), ('product.template', 'form'), ('sale.order', 'form'), ('sale.report', 'pivot')):
            arch = etree.fromstring(self.env[model].with_user(self.sales).get_views([(False, view_type)])['views'][view_type]['arch'])
            names = {node.get('name') for node in arch.iter('field')}
            self.assertFalse(names & {'standard_price', 'margin', 'margin_percent', 'purchase_price'}, (model, view_type))
        arch = etree.fromstring(self.env['product.template'].with_user(self.supply).get_views([(False, 'list')])['views']['list']['arch'])
        self.assertTrue(arch.xpath('//field[@name="standard_price"]'))

    def test_04_quotation_total_has_no_margin_line(self):
        order = self._order(self.sales)
        for lang in filter(lambda code: code in ('en_US', 'id_ID'), self.env['res.lang'].search([]).mapped('code')):
            seen = order.with_user(self.accountant).with_context(lang=lang).read(['extra_total_fields'])[0]['extra_total_fields']
            self.assertIn(order.sudo().margin, [line['value'] for group in seen for line in group['lines']])
            self.env.invalidate_all()
            hidden = order.with_context(lang=lang).read(['extra_total_fields'])[0]['extra_total_fields']
            self.assertNotIn('Margin', json.dumps(hidden))
            self.assertNotIn(order.sudo().margin, [line['value'] for group in hidden for line in group['lines']])
            self.env.invalidate_all()

    def test_05_sales_work_goes_on(self):
        with Form(self.env['sale.order'].with_user(self.sales)) as form:
            form.partner_id = self.partner
            with form.order_line.new() as line:
                line.product_id = self.product
                line.price_unit = 10_000_000
        order = form.record
        self.assertEqual(order.sudo().order_line.purchase_price, COST, 'modal tetap tercatat untuk yang berhak')
        order.copy()
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        self.assertTrue(self.product.with_user(self.sales)._select_seller(quantity=1)['partner_id'])

    def test_06_template_without_cost(self):
        template = self.env['sale.order.template'].create({'name': 'Templat Celah', 'sale_order_template_line_ids': [
            (0, 0, {'name': 'Jasa tanpa produk', 'product_uom_qty': 1, 'price_unit': 500_000, 'purchase_price': COST}),
            (0, 0, {'product_id': self.product.id, 'product_uom_qty': 1})]})
        with Form(self.env['sale.order'].with_user(self.sales)) as form:
            form.partner_id = self.partner
            form.sale_order_template_id = template
        self.assertEqual(len(form.record.order_line), 2)
        self.assertNotIn('purchase_price', form.record.order_line[0]._prepare_template_line_values())

    def test_07_price_limits_are_the_same_for_everyone(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [
            (0, 0, {'name': 'Alat', 'product_tmpl_id': self.product.product_tmpl_id.id})]})
        line = inquiry.line_ids
        self.assertGreater(line.latest_recommendation_id.floor_price, COST)
        panel = line.pricing_panel()
        self.assertNotIn(str(COST), json.dumps(panel, default=str).replace('.', '').replace(',', ''))

    def test_09_slow_stock_insight_hides_value(self):
        from odoo.addons.clickerp_insights.models.insight_rules import slow_stock
        product = self.env['product.product'].create({'name': 'Stok Diam', 'is_storable': True, 'standard_price': COST})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': product.id, 'location_id': warehouse.lot_stock_id.id, 'inventory_quantity': 1}).action_apply_inventory()
        self.assertGreater(slow_stock(self.env(user=self.supply))['amount'], 0)
        seen = slow_stock(self.env(user=self.sales))
        self.assertEqual(seen['amount'], 0)
        self.assertNotIn('Nilai stok', seen['body'])

    def test_08_employee_expense_with_fixed_rate(self):
        """Karyawan tanpa hak biaya tetap bisa memakai jenis pengeluaran bertarif tetap."""
        rate = self.env['product.product'].create({'name': 'Kilometer', 'type': 'service', 'can_be_expensed': True, 'standard_price': 5000})
        employee = self.env['hr.employee'].create({'name': 'Karyawan Celah', 'user_id': self.sales.id})
        expense = self.env['hr.expense'].with_user(self.sales).create({
            'name': 'Perjalanan', 'employee_id': employee.id, 'product_id': rate.id, 'quantity': 10})
        self.assertTrue(expense.product_has_cost)
        self.assertEqual(expense.total_amount, 50_000)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestRoleGaps(RoleGapCommon):

    def _buttons(self, user, model='sale.order'):
        arch = etree.fromstring(self.env[model].with_user(user).get_views([(False, 'form')])['views']['form']['arch'])
        return {node.get('name') for node in arch.iter('button')}

    def test_10_subscriptions(self):
        sales, admin, supply = self._role('sales', 'role_sales'), self._role('admin', 'role_admin'), self._role('supply', 'role_supply')
        self.assertIn('action_invoice_now', self._buttons(sales))
        self.assertFalse(self._buttons(sales) & {'action_sub_reopen', 'action_mark_payment_failed'})
        self.assertLessEqual({'action_invoice_now', 'action_sub_reopen', 'action_mark_payment_failed'}, self._buttons(admin))
        config = self.env.ref('clickerp_subscriptions.menu_config').id
        self.assertIn(config, self.env['ir.ui.menu'].with_user(admin)._visible_menu_ids())
        self.assertNotIn(config, self.env['ir.ui.menu'].with_user(sales)._visible_menu_ids())
        Plan = self.env['clickerp.subscription.plan']
        Plan.with_user(admin).check_access('create')
        with self.assertRaises(AccessError):
            Plan.with_user(sales).check_access('create')
        self.assertFalse(supply.has_group('clickerp_subscriptions.group_subscription_user'))

    def test_11_sales_bills_a_subscription(self):
        sales = self._role('sales', 'role_sales')
        plan = self.env['clickerp.subscription.plan'].search([], limit=1)
        product = self.env['product.product'].create({'name': 'Layanan Celah', 'type': 'service', 'list_price': 100_000, 'clickerp_recurring': True,
                                                      'invoice_policy': 'order'})
        order = self.env['sale.order'].with_user(sales).create({
            'partner_id': self.env['res.partner'].create({'name': 'Pelanggan Langganan'}).id, 'plan_id': plan.id,
            'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 1, 'price_unit': 100_000})]})
        order.action_confirm()
        before = order.sub_invoice_count
        order.action_invoice_now()
        self.assertEqual(order.sub_invoice_count, before + 1)
        with self.assertRaises(AccessError):   # faktur bebas tetap di luar haknya
            self.env['account.move'].with_user(sales).create({'move_type': 'out_invoice', 'partner_id': order.partner_id.id})
        plain = self._role('plain', 'sales_team.group_sale_salesman_all_leads')
        with self.assertRaises(AccessError):
            order.with_user(plain).action_invoice_now()

    # ------------------------------------------------------------------ pengeluaran
    def _expense(self, employee):
        product = self.env['product.product'].search([('can_be_expensed', '=', True)], limit=1)
        expense = self.env['hr.expense'].with_user(employee.user_id).create({
            'name': 'Taksi', 'employee_id': employee.id, 'product_id': product.id, 'quantity': 1, 'total_amount_currency': 50_000})
        expense.action_submit()
        return expense

    def test_20_supervisor_approves_team_expense(self):
        boss, member, other = (self._role(n, 'role_sales') for n in ('boss', 'member', 'other'))
        group = 'hr_expense.group_hr_expense_team_approver'
        self.assertFalse(boss.has_group(group))
        chief = self.env['hr.employee'].create({'name': 'Atasan', 'user_id': boss.id})
        staff = self.env['hr.employee'].create({'name': 'Bawahan', 'user_id': member.id, 'parent_id': chief.id})
        outsider = self.env['hr.employee'].create({'name': 'Tim Lain', 'user_id': other.id})
        self.assertTrue(boss.has_group(group))
        self.assertFalse(member.has_group(group))
        expense = self._expense(staff)
        with self.assertRaises((UserError, AccessError)):
            expense.with_user(member).action_approve()
        with self.assertRaises((UserError, AccessError)):
            expense.with_user(other).action_approve()
        expense.with_user(boss).action_approve()
        self.assertEqual(expense.sudo().state, 'approved')
        # Bukan bawahannya, dan bukan pengajuannya sendiri.
        outsider.expense_manager_id = self.env.ref('base.user_admin')
        foreign = self._expense(outsider)
        with self.assertRaises((UserError, AccessError)):
            foreign.with_user(boss).action_approve()
        chief.expense_manager_id = self.env.ref('base.user_admin')
        own = self._expense(chief)
        with self.assertRaises((UserError, AccessError)):
            own.with_user(boss).action_approve()
        # Hak hilang saat ia bukan atasan lagi.
        staff.parent_id = False
        self.assertFalse(boss.has_group(group))

    def test_21_department_manager_and_manual_right(self):
        lead, manual = self._role('lead', 'role_production'), self._role('manual', 'hr_expense.group_hr_expense_team_approver')
        group = 'hr_expense.group_hr_expense_team_approver'
        head = self.env['hr.employee'].create({'name': 'Kepala', 'user_id': lead.id})
        department = self.env['hr.department'].create({'name': 'Dept Celah'})
        self.env['hr.employee'].create({'name': 'Anggota', 'department_id': department.id})
        department.manager_id = head
        self.assertTrue(lead.has_group(group))
        department.manager_id = False
        self.assertFalse(lead.has_group(group))
        self.assertTrue(manual.has_group(group), 'hak yang diberikan manual tidak ikut dicabut')

    def test_22_hr_staff_may_change_supervisor(self):
        """Staf SDM tidak bisa mengubah pengguna, tetapi mengganti atasan tetap berjalan."""
        hr, boss = self._role('hr', 'role_hr'), self._role('boss', 'role_production')
        chief = self.env['hr.employee'].create({'name': 'Atasan', 'user_id': boss.id})
        staff = self.env['hr.employee'].create({'name': 'Bawahan'})
        staff.with_user(hr).parent_id = chief
        self.assertTrue(boss.has_group('clickerp_roles.group_expense_supervisor'))
        with self.assertRaises(AccessError):
            boss.with_user(hr).write({'group_ids': [(4, self.env.ref('base.group_system').id)]})

    # ------------------------------------------------------------------ SDM
    def test_30_hr_manager_recruitment_and_attendance(self):
        manager, staff = self._role('hrm', 'role_hr_manager'), self._role('hr', 'role_hr')
        for model in ('hr.applicant', 'hr.attendance'):
            for operation in ('read', 'create', 'write', 'unlink'):
                self.env[model].with_user(manager).check_access(operation)
        for group in ('hr_recruitment.group_hr_recruitment_manager', 'hr_attendance.group_hr_attendance_manager'):
            self.assertTrue(manager.has_group(group))
            self.assertFalse(staff.has_group(group))
        with self.assertRaises(AccessError):
            self.env['hr.applicant'].with_user(staff).check_access('create')

    def test_31_hr_staff_runs_payroll(self):
        staff, sales = self._role('hr', 'role_hr'), self._role('sales', 'role_sales')
        structure = self.env.ref('clickerp_payroll.structure_type_employee')
        employee = self.env['hr.employee'].create({
            'name': 'Penerima Gaji', 'date_version': date(2034, 1, 1), 'contract_date_start': date(2034, 1, 1), 'wage': 5_000_000,
            'structure_type_id': structure.id})
        with Form(self.env['hr.payslip.run.wizard'].with_user(staff)) as form:
            form.date_start, form.date_end = date(2034, 3, 1), date(2034, 3, 31)
            form.struct_id = structure.default_struct_id
        action = form.record.action_create()
        run = self.env['hr.payslip.run'].search([('date_start', '=', date(2034, 3, 1))], order='id desc', limit=1)
        self.assertTrue(action)
        self.assertIn(employee, run.slip_ids.employee_id)
        Type = self.env['hr.payroll.structure.type']
        Type.with_user(staff).check_access('read')
        with self.assertRaises(AccessError):
            Type.with_user(staff).check_access('write')
        with self.assertRaises(AccessError):
            Type.with_user(sales).check_access('read')

    def test_32_hr_staff_adds_employees_without_structure(self):
        """Tombol Tambah Karyawan pada Pay Run yang Struktur Gaji-nya kosong."""
        staff = self._role('hr', 'role_hr')
        structure = self.env.ref('clickerp_payroll.structure_type_employee')
        employee = self.env['hr.employee'].create({
            'name': 'Penerima Gaji', 'date_version': date(2034, 1, 1), 'contract_date_start': date(2034, 1, 1), 'wage': 5_000_000,
            'structure_type_id': structure.id})
        run = self.env['hr.payslip.run'].with_user(staff).create({
            'name': 'Tanpa struktur', 'date_start': date(2034, 4, 1), 'date_end': date(2034, 4, 30)})
        run.action_generate_slips()
        slip = run.slip_ids.filtered(lambda s: s.employee_id == employee)
        self.assertEqual(slip.struct_id, structure.default_struct_id)
        run.action_recompute()
        # Data kontraknya sendiri tetap tertutup.
        with self.assertRaises(AccessError):
            employee.with_user(staff).version_id.read(['wage'])

    # ------------------------------------------------------------------ akuntan
    def test_40_accountant_fills_bill_from_purchase_order(self):
        accountant, sales = self._role('accountant', 'role_accountant'), self._role('sales', 'role_sales')
        product = self.env['product.product'].create({'name': 'Bahan Celah', 'type': 'consu', 'purchase_method': 'purchase'})
        vendor = self.env['res.partner'].create({'name': 'Pemasok Tagihan'})
        order = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_qty': 3, 'price_unit': 100_000})]})
        order.button_confirm()
        Union = self.env['purchase.bill.union']
        found = Union.with_user(accountant).search([('purchase_order_id', '=', order.id)])
        self.assertTrue(found)
        with Form(self.env['account.move'].with_user(accountant).with_context(default_move_type='in_invoice')) as form:
            form.purchase_vendor_bill_id = found
        self.assertEqual(form.record.partner_id, vendor)
        self.assertEqual(form.record.invoice_line_ids.purchase_line_id, order.order_line)
        with self.assertRaises(AccessError):
            order.with_user(accountant).unlink()
        with self.assertRaises(AccessError):
            self.env['purchase.order'].with_user(accountant).check_access('create')
        with self.assertRaises(AccessError):
            Union.with_user(sales).check_access('read')

    # ------------------------------------------------------------------ Manajer Layanan
    def test_45_service_manager_runs_projects_without_sales_rights(self):
        """Proyek dan tugas bisa dibuat lewat formulir tanpa hak Penjualan, juga di instalasi yang memasang `sale_project`."""
        user = self._role('service_manager', 'role_service_manager')
        self.assertFalse(user.has_group('sales_team.group_sale_salesman'))
        with Form(self.env['project.project'].with_user(user)) as form:
            form.name = 'Proyek Layanan'
        project = form.record
        self.assertEqual(project.name, 'Proyek Layanan')
        if 'allow_billable' in project._fields:
            with Form(project) as form:
                form.allow_billable = True
                form.partner_id = self.env['res.partner'].with_user(user).create({'name': 'Pelanggan Layanan'})
            self.assertTrue(project.partner_id)
        with Form(self.env['project.task'].with_user(user).with_context(default_project_id=project.id)) as form:
            form.name = 'Tugas Layanan'
        self.assertEqual(form.record.project_id, project)

    def test_46_project_forecast_cost_needs_the_cost_right(self):
        """Penjualan sekaligus Manajer Layanan membuka proyek tanpa melihat perkiraan biayanya (`sale_project_margin`)."""
        Project = self.env['project.project']
        both = self._role('sales_service', 'role_sales', 'role_service_manager')
        holder = self._role('sales_service_cost', 'role_sales', 'role_service_manager', 'clickerp_pi_core.group_pi_cost')
        names = ('estimated_cost', 'estimated_cost_ratio')
        for name in names:
            self.assertFalse(Project.with_user(both).has_field_access(Project._fields[name], 'read'))
            self.assertTrue(Project.with_user(holder).has_field_access(Project._fields[name], 'read'))
        project = Project.create({'name': 'Proyek Bersama'})
        with_margin = 'sale_project_margin' in self.env['ir.module.module']._installed()
        if with_margin:
            partner = self.env['res.partner'].create({'name': 'Pelanggan Biaya'})
            service = self.env['product.product'].create({'name': 'Jasa Biaya', 'type': 'service', 'list_price': 100, 'standard_price': 40})
            order = self.env['sale.order'].create({
                'partner_id': partner.id, 'order_line': [(0, 0, {'product_id': service.id, 'product_uom_qty': 1, 'price_unit': 100})]})
            order.action_confirm()
            project.write({'allow_billable': True, 'partner_id': partner.id, 'sale_line_id': order.order_line.id})
        self.env.flush_all()
        for user, visible in ((both, False), (holder, with_margin)):
            self.env.invalidate_all()
            with self.subTest(user=user.name):
                self.assertEqual(Form(project.with_user(user)).name, 'Proyek Bersama')
                Form(Project.with_user(user))
                arch = etree.fromstring(Project.with_user(user).get_views([(False, 'form')])['views']['form']['arch'])
                self.assertEqual(bool(arch.xpath('//field[@name="estimated_cost_ratio"]')), visible)
                self.assertEqual(bool(arch.xpath('//button[@name="action_estimated_margin"]')), visible)
        if with_margin:
            self.assertEqual(project.with_user(holder).read(names)[0]['estimated_cost'], 40)
        with self.assertRaises(AccessError):
            project.with_user(both).read(names)

    # ------------------------------------------------------------------ layanan luar
    def test_50_no_lookup_until_switched_on(self):
        self.env['ir.config_parameter'].sudo().search([('key', '=', 'clickerp_roles.partner_lookup_enabled')]).unlink()
        user, Api, Vies = self._role('sales', 'role_sales'), type(self.env['iap.autocomplete.api']), 'odoo.addons.partner_autocomplete.models.res_partner.check_vies'
        Partner = self.env['res.partner'].with_user(user)
        with patch.object(Api, '_contact_iap', return_value={'data': []}) as contact, patch(Vies, return_value=None) as vies:
            for name, value in (('name', 'PT Rahasia'), ('name', 'PT 01234567'), ('vat', 'BE0477472701'), ('duns', '123456789')):
                self.assertEqual(Partner.autocomplete_by_field(name, value, 0), [])
            self.assertTrue(Partner.enrich_by_domain('rahasia.example').get('error'))
            contact.assert_not_called()
            vies.assert_not_called()
            settings = self.env['res.config.settings'].create({})
            self.assertFalse(settings.clickerp_partner_lookup)
            settings.clickerp_partner_lookup = True
            settings.execute()
            Partner.autocomplete_by_field('name', 'PT Rahasia', 0)
            contact.assert_called_once()

    def test_51_settings_switch_replaces_module_toggle(self):
        arch = etree.fromstring(self.env['res.config.settings'].get_views([(self.env.ref('base.res_config_settings_view_form').id, 'form')])['views']['form']['arch'])
        self.assertTrue(arch.xpath('//field[@name="clickerp_partner_lookup"]'))
        self.assertEqual({node.get('invisible') for node in arch.xpath('//field[@name="module_partner_autocomplete"]')}, {'1'})


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPriceApproval(RoleGapCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['pi.pricing.rule'].search([]).active = False
        cls.env.ref('clickerp_pi_pricing.group_discount_approver').user_ids = [(5,)]   # penyetuju sungguhan tidak ikut campur
        cls.env.ref('clickerp_pi_pricing.profile_global').write({'rounding_step': 1000, 'floor_margin_pct': 15, 'target_margin_pct': 25})
        cls.sales, cls.manager, cls.approver = cls._role('sales', 'role_sales'), cls._role('manager', 'role_sales_manager'), cls._role('approver', 'role_sales')
        cls.admin, cls.admin2 = cls._role('admin', 'role_admin'), cls._role('admin2', 'role_admin')
        cls.partner = cls.env['res.partner'].create({'name': 'PT Harga Celah'})
        cls.product = cls.env['product.template'].create({'name': 'Alat Harga Celah', 'type': 'consu', 'pi_brand': 'XQ', 'pi_model': 'H-9', 'description_sale': 'Alat'})
        cls.env['pi.landed.cost.sheet'].with_user(cls.admin).create({'product_tmpl_id': cls.product.id, 'fob_unit': 8_000_000})

    def _request(self, user, factor):
        line = self.env['pi.inquiry'].with_user(user).create({'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [
            (0, 0, {'name': 'Alat', 'product_tmpl_id': self.product.id})]}).line_ids
        line.selected_unit_price = line.latest_recommendation_id.floor_price * factor
        line.request_price_override({'reason_code': 'strategic'})
        return line.price_override_id

    def _refused(self, override, user):
        for attempt in (lambda: override.with_user(user).decide('approve'), lambda: override.approval_request_id.with_user(user).action_approve()):
            with self.assertRaises((UserError, AccessError)), self.env.cr.savepoint():
                attempt()
        self.assertEqual(override.sudo().state, 'pending')

    def test_60_only_the_appointed_approve_any_gap(self):
        self.approver.write({'group_ids': [(4, self.env.ref('clickerp_pi_pricing.group_discount_approver').id)]})
        for factor in (0.98, 0.90):
            override = self._request(self.sales, factor)
            for other in (self.sales, self.manager, self.admin):
                self._refused(override, other)
            override.with_user(self.approver).decide('approve')
            self.assertEqual((override.sudo().state, override.sudo().self_approved), ('approved', False))

    def test_61_approver_may_decide_their_own(self):
        self.approver.write({'group_ids': [(4, self.env.ref('clickerp_pi_pricing.group_discount_approver').id)]})
        own = self._request(self.approver, 0.90)
        self._refused(own, self.admin)
        own.with_user(self.approver).decide('approve')
        self.assertEqual((own.sudo().state, own.sudo().self_approved), ('approved', True))

    def test_62_nobody_is_appointed_automatically(self):
        with self.assertRaisesRegex(UserError, 'Penyetuju Diskon'):
            self._request(self.admin, 0.90)

    def test_63_offer_version_needs_another_approver(self):
        offer = self.env['pi.offer'].with_user(self.admin).create({'product_tmpl_id': self.product.id})
        version = self.env['pi.offer.version'].with_user(self.admin).create({'offer_id': offer.id, 'selling_price': 12_000_000, 'purchase_cost': 8_000_000,
                                                                               'warranty_months': 12, 'valid_until_date': fields.Date.today() + timedelta(days=30)})
        version.action_submit()
        with self.assertRaises((UserError, AccessError)), self.env.cr.savepoint():
            version.approval_request_id.with_user(self.admin).action_approve()
        with self.assertRaises((UserError, AccessError)), self.env.cr.savepoint():
            version.approval_request_id.with_user(self.manager).action_approve()
        version.approval_request_id.with_user(self.admin2).action_approve()
        self.assertEqual(version.sudo().approval_request_id.state, 'approved')
