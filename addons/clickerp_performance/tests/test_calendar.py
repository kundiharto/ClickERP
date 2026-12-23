from datetime import datetime

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PerformanceCase, at


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestCalendar(PerformanceCase):

    def test_01_known_durations(self):
        """K1 lewat jadwal kerja sungguhan: 900, 4.500, dan 7.200 detik."""
        self.assertEqual(self.hours._seconds(self.calendar, at(6, 22), at(8, 8, 15)), 900)
        self.assertEqual(self.hours._seconds(self.calendar, at(8, 11, 30), at(8, 13, 45)), 4500)
        self.env['resource.calendar.leaves'].create({'name': 'Libur Uji', 'calendar_id': self.calendar.id, 'company_id': self.company.id, 'date_from': at(12, 0), 'date_to': at(12, 23, 59)})
        with self.clock(at(1, 0)):
            self.calendar._work_snapshot()
        self.assertEqual(self.hours._seconds(self.calendar, at(11, 16), at(15, 9)), 7200)

    def test_02_timezone_and_dst(self):
        jakarta = self.make_calendar('Jakarta Uji', tz='Asia/Jakarta')
        self.assertEqual(self.hours._seconds(jakarta, at(1, 0), at(1, 2)), 3600, '08.00 WIB = 01.00 UTC')
        berlin = self.make_calendar('Berlin Uji', tz='Europe/Berlin')
        self.assertEqual(self.hours._seconds(berlin, datetime(2027, 3, 26, 7), datetime(2027, 3, 26, 8)), 3600)
        self.assertEqual(self.hours._seconds(berlin, datetime(2027, 3, 29, 6), datetime(2027, 3, 29, 7)), 3600, 'Setelah waktu musim panas mulai, kantor buka satu jam lebih awal dalam UTC')

    def test_03_version_keeps_history(self):
        self.hours._seconds(self.calendar, at(1, 8), at(1, 9))
        with self.clock(at(10, 0)):
            self.calendar.attendance_ids.filtered(lambda l: l.hour_from == 13).unlink()
        self.assertEqual(self.hours._seconds(self.calendar, at(8, 0), at(9, 0)), 8 * 3600, 'Sebelum perubahan: jadwal lama')
        self.assertEqual(self.hours._seconds(self.calendar, at(11, 0), at(12, 0)), 4 * 3600, 'Sesudah perubahan: jadwal baru')
        version = self.calendar.work_version_ids[:1]
        with self.assertRaises(UserError):
            version.write({'timezone': 'Asia/Jakarta'})

    def test_04_resolution_order(self):
        Assignment = self.env['clickerp.work.calendar.assignment']
        resolve = lambda: self.hours._resolve(self.staff, self.company)
        self.assertEqual(resolve(), self.calendar)
        for vals in ({}, {'department_id': self.dept.id}, {'employee_id': self.staff_employee.id}):
            calendar = self.make_calendar(f'Khusus {len(Assignment.search([]))}')
            Assignment.create({'calendar_id': calendar.id, 'company_id': self.company.id, **vals})
            self.assertEqual(resolve(), calendar)

    def test_05_capacity_is_a_separate_clock(self):
        """Cuti mengurangi kapasitas karyawan, tetapi tidak menghentikan SLA."""
        service = self.env['clickerp.work.capacity.service']
        full, _evidence = service._available(self.staff_employee, at(1, 0), at(6, 0))
        self.assertEqual(full, 40 * 3600)
        self.env['resource.calendar.leaves'].create({'name': 'Sakit', 'resource_id': self.staff_employee.resource_id.id, 'calendar_id': self.calendar.id, 'company_id': self.company.id,
                                                     'date_from': at(2, 0), 'date_to': at(2, 23, 59)})
        seconds, evidence = service._available(self.staff_employee, at(1, 0), at(6, 0))
        self.assertEqual((seconds, evidence['absent']), (32 * 3600, 8 * 3600))
        self.assertEqual(self.hours._seconds(self.calendar, at(1, 0), at(6, 0)), 40 * 3600)
        self.env['clickerp.work.capacity'].create({'employee_id': self.staff_employee.id, 'company_id': self.company.id, 'allocation_percent': 50, 'overhead_percent': 10, 'date_from': '2027-02-03'})
        self.assertEqual(service._available(self.staff_employee, at(1, 0), at(6, 0))[0], round((8 + 24 * .45) * 3600), 'Pengaturan berlaku mulai tanggalnya saja')

    def test_06_zero_capacity(self):
        self.env['clickerp.work.capacity'].create({'employee_id': self.staff_employee.id, 'company_id': self.company.id, 'allocation_percent': 0, 'date_from': '2027-02-01'})
        service = self.env['clickerp.work.capacity.service']
        self.assertEqual(service._pressure(self.staff_employee, at(1, 8))['wpi_status'], 'idle')
        self.step(self.document(), 'active', at(1, 8))
        data = service._pressure(self.staff_employee, at(1, 8))
        self.assertEqual((data['wpi'], data['wpi_status'], data['overloaded']), (None, 'no_capacity', True))
