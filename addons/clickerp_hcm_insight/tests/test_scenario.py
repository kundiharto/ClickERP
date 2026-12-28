from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestScenario(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.org = cls.env['res.company'].create({'name': 'Perusahaan Simulasi Uji'})
        cls.north, cls.south = cls.env['hr.department'].create([{'name': n, 'company_id': cls.org.id} for n in ('Utara', 'Selatan')])
        cls.job = cls.env['hr.job'].create({'name': 'Teknisi Simulasi', 'company_id': cls.org.id})
        Employee = cls.env['hr.employee'].with_context(hcm_no_onboarding=True)
        cls.team = Employee.create([{'name': f'Orang {n}', 'company_id': cls.org.id, 'department_id': (cls.north if n < 3 else cls.south).id, 'job_id': cls.job.id, 'contract_date_start': date(2024, 1, 1), 'wage': 5000000} for n in range(6)])
        cls.planner, cls.decider = [new_test_user(cls.env, login, groups='hr.group_hr_manager', company_id=cls.org.id, company_ids=[(6, 0, cls.org.ids)]) for login in ('perencana_uji', 'pemutus_uji')]

    def plan(self, *lines, **vals):
        return self.env['hcm.scenario'].with_user(self.planner).with_context(allowed_company_ids=self.org.ids).create({'name': 'Coba', 'company_id': self.org.id, 'line_ids': [(0, 0, line) for line in lines], **vals})

    def test_add_and_replace(self):
        plan = self.plan({'kind': 'add', 'department_id': self.north.id, 'job_id': self.job.id, 'count': 2}, {'kind': 'replace', 'employee_id': self.team[0].id, 'cost': 6000000})
        self.assertEqual((plan.people_delta, plan.cost_delta, plan.data_state), (2, 11000000, 'estimated'))        # 2 × rata-rata 5 juta + selisih 1 juta
        self.assertGreater(plan.hours_delta, 0)

    def test_leave_and_move(self):
        plan = self.plan({'kind': 'leave', 'employee_id': self.team[0].id}, {'kind': 'move', 'employee_id': self.team[1].id, 'target_department_id': self.south.id})
        self.assertEqual((plan.people_delta, plan.cost_delta), (-1, -5000000))
        table = {d['name']: (d['before']['people'], d['after']['people']) for d in plan.sudo()._simulate()['departments']}
        self.assertEqual(table, {'Utara': (3, 1), 'Selatan': (3, 4)})
        self.assertIn('disembunyikan', plan.result_html)            # sisa satu orang: biayanya sama dengan gajinya

    def test_merge(self):
        plan = self.plan({'kind': 'merge', 'department_id': self.north.id, 'target_department_id': self.south.id})
        self.assertEqual((plan.people_delta, plan.cost_delta), (0, 0))
        self.assertEqual({d['name']: d['after']['people'] for d in plan.sudo()._simulate()['departments']}, {'Utara': 0, 'Selatan': 6})

    def test_overtime(self):
        self.env['hr.overtime.request'].sudo().create({'employee_id': self.team[0].id, 'date': fields.Date.today() - timedelta(days=7), 'hour_from': 18, 'hour_to': 21, 'reason': 'Uji'}).write({'state': 'approved'})
        plan = self.plan({'kind': 'overtime', 'department_id': self.north.id, 'percent': 50})
        self.assertAlmostEqual(plan.hours_delta, -0.5, places=1)            # 3 jam dalam 3 bulan = 1 jam sebulan, dikurangi separuh
        self.assertLess(plan.cost_delta, 0)
        self.assertEqual(self.plan({'kind': 'overtime', 'department_id': self.south.id, 'percent': 50}).data_state, 'incomplete')

    def test_skill_risk(self):
        kind = self.env['hr.skill.type'].create({'name': 'Uji Simulasi', 'skill_ids': [(0, 0, {'name': 'Kalibrasi Uji', 'hcm_critical': True, 'hcm_min_people': 1})], 'skill_level_ids': [(0, 0, {'name': 'Mahir', 'level_progress': 100, 'default_level': True})]})
        self.env['hr.employee.skill'].create({'employee_id': self.team[0].id, 'skill_type_id': kind.id, 'skill_id': kind.skill_ids.id, 'skill_level_id': kind.skill_level_ids.id})
        plan = self.plan({'kind': 'leave', 'employee_id': self.team[0].id})
        self.assertIn('di bawah batas aman', plan.result_html)
        trained = self.plan({'kind': 'leave', 'employee_id': self.team[0].id}, {'kind': 'skill', 'skill_id': kind.skill_ids.id, 'count': 1, 'cost': 750000})
        self.assertNotIn('di bawah batas aman', trained.result_html)
        self.assertEqual(trained.once_cost, 750000)

    def test_nothing_real_changes(self):
        facts = lambda: [(e.active, e.department_id, e.job_id, e.sudo().version_id.wage) for e in self.team]  # noqa: E731
        before, count, wanted = facts(), self.env['hr.employee'].search_count([]), self.job.no_of_recruitment
        plan = self.plan({'kind': 'leave', 'employee_id': self.team[0].id}, {'kind': 'add', 'department_id': self.north.id, 'job_id': self.job.id}, {'kind': 'merge', 'department_id': self.north.id, 'target_department_id': self.south.id})
        plan.action_submit()
        plan.with_user(self.decider).action_approve()
        self.assertEqual((facts(), self.env['hr.employee'].search_count([]), self.job.no_of_recruitment), (before, count, wanted))

    def test_approval(self):
        plan = self.plan({'kind': 'add', 'department_id': self.north.id, 'job_id': self.job.id})
        with self.assertRaises(UserError):
            plan.action_manpower()
        plan.action_submit()
        with self.assertRaises(UserError):
            plan.action_approve()               # penyusun tidak memutuskan sendiri
        with self.assertRaises(UserError):
            plan.line_ids = [(5,)]
        frozen = plan.cost_delta
        self.team[0].sudo().version_id.wage = 50000000
        plan.invalidate_recordset()
        self.assertEqual(plan.cost_delta, frozen)
        plan.with_user(self.decider).action_approve()
        plan.action_manpower()
        plan.action_manpower()
        requests = self.env['hcm.manpower.request'].search([('company_id', '=', self.org.id)])
        self.assertEqual((len(requests), requests.state, requests.count), (1, 'draft', 1))

    def test_missing_wage_is_said(self):
        self.team[0].sudo().version_id.wage = 0
        plan = self.plan({'kind': 'move', 'employee_id': self.team[1].id, 'target_department_id': self.south.id})
        self.assertEqual(plan.data_state, 'incomplete')
        self.assertIn('1 orang', plan.missing)

    def test_lines_of_another_company_are_hidden(self):
        """Rincian simulasi menyebut orang dan biayanya, jadi mengikuti perusahaan simulasinya."""
        theirs = self.plan({'kind': 'leave', 'employee_id': self.team[0].id}).line_ids
        ours = self.env['hcm.scenario'].create({'name': 'Milik Kami', 'line_ids': [(0, 0, {'kind': 'add', 'count': 1})]}).line_ids
        Line = self.env['hcm.scenario.line'].with_user(self.hr_manager)
        self.assertEqual(Line.search([('id', 'in', (ours | theirs).ids)]), ours)
        with self.assertRaises(AccessError):
            Line.browse(theirs.id).read(['cost'])
