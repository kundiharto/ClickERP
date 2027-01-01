from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase
from odoo.addons.clickerp_hcm_growth.models.policy import LOAD
from odoo.addons.clickerp_pi_core.models.util import internal

MONDAY = date(2031, 3, 10)          # yang dihitung: 3 sampai 9 Maret 2031


@tagged('post_install', '-at_install')
class TestWorkload(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Signal = cls.env['hcm.workload.signal']
        cls.weights = {code: weight for code, weight, _label in LOAD}
        cls.team = cls.env['hr.department'].create({'name': 'Tim Uji', 'company_id': cls.company.id})
        (cls.staff | cls.boss).department_id = cls.team
        cls.job = cls.env['hr.job'].create({'name': 'Staf Uji', 'company_id': cls.company.id, 'no_of_recruitment': 1})
        cls.policy.write({'manpower_group_ids': [(6, 0, cls.env.ref('hr.group_hr_manager').ids)]})
        cls.boss_user.group_ids += cls.env.ref('clickerp_performance.group_kpi_team')

    def _load(self, employee, wpi, load=36000, active=10, overdue=0):
        return internal(self.env['clickerp.workload.snapshot'].sudo()).create({
            'date': date(2031, 3, 5), 'employee_id': employee.id, 'company_id': self.company.id, 'department_id': employee.department_id.id, 'load_seconds': load, 'capacity_seconds': 28800, 'wpi': wpi, 'wpi_status': 'ok',
            'active_count': active, 'overdue_count': overdue})

    def _signal(self, employee):
        return self.Signal.search([('employee_id', '=', employee.id), ('is_latest', '=', True)])

    def test_index(self):
        full = dict.fromkeys(self.weights, 50)
        self.assertEqual(self.Signal._index(full, self.weights), (50, 100))
        self.assertEqual(self.Signal._index({**full, 'wpi': 100}, self.weights)[0], 70)
        score, known = self.Signal._index({'wpi': 80, 'overtime': 20, 'late': None}, self.weights)        # yang tidak ada bukan nol
        self.assertEqual((round(score, 6), known), (60, 60))
        self.assertIsNone(self.Signal._index({'overtime': 100, 'late': 100}, self.weights)[0])            # kurang dari separuh bobot

    def test_levels(self):
        level = lambda score: self.Signal._level(score, self.policy)
        self.assertEqual([level(s) for s in (None, 0, 39.9, 40, 60, 80)], ['incomplete', 'normal', 'normal', 'watch', 'high', 'critical'])

    def test_measure(self):
        self._load(self.staff, 1.6, load=60000, overdue=9)
        self._load(self.boss, 0.4, load=10000)
        self.Signal._measure(self.company, MONDAY)
        heavy, light = self._signal(self.staff), self._signal(self.boss)
        self.assertEqual((heavy.date_from, heavy.date_to), (date(2031, 3, 3), date(2031, 3, 9)))
        self.assertGreater(heavy.score, light.score)
        self.assertIn('kapasitas', heavy.main_driver)
        self.assertEqual(light.overload_level, 'normal')
        self.assertTrue(any(d['value'] is None for d in heavy.drivers_json))       # tanpa hak cuti: tidak tersedia, bukan nol
        heavy.with_user(self.hr_user).action_done()
        self.Signal._measure(self.company, MONDAY)
        self.assertEqual(self.Signal.search_count([('employee_id', '=', self.staff.id)]), 1)
        self.assertEqual(heavy.handled_by_id, self.hr_user)

    def test_without_work_data(self):
        self.Signal._measure(self.company, MONDAY)
        self.assertEqual(self._signal(self.staff).overload_level, 'incomplete')

    def test_who_sees(self):
        self._load(self.staff, 1.6)
        self.Signal._measure(self.company, MONDAY)
        signal = self._signal(self.staff)
        self.assertTrue(signal.with_user(self.boss_user).score)
        for user in (self.staff_user, self.other_user):
            with self.assertRaises(AccessError):
                signal.with_user(user).read(['score'])

    def test_weights_must_be_100(self):
        with self.assertRaises(ValidationError):
            self.policy.load_wpi = 50

    def _request(self):
        return self.env['hcm.manpower.request'].with_user(self.boss_user).create({'job_id': self.job.id, 'department_id': self.team.id, 'count': 2, 'reason': 'Pengiriman menumpuk'})

    def test_manpower(self):
        self._load(self.staff, 1.6)
        self.Signal._measure(self.company, MONDAY)
        request = self._request()
        request.action_submit()
        self.assertIn('Kekurangan kapasitas', request.snapshot_text)
        self.assertIn('belum diisi', request.snapshot_text)                         # biaya tidak ditebak
        with self.assertRaises(UserError):
            request.action_approve()                                                # pengajunya sendiri
        with self.assertRaises(UserError):
            request.count = 5
        request.with_user(self.hr_manager).action_approve()
        self.assertEqual((request.state, self.job.no_of_recruitment), ('approved', 3))
        with self.assertRaises(UserError):
            request.with_user(self.hr_manager).action_approve()
        self.assertEqual(self.job.no_of_recruitment, 3)

    def test_manpower_with_fewer_people(self):
        request = self._request()
        request.action_submit()
        before, decider = self.job.no_of_recruitment, self.hr_manager
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(decider).count = 3
        with self.assertRaises(UserError), self.cr.savepoint():
            request.count = 1
        request.with_user(decider).write({'count': 1, 'budget': 5_000_000})
        request.with_user(decider).action_approve()
        self.assertEqual((request.state, self.job.no_of_recruitment), ('approved', before + 1))
        rows = self.env['clickerp.approval.change'].search([('res_model', '=', request._name), ('res_id', '=', request.id)])
        self.assertEqual({row.label: row.move for row in rows}, {'Jumlah Orang': 'down', 'Biaya Sebulan per Orang': 'other'})

    def test_manpower_rejected(self):
        request = self._request()
        request.action_submit()
        with self.assertRaises(UserError):
            request.with_user(self.hr_manager).action_reject()
        request.with_user(self.hr_manager).reject_reason = 'Bagi pekerjaannya dulu'
        request.with_user(self.hr_manager).action_reject()
        self.assertEqual((request.state, self.job.no_of_recruitment), ('rejected', 1))
        with self.assertRaises(AccessError):
            request.with_user(self.other_user).read(['reason'])

    def test_my_space(self):
        section = self.env['hcm.my.space'].with_user(self.staff_user)._section_growth(self.staff.with_user(self.staff_user))
        self.assertEqual(section['title'], 'Perkembangan')
