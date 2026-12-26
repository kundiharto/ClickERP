"""SDM terpadu di antara modul lain: karyawan keluar, kartu kerja, dashboard, dan batas haknya."""
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase

TAGS = ('post_install', '-at_install', 'clickerp_roles')
HCM_RULES = ('hcm_contract_expiring', 'hcm_probation_review_due', 'hcm_attendance_anomaly_nudge', 'hcm_leave_pending_approval', 'hcm_asset_return_overdue',
             'hcm_payroll_anomaly_blocker', 'hcm_commission_ready_review', 'hcm_reimbursement_pending', 'hcm_payslip_published')


@tagged(*TAGS)
class TestHcmOffboarding(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Uji', 'user_id': cls.staff_user.id})
        cls.product = cls.env['product.product'].create({'name': 'Barang Uji', 'type': 'service', 'list_price': 100})

    def order(self, **vals):
        return self.env['sale.order'].create({'partner_id': self.partner.id, 'user_id': self.staff_user.id, 'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 1})], **vals})

    def leaving(self):
        return self.env['hcm.offboarding'].with_user(self.hr_manager).create({'employee_id': self.staff.id, 'reason_id': self.env['hr.departure.reason'].search([], limit=1).id})

    def test_open_work_moves_and_history_stays(self):
        quote, closed = self.order(), self.order()
        closed.action_cancel()
        category = self.env['clickerp.approval.category'].create({'name': 'Uji Keluar', 'approver_ids': [(0, 0, {'user_id': self.staff_user.id})]})
        waiting, decided = [self.env['clickerp.approval.request'].with_user(self.other_user).create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.other_user.id}) for _n in range(2)]
        for request in (waiting, decided):
            request.action_confirm()
        decided.with_user(self.staff_user).action_approve()
        record = self.leaving()
        record.action_scan()
        impact = {i.key: i for i in record.impact_ids}
        self.assertEqual((impact['customer'].count, impact['quotation'].count, impact['approval'].count, impact['approval_rule'].count), (1, 1, 1, 1))
        self.assertEqual((impact['wa_chat'].status, impact['customer'].status), ('unavailable', 'available'))
        record.successor_id = self.boss
        record.action_transfer_all()
        self.assertEqual((quote.user_id, self.partner.user_id, closed.user_id), (self.boss_user, self.boss_user, self.staff_user))
        self.assertEqual((waiting.sudo().approver_ids.user_id, decided.sudo().approver_ids.user_id, category.approver_ids.user_id), (self.boss_user, self.staff_user, self.boss_user))
        waiting.with_user(self.boss_user).action_approve()
        self.assertEqual(waiting.state, 'approved')

    def test_shared_tasks_keep_the_colleague(self):
        task = self.env['project.task'].create({'name': 'Tugas Uji', 'project_id': self.env['project.project'].create({'name': 'Proyek Uji'}).id, 'user_ids': [(6, 0, (self.staff_user | self.other_user).ids)]})
        record = self.leaving()
        record.action_scan()
        record.successor_id = self.boss
        record.impact_ids.filtered(lambda i: i.key == 'task').action_transfer()
        self.assertEqual(task.user_ids, self.boss_user | self.other_user)

    def test_hr_sees_the_count_only(self):
        self.order()
        record = self.leaving()
        record.action_scan()
        with self.assertRaises(UserError):
            record.impact_ids.filtered(lambda i: i.key == 'quotation').action_open()


@tagged(*TAGS)
class TestHcmRoles(HcmCase):

    def test_role_reach(self):
        staff, manager, sales, director = [new_test_user(self.env, f'sdm_{r}', groups=f'clickerp_roles.{r}') for r in ('role_hr', 'role_hr_manager', 'role_sales', 'role_director')]
        can = lambda user, model, op='read': self.env[model].with_user(user).has_access(op)  # noqa: E731
        self.assertTrue(can(staff, 'hcm.document') and can(staff, 'hcm.attendance.import', 'create') and can(staff, 'hcm.attendance.issue', 'write'))
        self.assertFalse(can(staff, 'hcm.policy') or can(staff, 'hcm.audit.log'))
        self.assertTrue(can(manager, 'hcm.policy', 'write') and can(manager, 'hcm.audit.log'))
        for user in (sales, director):
            self.assertFalse(can(user, 'hcm.policy') or can(user, 'hcm.audit.log') or can(user, 'hcm.offboarding') or can(user, 'hcm.attendance.import'))
            self.assertFalse(self.env['hcm.document'].with_user(user).search([]))
        with self.assertRaises(AccessError):
            self.staff.with_user(sales).read(['identification_id'])

    def test_ai_and_whatsapp_never_reach_hcm(self):
        from odoo.addons.clickerp_ai.models.ai_tools import BLOCKED_MODELS, EXTERNAL_BLOCKED_MODELS
        from odoo.addons.clickerp_wa_hub.models.binding import DENIED_PREFIXES
        for blocked in (BLOCKED_MODELS, EXTERNAL_BLOCKED_MODELS, DENIED_PREFIXES):
            self.assertIn('hcm.', blocked)

    def test_dashboard(self):
        self.staff.contract_date_end = fields.Date.today() + timedelta(days=20)
        manager = new_test_user(self.env, 'sdm_papan', groups='clickerp_roles.role_hr_manager')
        board = self.env['clickerp.dashboard'].with_user(manager)
        layout = board.get_layout('hr')
        self.assertIn('kpi_attendance_issues', layout['kpis'])
        self.assertIn('hr_expiring', layout['lists'])
        cards = ['kpi_attendance_issues', 'kpi_overtime', 'hr_expiring', 'hr_moves', 'hr_assets']
        data = board.get_data([{'code': c} for c in cards])
        data = data.get('widgets', data)
        for card in cards:
            self.assertIn(data[card]['status'], ('ok', 'empty'), card)
        self.assertIn('Karyawan Uji', str(data['hr_expiring']))

    def test_people_view(self):
        """Kartu yang datanya belum ada berstatus kosong, bukan nol. Staf SDM tidak mendapat sudut pandang pimpinan."""
        manager, staff = [new_test_user(self.env, f'sdm_pimpin_{r}', groups=f'clickerp_roles.{r}') for r in ('role_hr_manager', 'role_hr')]
        Board = self.env['clickerp.dashboard']
        layout = Board.with_user(manager).get_layout('people')
        self.assertEqual(layout['view'], 'people')
        self.assertEqual(len(layout['focus']), 6)
        self.assertNotIn('people', [v['id'] for v in Board.with_user(staff).get_layout()['views']])
        cards = [*layout['kpis'], *layout['lists'], *layout['focus']]
        data = Board.with_user(manager).get_data([{'code': c} for c in cards])['widgets']
        for card in cards:
            self.assertIn(data[card]['status'], ('ok', 'empty'), card)
        empty = self.env['res.company'].create({'name': 'Kosong Papan Uji'})
        manager.company_ids |= empty
        alone = Board.with_user(manager).with_context(allowed_company_ids=empty.ids).get_data([{'code': c} for c in ('kpi_people_cost', 'hr_load', 'hr_scores', 'hr_training', 'hr_pulse')])['widgets']
        self.assertEqual({card: row['status'] for card, row in alone.items()}, dict.fromkeys(alone, 'empty'))

    def test_my_space_with_every_module(self):
        data = self.env['hcm.my.space'].with_user(self.staff_user).get_data()
        self.assertNotIn('error', [s['status'] for s in data['sections']])
        self.assertEqual(data['sections'][-1]['key'], 'help')


@tagged(*TAGS)
class TestHcmInsights(HcmCase):

    def rows(self, code, record):
        rule = self.env['clickerp.insight.rule'].sudo().search([('code', '=', code)])
        self.env['clickerp.insight.engine'].sudo()._evaluate(rule, record)
        return self.env['clickerp.insight'].sudo().search([('rule_id', '=', rule.id), ('res_id', '=', record.id)])

    def test_rules_are_active_and_pass_their_own_tests(self):
        rules = self.env['clickerp.insight.rule'].sudo().search([('code', 'in', HCM_RULES)])
        self.assertEqual(sorted(rules.mapped('code')), sorted(HCM_RULES))
        self.assertEqual(set(rules.mapped('state')), {'active'})

    def test_contract_reaches_hr_only_until_decided(self):
        self.staff.contract_date_end = fields.Date.today() + timedelta(days=5)
        people = self.rows('hcm_contract_expiring', self.staff).user_id
        self.assertIn(self.hr_user, people)
        self.assertFalse(people & (self.staff_user | self.boss_user | self.finance))

    def test_own_attendance_nudge(self):
        issue = self.env['hcm.attendance.issue'].sudo().create({'key': 'uji:1', 'employee_id': self.staff.id, 'company_id': self.company.id, 'date': fields.Date.today() - timedelta(days=2), 'kind': 'open', 'note': 'Masuk 08.00'})
        self.assertEqual(self.rows('hcm_attendance_anomaly_nudge', issue).user_id, self.staff_user)

    def test_overdue_asset_reminds_the_holder(self):
        gear = self.env['maintenance.equipment'].create({'name': 'Laptop Uji'})
        handover = self.env['hcm.asset.handover'].create({'equipment_id': gear.id, 'employee_id': self.staff.id, 'date_out': date(2024, 1, 5), 'date_due': fields.Date.today() - timedelta(days=1)})
        self.assertEqual(self.rows('hcm_asset_return_overdue', handover).user_id, self.staff_user)

    def test_substitute_receives_what_the_boss_would(self):
        self.env['clickerp.approval.delegation'].create({'user_id': self.boss_user.id, 'substitute_id': self.other_user.id, 'date_from': fields.Date.today() - timedelta(days=1), 'date_to': fields.Date.today() + timedelta(days=1), 'reason': 'Cuti'})
        self.assertIn(self.other_user, self.env['clickerp.insight.engine'].sudo()._stand_ins(self.boss_user))


@tagged(*TAGS)
class TestHcmSaleControl(HcmCase):

    def test_order_gate_uses_the_substitute(self):
        """Pengganti berlaku di mesin persetujuan yang sama dengan yang dipakai penjualan."""
        category = self.env['clickerp.approval.category'].create({'name': 'Kendali Uji', 'approver_ids': [(0, 0, {'user_id': self.boss_user.id, 'required': True})]})
        partner = self.env['res.partner'].create({'name': 'Pelanggan Uji'})
        order = self.env['sale.order'].create({'partner_id': partner.id})
        self.env['clickerp.approval.delegation'].create({'user_id': self.boss_user.id, 'substitute_id': self.other_user.id, 'date_from': fields.Date.today() - timedelta(days=1), 'date_to': fields.Date.today() + timedelta(days=1), 'reason': 'Cuti'})
        request = self.env['clickerp.approval.request'].create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.staff_user.id, 'res_model': 'sale.order', 'res_id': order.id})
        request.with_user(self.staff_user).action_confirm()
        self.assertEqual(request.sudo().approver_ids.user_id, self.other_user)
