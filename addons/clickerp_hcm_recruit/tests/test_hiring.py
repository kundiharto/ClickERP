from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestHiring(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.recruiter = new_test_user(cls.env, 'perekrut_uji', groups='hr_recruitment.group_hr_recruitment_user,hr.group_hr_user')
        cls.interviewer = new_test_user(cls.env, 'pewawancara_uji', groups='hr_recruitment.group_hr_recruitment_interviewer')
        cls.applied, cls.interview, cls.offer, cls.hired = (ref(f'hr_recruitment.stage_job{n}') for n in (0, 2, 4, 5))
        for stage, kind in ((cls.applied, 'applied'), (cls.interview, 'interview'), (cls.offer, 'offering'), (cls.hired, 'hired')):
            stage.write({'hcm_kind': kind, 'template_id': False})
        cls.head = cls.boss
        cls.dept = cls.env['hr.department'].create({'name': 'Teknik Uji', 'company_id': cls.company.id, 'manager_id': cls.head.id})
        cls.job = cls.env['hr.job'].create({'name': 'Teknisi Uji', 'company_id': cls.company.id, 'department_id': cls.dept.id, 'no_of_recruitment': 2,
                                            'hcm_criterion_ids': [(0, 0, {'name': 'Membaca gambar', 'weight': 3}), (0, 0, {'name': 'Komunikasi', 'weight': 1})]})
        cls.applicant = cls.env['hr.applicant'].create({'partner_name': 'Pelamar Uji', 'job_id': cls.job.id, 'company_id': cls.company.id, 'department_id': cls.dept.id, 'email_from': 'pelamar@contoh.test',
                                                        'stage_id': cls.applied.id, 'interviewer_ids': [(6, 0, cls.interviewer.ids)]})
        cls.policy.recruit_min_cards = 1

    def _card(self, user, ratings=('4', '2'), send=True):
        action = self.applicant.with_user(user).action_hcm_score()
        card = self.env['hcm.interview.scorecard'].with_user(user).browse(action['res_id'])
        for line, rating in zip(card.line_ids, ratings):
            line.rating = rating
        card.recommendation = 'yes'
        if send:
            card.action_submit()
        return card

    def _ready(self):
        self.applicant.stage_id = self.interview
        self._card(self.interviewer)
        self.applicant.stage_id = self.offer
        self.applicant.write({'salary_proposed': 6000000, 'hcm_start_date': fields.Date.today() + timedelta(days=14), 'hcm_offer_answer': 'accepted'})

    def test_order(self):
        self.assertEqual(self.applicant.hcm_state, 'applied')
        with self.assertRaises(UserError):                      # belum ada wawancara
            self.applicant.stage_id = self.offer
        with self.assertRaises(UserError):                      # tidak bisa digeser langsung ke Diterima
            self.applicant.stage_id = self.hired
        with self.assertRaises(UserError):
            self.env['hr.applicant'].create({'partner_name': 'Pintas Uji', 'job_id': self.job.id, 'stage_id': self.hired.id})

    def test_scorecard(self):
        self.applicant.stage_id = self.interview
        card = self._card(self.interviewer)
        self.assertEqual((card.line_ids.mapped('name'), card.score), (['Membaca gambar', 'Komunikasi'], 70))         # (80×3 + 40×1) / 4
        self.assertEqual(self.applicant.hcm_score, 70)
        with self.assertRaises(UserError):
            card.line_ids[0].rating = '5'
        self.assertEqual(self.applicant.with_user(self.interviewer).action_hcm_score()['res_id'], card.id)

    def test_incomplete_card(self):
        self.applicant.stage_id = self.interview
        card = self._card(self.interviewer, ratings=('4',), send=False)
        with self.assertRaises(UserError):
            card.action_submit()
        with self.assertRaises(UserError):
            card.line_ids[0].weight = 90
        with self.assertRaises(AccessError):                    # draf tidak terlihat perekrut
            card.with_user(self.recruiter).read(['score'])

    def test_low_score_never_rejects(self):
        self.applicant.stage_id = self.interview
        self._card(self.interviewer, ratings=('1', '1'))
        self.assertEqual((self.applicant.hcm_state, self.applicant.active), ('interview', True))

    def test_hire_once(self):
        self._ready()
        before = self.job.no_of_recruitment
        mine = self.applicant.with_user(self.recruiter)
        action = mine.create_employee_from_applicant()
        employee = self.applicant.employee_id
        onboarding = self.env['hcm.onboarding'].search([('employee_id', '=', employee.id)])
        self.assertEqual((action['res_model'], action['res_id'], len(onboarding)), ('hcm.onboarding', onboarding.id, 1))
        self.assertEqual((employee.job_id, employee.department_id, employee.sudo().version_id.wage), (self.job, self.dept, 6000000))
        self.assertEqual(employee.contract_date_start, self.applicant.hcm_start_date)
        self.assertEqual(employee.hcm_state, 'candidate')        # belum mulai, jadi belum ikut penggajian bulan ini
        self.assertEqual(employee.parent_id, self.head)
        self.assertFalse(employee.user_id)                       # belum punya akses
        self.assertEqual(onboarding.date_start, self.applicant.hcm_start_date)
        self.assertEqual((self.applicant.hcm_state, self.job.no_of_recruitment), ('hired', before - 1))
        mine.create_employee_from_applicant()
        self.assertEqual(self.env['hr.employee'].search_count([('applicant_ids', 'in', self.applicant.ids)]), 1)
        self.assertEqual(self.job.no_of_recruitment, before - 1)
        with self.assertRaises(UserError):
            self.applicant.stage_id = self.interview

    def test_hire_after_the_first_day_keeps_the_agreed_date(self):
        self._ready()
        self.applicant.hcm_start_date = fields.Date.today() - timedelta(days=5)
        self.applicant.with_user(self.recruiter).create_employee_from_applicant()
        employee = self.applicant.employee_id
        self.assertEqual(employee.contract_date_start, self.applicant.hcm_start_date)
        self.assertEqual(employee.version_id.date_start, self.applicant.hcm_start_date, 'hari kerjanya terbayar sejak hari pertama')

    def test_contract_date_can_stay_empty(self):
        self.policy.hire_contract = False
        self._ready()
        self.applicant.with_user(self.recruiter).create_employee_from_applicant()
        self.assertFalse(self.applicant.employee_id.contract_date_start)

    def test_hire_needs_an_answer(self):
        self._ready()
        self.applicant.hcm_offer_answer = 'waiting'
        self.assertIn('jawaban', self.applicant.hcm_missing)
        with self.assertRaises(UserError):
            self.applicant.with_user(self.recruiter).create_employee_from_applicant()
        self.assertFalse(self.applicant.employee_id)
        self.assertEqual(self.applicant.stage_id, self.offer)

    def test_interviewer_cannot_hire(self):
        self._ready()
        with self.assertRaises(AccessError):
            self.applicant.with_user(self.interviewer).create_employee_from_applicant()

    def test_withdrawn_is_not_rejected(self):
        gone, no = self.env['hr.applicant.refuse.reason'].create([{'name': 'Mundur Uji', 'hcm_withdrawn': True}, {'name': 'Tidak cocok Uji'}])
        self.applicant.refuse_reason_id = gone
        self.assertEqual(self.applicant.hcm_state, 'withdrawn')
        self.applicant.refuse_reason_id = no
        self.assertEqual(self.applicant.hcm_state, 'rejected')
        with self.assertRaises(UserError):
            self.applicant.stage_id = self.interview

    def test_default_criteria(self):
        self.job.hcm_criterion_ids.unlink()
        self.applicant.stage_id = self.interview
        self.assertEqual(len(self._card(self.interviewer, ratings=('3', '3', '3', '3')).line_ids), 4)
