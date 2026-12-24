from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.tests import tagged

from .common import PerformanceCase, at


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestScorecard(PerformanceCase):

    def version(self, **vals):
        profile = self.env['clickerp.kpi.profile'].create({'name': 'Profil Uji'})
        version = internal(self.env['clickerp.kpi.profile.version']).create({'profile_id': profile.id, 'state': 'active', 'date_from': '2020-01-01', **vals})
        self.env['clickerp.kpi.assignment'].create({'profile_id': profile.id, 'department_id': self.dept.id, 'company_id': self.company.id, 'date_from': '2020-01-01'})
        return version

    def test_01_scores_from_real_work(self):
        self.version()
        for day in (1, 2, 3, 4):
            self.finished(day)
        late = self.document()
        self.step(late, 'active', at(8, 8))
        self.step(late, 'done', at(10, 12))     # 20 jam, target 16
        period = self.period()
        self.aggregate(period)
        card = self.card(period)
        self.assertEqual((card.sample, card.done_count, card.late_count), (5, 5, 1))
        self.assertAlmostEqual(card.speed, 80)
        capacity = 20 * 8 * 3600
        self.assertEqual((card.capacity_seconds, card.output_seconds), (capacity, 5 * 2 * 3600))
        self.assertAlmostEqual(card.throughput, 100 * 10 / (160 * .7), 4)
        self.assertAlmostEqual(card.quality, 100)
        self.assertAlmostEqual(card.composite, 80 * .4 + card.throughput * .3 + 100 * .3, 3)
        self.assertEqual((card.median_seconds, card.p90_seconds), (3600, round(3600 + .6 * 19 * 3600)))
        self.assertEqual(card.primary_classification, 'healthy')

    def test_02_small_sample_and_missing_data(self):
        self.version()
        self.finished()
        period = self.period()
        self.aggregate(period)
        card, empty = self.card(period), self.card(period, self.mate_employee)
        self.assertFalse(card.has_composite)
        self.assertFalse(card.has_percentiles)
        self.assertTrue(card.has_speed)
        self.assertEqual(card.primary_classification, 'insufficient_sample')
        self.assertFalse(empty.has_speed or empty.has_throughput or empty.has_quality or empty.has_composite)
        self.assertEqual(empty.raw['components'], {'speed': None, 'throughput': None, 'quality': None}, 'Kosong bukan nol')

    def test_02b_small_sample_is_not_offered_for_coaching(self):
        record = self.document()
        self.step(record, 'active', at(1, 8))
        self.step(record, 'done', at(9, 8))
        period = self.period()
        self.aggregate(period)
        card = self.card(period)
        self.assertEqual((card.primary_classification, card.speed), ('insufficient_sample', 0))
        page = self.env['clickerp.work.dashboard'].with_user(self.boss).get_page('team', {'period_id': period.id})
        self.assertNotIn('Perlu pendampingan', [s.get('title') for s in page['sections']])

    def test_02c_activity_stage_is_readable(self):
        activity = self.env['mail.activity'].create({'res_model_id': self.env['ir.model']._get_id('res.partner'), 'res_id': self.document().id, 'user_id': self.staff.id, 'summary': 'Uji'})
        stage = self.env['clickerp.work.dashboard']._stage(self.step(activity, 'active', at(1, 8)), 'open')
        self.assertEqual(stage, 'Terbuka')

    def test_03_cancelled_and_reopened(self):
        self.version()
        record = self.document()
        self.step(record, 'active', at(1, 8))
        self.step(record, 'cancelled', at(1, 9))
        done = self.finished(2)
        record = self.env['res.partner'].browse(done.res_id)
        self.step(record, 'active', at(3, 8))
        self.step(record, 'done', at(3, 9))
        period = self.period()
        self.aggregate(period)
        card = self.card(period)
        self.assertEqual((card.sample, card.output_seconds), (1, 7200), 'Batal tidak dihitung, dibuka lagi tidak menggandakan')
        line = next(l for l in card.raw['quality_lines'] if l['code'] == 'reopen_rate')
        self.assertEqual((line['rate'], line['score']), (1, 0))

    def test_04_open_overdue_counts_against_speed(self):
        self.version()
        self.finished(1)
        self.step(self.document(), 'active', at(1, 8))
        period = self.period()
        self.aggregate(period, at(10, 8))
        self.assertAlmostEqual(self.card(period).speed, 50)
        self.assertEqual(self.card(period).done_count, 1)

    def test_05_external_wait_is_not_blamed(self):
        self.version(min_sample=1)
        record = self.document()
        self.step(record, 'active', at(1, 8))
        self.step(record, 'external', at(1, 9))
        self.step(record, 'active', at(4, 8))
        instance = self.step(record, 'done', at(4, 9))
        self.assertEqual((instance.breached, instance.process_late, instance.delay_cause), (False, True, 'external'))
        period = self.period()
        self.aggregate(period)
        card = self.card(period)
        self.assertAlmostEqual(card.speed, 100)
        self.assertEqual(card.primary_classification, 'process_wait')
        self.assertGreater(card.external_ratio, .9)
        self.assertEqual(card.approval_ratio, 0)

    def test_06_complexity(self):
        self.env['clickerp.work.complexity'].create({'name': 'Rumit', 'process_id': self.process.id, 'domain': "[('name', '=like', 'Rumit%')]", 'weight': 3, 'target_factor': 2})
        plain = self.step(self.document(), 'active', at(1, 8))
        hard = self.step(self.document('Rumit sekali'), 'active', at(1, 8))
        self.assertEqual((hard.effort_seconds, hard.target_seconds), (plain.effort_seconds * 3, plain.target_seconds * 2))
        data = self.env['clickerp.work.capacity.service']._pressure(self.staff_employee, at(1, 8))
        self.assertEqual(data['load'], plain.effort_seconds * 4)
        self.assertAlmostEqual(data['wpi'], 8 / 40)

    def test_07_department_and_company(self):
        self.version()
        self.finished(1)
        self.finished(2, owner=self.mate)
        self.finished(3, owner=self.stranger)
        period = self.period()
        self.aggregate(period)
        Snapshot = self.env['clickerp.kpi.snapshot']
        department = Snapshot.search([('period_id', '=', period.id), ('scope', '=', 'department'), ('department_id', '=', self.dept.id)])
        company = Snapshot.search([('period_id', '=', period.id), ('scope', '=', 'company')])
        self.assertEqual((department.sample, company.sample), (2, 3))
        process = self.env['clickerp.process.snapshot'].search([('period_id', '=', period.id), ('department_id', '=', self.dept.id)])
        self.assertEqual((process.done_count, process.active_seconds), (2, 7200))
        self.aggregate(period)
        self.assertEqual(Snapshot.search_count([('period_id', '=', period.id), ('scope', '=', 'company')]), 1, 'Hitung ulang tidak menggandakan')

    def test_08_approver_statistics(self):
        for hour in (1, 2):
            record = self.document()
            self.step(record, 'active', at(hour, 8), self.boss, process='approval')
            self.step(record, 'done', at(hour, 8 + hour), self.boss, process='approval')
        self.step(self.document(), 'active', at(3, 8), self.boss, process='approval')
        period = self.period()
        self.aggregate(period, at(3, 9))
        row = self.env['clickerp.approval.snapshot'].search([('period_id', '=', period.id), ('user_id', '=', self.boss.id)])
        self.assertEqual((row.decided_count, row.pending_count, row.has_percentiles), (2, 1, False))

    def test_09_all_pages_render(self):
        self.version()
        self.finished()
        late = self.step(self.document(), 'active', at(1, 8))
        period = self.period()
        self.aggregate(period, at(10, 8))
        with self.clock(at(10, 8)):
            Dashboard = self.env['clickerp.work.dashboard'].with_user(self.director)
            for page in Dashboard._pages():
                params = {'period_id': period.id, 'employee_id': self.staff_employee.id, 'instance_id': late.id}
                with self.subTest(page=page):
                    data = Dashboard.get_page(page, params)
                    self.assertTrue(data['title'] and data['sections'])
            empty = Dashboard.with_user(self.staff).get_page('my', {'period_id': period.id})
        self.assertIn('Kecepatan', str(empty['sections']))
