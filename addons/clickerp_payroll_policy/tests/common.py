from datetime import date, datetime, timedelta

from odoo import Command
from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase


class PolicyCase(TransactionCase):
    """Juni 2025: 21 hari kerja, mulai Senin tanggal 2. Gaji 17.300.000 berarti upah sejam 100.000."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, mail_notrack=True))
        cls.company = cls.env.company
        # Jenis absensinya ditetapkan: aturan waktu bawaan Indonesia, yang memecah absensi panjang, hanya berlaku untuk jenis ini.
        cls.company.write({'tz': 'Asia/Jakarta', 'country_id': cls.env.ref('base.id').id,
                           'attendance_work_entry_type_id': cls.env.ref('hr_work_entry.id_work_entry_type_attendance').id})
        cls.env['hr.payroll.policy'].search([]).write({'state': 'draft'})
        cls.structure_type = cls.env.ref('clickerp_payroll_id.structure_type_id_employee')
        cls.struct = cls.structure_type.default_struct_id
        cls.calendar = cls._calendar(5)
        cls.boss_user = new_test_user(cls.env, 'atasan_uji', groups='base.group_user')
        cls.staff_user = new_test_user(cls.env, 'staf_uji', groups='base.group_user')
        cls.payroll_user = new_test_user(cls.env, 'payroll_uji', groups='clickerp_payroll.group_payroll_user')
        cls.boss = cls._employee('Atasan', user_id=cls.boss_user.id)
        cls.employee = cls._employee('Budi', user_id=cls.staff_user.id, parent_id=cls.boss.id)

    @classmethod
    def _calendar(cls, days, saturday=None):
        lines = [Command.create({'dayofweek': str(i), 'hour_from': 8, 'hour_to': 12}) for i in range(days)]
        lines += [Command.create({'dayofweek': str(i), 'hour_from': 13, 'hour_to': 17}) for i in range(5)]
        return cls.env['resource.calendar'].create({'name': f'Uji {days} hari', 'attendance_ids': lines})

    @classmethod
    def _employee(cls, name, wage=17300000, start=date(2025, 1, 1), **vals):
        return cls.env['hr.employee'].create({
            'name': name, 'contract_date_start': start, 'wage': wage, 'structure_type_id': cls.structure_type.id, 'resource_calendar_id': cls.calendar.id, **vals})

    @classmethod
    def _policy(cls, **vals):
        """Semua bagian mati kecuali yang sedang diuji."""
        base = {'name': 'Uji', 'date_from': date(2025, 1, 1), 'state': 'active', 'overtime_mode': 'none', 'late_mode': 'none', 'absence_mode': 'none'}
        return cls.env['hr.payroll.policy'].create({**base, **vals})

    @classmethod
    def _attend(cls, day, start=8.0, stop=17.0, employee=None):
        utc = lambda hour: datetime.combine(day, datetime.min.time()) + timedelta(hours=hour - 7)
        return cls.env['hr.attendance'].create({'employee_id': (employee or cls.employee).id, 'check_in': utc(start), 'check_out': utc(stop) if stop else False})

    @classmethod
    def _attend_month(cls, employee=None, first=date(2025, 6, 1), last=date(2025, 6, 30), skip=()):
        for i in range((last - first).days + 1):
            day = first + timedelta(days=i)
            if day.weekday() < 5 and day not in skip:
                cls._attend(day, employee=employee)

    def _slip(self, employee=None, first=date(2025, 6, 1), last=date(2025, 6, 30)):
        slip = self.env['hr.payslip'].create({'employee_id': (employee or self.employee).id, 'date_from': first, 'date_to': last, 'struct_id': self.struct.id})
        slip.action_compute_sheet()
        return slip

    def _line(self, slip, code):
        return sum(slip.line_ids.filtered(lambda l: l.code == code).mapped('total'))

    def _overtime(self, day, start=17.0, stop=20.0, approve=True, employee=None):
        request = self.env['hr.overtime.request'].create({'employee_id': (employee or self.employee).id, 'date': day, 'hour_from': start, 'hour_to': stop, 'reason': 'Uji'})
        if approve:
            request.action_approve()
        return request
