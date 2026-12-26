from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase
from odoo.addons.clickerp_pi_core.models.util import internal


@tagged('post_install', '-at_install')
class TestReview(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.policy.write({'calibrate_group_ids': [(6, 0, cls.env.ref('hr.group_hr_manager').ids)]})
        cls.hr_manager.group_ids += cls.env.ref('clickerp_appraisals.group_appraisal_manager')
        cls.period = cls.env['clickerp.kpi.period'].create({'name': 'Uji', 'company_id': cls.company.id, 'date_from': date(2031, 1, 1), 'date_to': date(2031, 1, 31)})

    def _template(self, *rows):
        return self.env['hr.appraisal.template'].create({'name': 'Berbobot Uji', 'hcm_indicator_ids': [(0, 0, {'name': n, 'source': s, 'weight': w, **more}) for n, s, w, more in rows]})

    def _review(self, template, confirm=True):
        review = self.env['hr.appraisal'].create({'employee_id': self.staff.id, 'manager_ids': [(6, 0, self.boss.ids)], 'template_id': template.id, 'date_close': date(2031, 2, 10),
                                                  'hcm_from': date(2031, 1, 1), 'hcm_to': date(2031, 1, 31)})
        if confirm:
            review.action_confirm()
        return review

    def _snapshot(self, **vals):
        return internal(self.env['clickerp.kpi.snapshot'].sudo()).create({'period_id': self.period.id, 'company_id': self.company.id, 'date_from': date(2031, 1, 1), 'scope': 'employee', 'employee_id': self.staff.id,
                                                                'user_id': self.staff_user.id, 'sample': 20, 'has_speed': True, 'speed': 80, **vals})

    def test_weights_must_be_100(self):
        with self.assertRaises(ValidationError):
            self._template(('A', 'behavior', 60, {}), ('B', 'kpi_speed', 30, {}))

    def test_weighted_score(self):
        self._snapshot()
        review = self._review(self._template(('Kecepatan', 'kpi_speed', 60, {}), ('Kerja Sama', 'behavior', 40, {})))
        speed, team = review.hcm_line_ids
        self.assertEqual((speed.status, speed.result, team.status), ('available', 80, 'incomplete'))
        self.assertEqual((review.hcm_status, review.hcm_score, review.hcm_missing), ('insufficient', 0, 'Kerja Sama'))
        team.with_user(self.boss_user).write({'rating': '3', 'note': 'Membantu rekan saat stok opname'})
        self.assertEqual((review.hcm_status, review.hcm_score), ('complete', 72))        # 80×60% + 60×40%
        self.assertEqual((speed.contribution, team.contribution), (48, 24))

    def test_missing_data_is_not_zero(self):
        review = self._review(self._template(('Kecepatan', 'kpi_speed', 50, {}), ('Mutu', 'kpi_quality', 50, {'mandatory': False})))
        self.assertEqual(set(review.hcm_line_ids.mapped('status')), {'unavailable'})
        self.assertEqual(review.hcm_status, 'insufficient')
        self._snapshot()                                                                  # mutu tetap tidak ada, dan tidak wajib
        review.action_hcm_refresh()
        self.assertEqual((review.hcm_status, review.hcm_score), ('complete', 80))

    def test_small_sample(self):
        self._snapshot(sample=2)
        review = self._review(self._template(('Kecepatan', 'kpi_speed', 100, {'min_sample': 5})))
        self.assertEqual((review.hcm_line_ids.status, review.hcm_status), ('insufficient_sample', 'insufficient'))

    def test_waiting_is_shown_apart(self):
        self._snapshot(elapsed_seconds=1000, waiting_ratio=0.7, approval_ratio=0.4, external_ratio=0.2)
        review = self._review(self._template(('Kecepatan', 'kpi_speed', 100, {})))
        self.assertIn('dikerjakan sendiri 30%', review.hcm_line_ids.evidence)
        self.assertIn('menunggu persetujuan 40%', review.hcm_line_ids.evidence)
        self.assertEqual(review.hcm_score, 80)

    def test_who_fills_what(self):
        review = self._review(self._template(('Kerja Sama', 'behavior', 100, {})))
        line = review.hcm_line_ids
        line.with_user(self.staff_user).self_rating = '5'
        for user, vals in ((self.staff_user, {'rating': '5'}), (self.boss_user, {'self_rating': '1'}), (self.boss_user, {'weight': 5})):
            with self.assertRaises(UserError):
                line.with_user(user).write(vals)
        with self.assertRaises(AccessError):
            line.with_user(self.other_user).read(['name'])
        with self.assertRaises(UserError):
            review.with_user(self.boss_user).write({'hcm_final': 99})

    def test_hidden_until_shared(self):
        review = self._review(self._template(('Kerja Sama', 'behavior', 100, {})))
        review.hcm_line_ids.with_user(self.boss_user).rating = '4'
        mine = review.with_user(self.staff_user)
        self.assertFalse(mine.read(['hcm_final'])[0]['hcm_final'])
        self.assertFalse(mine.hcm_line_ids.read(['rating', 'result'])[0]['rating'])
        review.with_user(self.boss_user).manager_feedback_published = True
        self.assertEqual(mine.read(['hcm_final'])[0]['hcm_final'], 80)

    def test_calibration(self):
        review = self._review(self._template(('Kerja Sama', 'behavior', 100, {})))
        self.assertFalse(review.with_user(self.hr_manager).hcm_can_calibrate)             # datanya belum lengkap
        review.hcm_line_ids.with_user(self.boss_user).rating = '5'
        Wizard = self.env['hcm.review.calibrate']
        with self.assertRaises(UserError):
            Wizard.with_user(self.boss_user).create({'appraisal_id': review.id, 'score': 70, 'reason': 'x'}).action_apply()
        Wizard.with_user(self.hr_manager).create({'appraisal_id': review.id, 'score': 85, 'reason': 'Penilainya longgar'}).action_apply()
        self.assertEqual((review.hcm_score, review.hcm_final, review.hcm_calibrated_by_id), (100, 85, self.hr_manager))

    def test_done_is_locked(self):
        review = self._review(self._template(('Kerja Sama', 'behavior', 100, {})))
        line = review.hcm_line_ids
        line.with_user(self.boss_user).rating = '4'
        review.action_done()
        with self.assertRaises(UserError):
            line.with_user(self.boss_user).rating = '1'
        with self.assertRaises(UserError):
            review.with_user(self.boss_user).action_hcm_refresh()
        self.assertEqual(review.hcm_final, 80)

    def test_without_indicators(self):
        review = self._review(self.env['hr.appraisal.template'].create({'name': 'Biasa Uji'}))
        self.assertEqual((review.hcm_status, len(review.hcm_line_ids)), ('none', 0))

    def test_journey(self):
        self.env['hcm.employee.note'].create({'employee_id': self.staff.id, 'name': 'Penjualan terbaik', 'date': date(2025, 3, 1)})
        Event = self.env['hcm.journey.event']
        action = Event.with_user(self.staff_user)._open_for(self.staff.with_user(self.staff_user))
        found = Event.with_user(self.staff_user).search(action['domain'])
        self.assertIn('join', found.mapped('kind'))
        self.assertIn('Penjualan terbaik', found.mapped('name'))
        self.assertTrue(Event.with_user(self.boss_user)._open_for(self.staff))
        with self.assertRaises(AccessError):
            Event.with_user(self.other_user)._open_for(self.staff)

    def test_journey_hides_salary(self):
        self.staff.version_id.wage = 5000000
        self.staff.create_version({'date_version': date(2025, 1, 1), 'wage': 6000000})
        kinds = lambda user: {row[1] for row in self.env['hcm.journey.event'].with_user(user)._collect(self.staff)}
        self.assertIn('salary', kinds(self.staff_user))
        self.assertNotIn('salary', kinds(self.boss_user))
