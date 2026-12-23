from contextlib import contextmanager
from datetime import datetime
from unittest.mock import patch

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.tests.common import TransactionCase

PASSWORD = 'uji-kinerja-01'


def at(day, hour, minute=0):
    """Februari 2027: tanggal 1 adalah Senin."""
    return datetime(2027, 2, day, hour, minute)


class PerformanceCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True, 'mail_notrack': True})
        cls.company = cls.env['res.company'].create({'name': 'PT Uji Kinerja'})
        cls.env.user.company_ids |= cls.company
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': cls.company.ids})
        cls.calendar = cls.make_calendar('Kantor Uji')
        cls.company.resource_calendar_id = cls.calendar
        cls.Dept = cls.env['hr.department']
        cls.dept = cls.Dept.create({'name': 'Operasional Uji', 'company_id': cls.company.id})
        cls.other_dept = cls.Dept.create({'name': 'Gudang Uji', 'company_id': cls.company.id})
        cls.boss, cls.boss_employee = cls.make_user('Atasan Uji')
        cls.staff, cls.staff_employee = cls.make_user('Staf Uji', cls.dept, cls.boss_employee)
        cls.mate, cls.mate_employee = cls.make_user('Rekan Uji', cls.dept, cls.boss_employee)
        cls.stranger, cls.stranger_employee = cls.make_user('Orang Lain Uji', cls.other_dept)
        cls.director, cls.director_employee = cls.make_user('Direktur Uji', groups=('org', 'policies', 'targets', 'adjustments'))
        cls.lifecycle = internal(cls.env['clickerp.sla.lifecycle'].sudo())
        cls.Instance = cls.env['clickerp.sla.instance'].sudo()
        cls.hours = cls.env['clickerp.work.hours']
        cls.process = cls.env.ref('base.main_company') and cls.env['clickerp.work.process'].search([('code', '=', 'quotation')])
        cls.approval = cls.env['clickerp.work.process'].search([('code', '=', 'approval')])
        cls.counter = 0

    @classmethod
    def make_calendar(cls, name, slots=((8, 12), (13, 17)), days='01234', tz='UTC'):
        return cls.env['resource.calendar'].create({
            'name': name, 'company_id': cls.company.id, 'work_tz': tz,
            'attendance_ids': [(5, 0, 0), *[(0, 0, {'dayofweek': d, 'hour_from': a, 'hour_to': b}) for d in days for a, b in slots]]})

    @classmethod
    def make_user(cls, name, department=None, parent=None, groups=(), company=None):
        company = company or cls.company
        login = name.lower().replace(' ', '.') + '@example.com'
        user = cls.env['res.users'].create({'name': name, 'login': login, 'email': login, 'password': PASSWORD, 'company_id': company.id, 'company_ids': [(6, 0, company.ids)], 'tz': 'UTC',
                                            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, *[cls.env.ref(f'clickerp_performance.group_kpi_{g}').id for g in groups]])]})
        employee = cls.env['hr.employee'].create({'name': name, 'user_id': user.id, 'company_id': company.id, 'department_id': department.id if department else False,
                                                  'parent_id': parent.id if parent else False, 'resource_calendar_id': company.resource_calendar_id.id})
        return user, employee

    @classmethod
    @contextmanager
    def clock(cls, moment):
        with patch.object(type(cls.env['clickerp.work.hours']), '_now', lambda self: moment):
            yield

    def document(self, name=None):
        type(self).counter += 1
        return self.env['res.partner'].create({'name': name or f'Dokumen Uji {self.counter}'})

    def step(self, record, phase, moment, owner=None, before=None, process='quotation', key=None, **state):
        """Terapkan satu perubahan keadaan dokumen, seperti yang dilakukan peristiwa domain."""
        type(self).counter += 1
        after = {'process': process, 'stage': phase, 'phase': phase, 'owner': (owner or self.staff).id, 'company': self.company.id, 'name': record.display_name, 'correlation': f'uji:{record.id}', **state}
        payload = {'at': moment.isoformat(), 'before': before, 'after': after, 'actor': (owner or self.staff).id, **{k: after.pop(k) for k in ('rework', 'rejected') if k in after}}
        self.lifecycle._apply(record._name, record.id, payload, key or f'uji:{self.counter}')
        return self.Instance.search([('res_model', '=', record._name), ('res_id', '=', record.id)], order='cycle desc', limit=1)

    def finished(self, day=1, hours=1, owner=None, start=8, **state):
        record = self.document()
        self.step(record, 'active', at(day, start), owner, **state)
        return self.step(record, 'done', at(day, start + hours), owner)

    def period(self):
        return self.env['clickerp.kpi.period'].create({'name': 'Februari 2027', 'date_from': '2027-02-01', 'date_to': '2027-02-28', 'company_id': self.company.id})

    def aggregate(self, period, moment=None):
        with self.clock(moment or datetime(2027, 3, 2, 8)):
            self.env['clickerp.work.scorecard']._aggregate(period)

    def card(self, period, employee=None):
        return self.env['clickerp.kpi.snapshot'].sudo()._latest([('period_id', '=', period.id), ('scope', '=', 'employee'), ('employee_id', '=', (employee or self.staff_employee).id)])
