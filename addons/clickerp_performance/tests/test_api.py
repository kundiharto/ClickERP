import json
from datetime import datetime, timedelta
from unittest.mock import patch

from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger

from ..controllers import api
from .common import PASSWORD, PerformanceCase


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestApi(PerformanceCase, HttpCase):

    def setUp(self):
        super().setUp()
        self.mine, self.theirs = self.finished(1), self.finished(1, owner=self.stranger)
        self.kpi = self.period()
        self.aggregate(self.kpi)
        self.keys = {}

    def key(self, user):
        if user.id not in self.keys:
            self.keys[user.id] = self.env['res.users.apikeys'].with_user(user).sudo()._generate('rpc', 'Uji', datetime.now() + timedelta(hours=1))
        return self.keys[user.id]

    def call(self, user, path, body=None, method=None, status=200):
        method = method or ('POST' if body is not None else 'GET')
        kw = {'headers': {'Authorization': f'Bearer {self.key(user)}'}}
        if body is not None:
            kw['data'] = json.dumps(body)
            kw['headers']['Content-Type'] = 'application/json'
        self.env.flush_all()
        with mute_logger('odoo.http'):
            response = self.url_open(f'/api/kpi/{path}', method=method, timeout=30, **kw)
        self.assertEqual(response.status_code, status, response.text[:300])
        self.env.invalidate_all()
        return response.json()

    def test_01_self_ignores_parameters(self):
        data = self.call(self.staff, f'self?period_id={self.kpi.id}&user_id={self.stranger.id}&employee_id={self.stranger_employee.id}')
        self.assertEqual(data['data']['scorecard']['employee_id']['id'], self.staff_employee.id)
        self.assertIsNone(data['data']['scorecard']['scores']['composite'], 'Tidak tersedia, bukan nol')

    def test_02_team_and_org(self):
        self.call(self.staff, 'team', status=403)
        members = self.call(self.boss, f'team?period_id={self.kpi.id}')['data']['members']
        self.assertEqual({m['employee_id']['id'] for m in members}, {self.staff_employee.id, self.mate_employee.id})
        self.call(self.boss, 'org/radar', status=403)
        self.call(self.director, f'org/radar?period_id={self.kpi.id}')

    def test_03_idor(self):
        own = self.call(self.staff, f'sla/{self.mine.id}')['data']
        self.assertEqual(own['active_seconds'], 3600)
        self.assertTrue(own['events'] and own['intervals'])
        foreign = self.call(self.staff, f'sla/{self.theirs.id}', status=403)
        self.assertEqual(foreign, self.call(self.staff, 'sla/999999999', status=403), 'Tidak membocorkan keberadaan data')
        self.call(self.staff, f'analytics/member?employee_id={self.stranger_employee.id}', status=403)
        self.call(self.staff, f'analytics/sla?instance_id={self.theirs.id}', status=403)

    def test_04_recompute_and_lock(self):
        body = {'period_id': self.kpi.id}
        self.call(self.staff, 'recompute', body, status=403)
        self.call(self.director, f'periods/{self.kpi.id}/lock', {}, status=409)
        self.call(self.boss, f'periods/{self.kpi.id}/lock', {'confirm': True}, status=403)
        with self.clock(datetime(2027, 3, 2, 8)):
            self.call(self.director, 'recompute', body)
            self.assertEqual(self.call(self.director, f'periods/{self.kpi.id}/lock', {'confirm': True})['data']['state'], 'locked')
            self.call(self.director, 'recompute', body, status=422)

    def test_05_adjustment(self):
        self.call(self.staff, 'adjustments', {'instance_id': self.mine.id, 'kind': 'time', 'excluded_hours': 1}, status=422)
        self.call(self.staff, 'adjustments', {'instance_id': self.mine.id, 'kind': 'note', 'reason': 'x', 'state': 'approved'}, status=422)
        self.call(self.staff, 'adjustments', {'instance_id': self.theirs.id, 'kind': 'note', 'reason': 'x'}, status=403)
        made = self.call(self.staff, 'adjustments', {'instance_id': self.mine.id, 'kind': 'time', 'excluded_hours': .5, 'reason': 'Listrik padam'})['data']
        self.call(self.staff, f'adjustments/{made["id"]}/approve', {}, status=403)
        done = self.call(self.director, f'adjustments/{made["id"]}/approve', {'note': 'Sesuai bukti'})['data']
        self.assertEqual((done['state'], done['after']['adjusted_seconds']), ('approved', 1800))

    def test_06_resources(self):
        self.call(self.staff, 'tidak-ada', status=404)
        self.director.group_ids |= self.env.ref('hr_holidays.group_hr_holidays_employee')
        for name in api.RESOURCES:
            with self.subTest(resource=name):
                self.call(self.director, name)
        self.call(self.staff, 'policies', {'process_id': self.process.id}, status=403)
        manager, _employee = self.make_user('Pengelola Uji', groups=('calendars', 'capacity', 'policies', 'targets', 'reviews'))
        calendar = self.call(manager, 'calendars', {'name': 'Layanan Uji', 'work_tz': 'Asia/Jakarta', 'company_id': self.company.id})['data']
        self.assertEqual(self.call(manager, f'calendars/{calendar["id"]}', {'name': 'Layanan Baru'}, 'PATCH')['data']['name'], 'Layanan Baru')
        self.call(manager, f'calendars/{calendar["id"]}', method='DELETE')
        holiday = self.call(manager, 'holidays', {'name': 'Libur Uji', 'date_from': '2027-02-20 00:00:00', 'date_to': '2027-02-20 23:59:59', 'company_id': self.company.id})['data']
        self.call(manager, f'holidays/{holiday["id"]}', method='DELETE')
        capacity = self.call(manager, 'capacity', {'employee_id': self.staff_employee.id, 'allocation_percent': 50, 'date_from': '2027-02-01'})['data']
        self.call(manager, f'capacity/{capacity["id"]}', {'allocation_percent': 500}, 'PATCH', status=422)
        policy = self.env['clickerp.sla.policy'].search([('process_id', '=', self.process.id)], limit=1)
        self.call(manager, f'policy-versions/{policy.current_version_id.id}', {'resolution_seconds': 1}, 'PATCH', status=422)
        self.call(manager, 'targets', {'metric': 'speed', 'value': 90, 'state': 'approved'}, status=422)

    def test_07_rejects_forms_and_anonymous(self):
        with mute_logger('odoo.http'):
            self.assertEqual(self.url_open('/api/kpi/recompute', data={'period_id': self.kpi.id}, headers={'Authorization': f'Bearer {self.key(self.staff)}'}).status_code, 415)
            self.assertEqual(self.url_open('/api/kpi/self').status_code, 401)
            self.authenticate(self.director.login, PASSWORD)
            self.assertEqual(self.url_open('/api/kpi/recompute', data={'period_id': self.kpi.id}).status_code, 401, 'Situs lain tidak bisa menumpang sesi peramban')

    def test_08_rate_limit(self):
        with patch.object(type(self.env['clickerp.kpi.api.usage']), '_touch', lambda self, uid: api.PER_MINUTE + 1):
            self.call(self.staff, 'self', status=429)
