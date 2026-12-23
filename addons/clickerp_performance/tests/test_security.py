from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import PerformanceCase, at


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestSecurity(PerformanceCase):


    def setUp(self):
        super().setUp()
        self.mine, self.theirs = self.finished(1), self.finished(1, owner=self.stranger)
        self.kpi = self.period()
        self.aggregate(self.kpi)

    def visible(self, model, user):
        return self.env[model].with_user(user).with_context(allowed_company_ids=user.company_id.ids).search([])

    def test_01_self(self):
        cards = self.visible('clickerp.kpi.snapshot', self.staff)
        self.assertEqual(cards.mapped('user_id'), self.staff)
        self.assertEqual(self.visible('clickerp.sla.instance', self.staff), self.mine)
        self.assertEqual(self.visible('clickerp.sla.event', self.staff).instance_id, self.mine)
        self.assertEqual(self.visible('clickerp.sla.interval', self.staff).instance_id, self.mine)
        with self.assertRaises(AccessError):
            self.theirs.with_user(self.staff).read(['active_seconds'])

    def test_02_team(self):
        self.assertTrue(self.boss.has_group('clickerp_performance.group_kpi_team'), 'Atasan mendapat izinnya otomatis')
        self.assertFalse(self.staff.has_group('clickerp_performance.group_kpi_team'))
        self.assertEqual(self.boss.work_team_user_ids, self.staff | self.mate)
        users = self.visible('clickerp.kpi.snapshot', self.boss).user_id
        self.assertEqual(users, self.staff | self.mate | self.boss)
        with self.assertRaises(AccessError):
            self.theirs.with_user(self.boss).read(['active_seconds'])

    def test_03_indirect_team_and_loss_of_right(self):
        junior, _employee = self.make_user('Junior Uji', self.dept, self.staff_employee)
        self.assertIn(junior, self.boss.work_team_user_ids)
        self.assertTrue(self.staff.has_group('clickerp_performance.group_kpi_team'))
        _employee.parent_id = self.boss_employee
        self.assertFalse(self.staff.has_group('clickerp_performance.group_kpi_team'))

    def test_04_pages_reject_foreign_ids(self):
        Dashboard = self.env['clickerp.work.dashboard']
        for user, page, params in ((self.staff, 'team', {}), (self.staff, 'overview', {}), (self.boss, 'overview', {}), (self.boss, 'departments', {}), (self.boss, 'processes', {}), (self.boss, 'trends', {}),
                                   (self.staff, 'member', {'employee_id': self.stranger_employee.id}), (self.boss, 'member', {'employee_id': self.stranger_employee.id}),
                                   (self.staff, 'sla', {'instance_id': self.theirs.id}), (self.boss, 'sla', {'instance_id': self.theirs.id})):
            with self.subTest(user=user.name, page=page), self.assertRaises(AccessError):
                Dashboard.with_user(user).get_page(page, {'period_id': self.kpi.id, **params})
        text = str(Dashboard.with_user(self.boss).get_page('team', {'period_id': self.kpi.id})) + str(Dashboard.with_user(self.boss).get_page('radar', {'period_id': self.kpi.id}))
        self.assertIn(self.staff.name, text)
        self.assertNotIn(self.stranger.name, text)

    def test_05_other_company(self):
        company = self.env['res.company'].create({'name': 'PT Lain Uji', 'resource_calendar_id': self.calendar.id})
        outsider, _employee = self.make_user('Direktur Lain Uji', groups=('org', 'policies'), company=company)
        self.assertFalse(self.visible('clickerp.kpi.snapshot', outsider).filtered(lambda s: s.company_id == self.company))
        self.assertFalse(self.visible('clickerp.sla.instance', outsider).filtered(lambda s: s.company_id == self.company))
        with self.assertRaises(AccessError):
            self.env['clickerp.work.dashboard'].with_user(outsider).with_context(allowed_company_ids=company.ids).get_page('overview', {'period_id': self.kpi.id})

    def test_06_foreign_adjustment(self):
        Adjustment = self.env['clickerp.work.adjustment']
        for user, instance in ((self.staff, self.theirs), (self.boss, self.theirs)):
            with self.assertRaises(AccessError):
                Adjustment.with_user(user).create({'instance_id': instance.id, 'kind': 'note', 'reason': 'Uji'})
        forged = Adjustment.with_user(self.staff).create({'instance_id': self.mine.id, 'kind': 'note', 'reason': 'Uji', 'state': 'approved', 'requester_id': self.boss.id})
        self.assertEqual((forged.state, forged.requester_id), ('submitted', self.staff))

    def test_07_sensitive_writes(self):
        for model, vals in (('clickerp.sla.policy', {'process_id': self.process.id}), ('clickerp.kpi.profile', {'name': 'X'}), ('clickerp.work.complexity', {'name': 'X', 'process_id': self.process.id})):
            for user in (self.staff, self.boss):
                with self.subTest(model=model), self.assertRaises(AccessError):
                    self.env[model].with_user(user).create(vals)
        with self.assertRaises(AccessError):
            self.env['clickerp.kpi.target'].with_user(self.boss).create({'metric': 'speed', 'value': 50, 'employee_id': self.stranger_employee.id})
        with self.assertRaises(AccessError):
            self.env['clickerp.sla.event'].with_user(self.director).create({'instance_id': self.mine.id, 'kind': 'complete', 'occurred_at': at(1, 8), 'idempotency_key': 'palsu'})
