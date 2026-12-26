from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestSkillTraining(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kind = cls.env.ref('clickerp_hcm_growth.skill_type_work')
        cls.basic, cls.middle, cls.expert = (cls.kind.skill_level_ids.filtered(lambda l: l.level_progress == n) for n in (50, 75, 100))
        cls.skill = cls.env['hr.skill'].create({'name': 'Kalibrasi Uji', 'skill_type_id': cls.kind.id, 'hcm_critical': True, 'hcm_min_people': 2})
        cls.today = fields.Date.context_today(cls.skill)

    def _learn(self, employee, level, **vals):
        return self.env['hr.employee.skill'].create({'employee_id': employee.id, 'skill_type_id': self.kind.id, 'skill_id': self.skill.id, 'skill_level_id': level.id, **vals})

    def _risk(self):
        self.skill.invalidate_recordset()
        return self.skill.hcm_holder_count, self.skill.hcm_risk

    def test_bus_factor(self):
        self.assertEqual(self._risk(), (0, 'none'))
        self._learn(self.staff, self.middle)
        self._learn(self.boss, self.basic)                          # belum sampai menguasai
        self.assertEqual(self._risk(), (1, 'single'))
        self._learn(self.other, self.expert)
        self.assertEqual(self._risk(), (2, 'ok'))
        self.other.active = False                                   # yang keluar tidak dihitung
        self.assertEqual(self._risk(), (1, 'single'))
        self.assertIn(self.skill, self.env['hr.skill'].search([('hcm_risk', 'in', ['single'])]))

    def test_expired_is_not_mastery(self):
        kind = self.env['hr.skill.type'].create({'name': 'Sertifikat Uji', 'is_certification': True, 'skill_ids': [(0, 0, {'name': 'Teknisi Uji', 'hcm_critical': True})],
                                                 'skill_level_ids': [(0, 0, {'name': 'Lulus', 'level_progress': 100})]})
        row = self.env['hr.employee.skill'].create({'employee_id': self.staff.id, 'skill_type_id': kind.id, 'skill_id': kind.skill_ids.id, 'skill_level_id': kind.skill_level_ids.id,
                                                    'valid_from': self.today - timedelta(days=400), 'valid_to': self.today + timedelta(days=20)})
        self.assertEqual((row.hcm_expiry, kind.skill_ids.hcm_holder_count), ('soon', 1))
        Training = self.env['hcm.training']
        Training._suggest(self.company)
        found = Training.search([('key', '=', f'certificate:{row.id}')])
        self.assertEqual((found.state, found.member_ids.employee_id, found.reason), ('suggested', self.staff, 'certificate'))
        Training._suggest(self.company)
        self.assertEqual(Training.search_count([('key', '=', f'certificate:{row.id}')]), 1)
        self.env.cr.execute('UPDATE hr_employee_skill SET valid_to = %s WHERE id = %s', [self.today - timedelta(days=1), row.id])
        self.env.invalidate_all()
        self.assertEqual((row.hcm_expiry, kind.skill_ids.hcm_holder_count), ('expired', 0))

    def test_suggest_once(self):
        Training = self.env['hcm.training']
        Training._suggest(self.company)
        plan = Training.search([('skill_id', '=', self.skill.id)])
        self.assertEqual((len(plan), plan.state), (1, 'suggested'))
        plan.with_user(self.hr_user).action_cancel()
        Training._suggest(self.company)
        self.assertEqual(Training.search_count([('skill_id', '=', self.skill.id)]), 1)

    def test_result_raises_the_level(self):
        self._learn(self.staff, self.basic)
        plan = self.env['hcm.training'].with_user(self.hr_user).create({'name': 'Kelas Uji', 'skill_id': self.skill.id, 'level_id': self.middle.id, 'date_end': self.today,
                                                                        'member_ids': [(0, 0, {'employee_id': self.staff.id}), (0, 0, {'employee_id': self.other.id})]})
        with self.assertRaises(UserError):                          # hasilnya belum diisi
            plan.action_done()
        plan.member_ids[0].state, plan.member_ids[1].state = 'passed', 'failed'
        plan.action_done()
        level = lambda e: max(e.current_employee_skill_ids.filtered(lambda s: s.skill_id == self.skill).mapped('level_progress'), default=0)
        self.assertEqual((plan.state, level(self.staff), level(self.other)), ('done', 75, 0))
        self.assertIn('Kelas Uji', self.staff.resume_line_ids.mapped('name'))

    def test_never_lowers(self):
        self._learn(self.staff, self.expert)
        plan = self.env['hcm.training'].create({'name': 'Dasar Uji', 'skill_id': self.skill.id, 'level_id': self.basic.id, 'member_ids': [(0, 0, {'employee_id': self.staff.id, 'state': 'passed'})]})
        plan.action_done()
        self.assertEqual(max(self.staff.employee_skill_ids.filtered(lambda s: s.skill_id == self.skill).mapped('level_progress')), 100)

    def test_who_sees(self):
        plan = self.env['hcm.training'].create({'name': 'Kelas Uji', 'member_ids': [(0, 0, {'employee_id': self.staff.id})]})
        self.assertEqual(plan.with_user(self.staff_user).name, 'Kelas Uji')
        self.assertEqual(plan.with_user(self.boss_user).name, 'Kelas Uji')
        with self.assertRaises(AccessError):
            plan.with_user(self.other_user).read(['name'])
        with self.assertRaises(AccessError):
            plan.member_ids.with_user(self.staff_user).state = 'passed'
        with self.assertRaises(UserError):
            plan.with_user(self.hr_user).state = 'done'

    def test_self_assessment_is_not_assessed(self):
        mine = self.env['hr.employee.skill'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'skill_type_id': self.kind.id, 'skill_id': self.skill.id, 'skill_level_id': self.basic.id})
        self.assertFalse(mine.hcm_assessed_on)
        row = self._learn(self.other, self.basic)
        self.assertEqual(row.hcm_assessor_id, self.env.user)

    def test_note_privacy(self):
        note = self.env['hcm.employee.note'].with_user(self.hr_user).create({'employee_id': self.staff.id, 'kind': 'warning', 'level': 'talk', 'name': 'Terlambat', 'date': date(2026, 1, 5)})
        self.assertEqual(note.with_user(self.boss_user).name, 'Terlambat')
        for user in (self.other_user, self.staff_user):
            with self.assertRaises(AccessError):
                note.with_user(user).name = 'x'
        with self.assertRaises(AccessError):
            note.with_user(self.other_user).read(['name'])
