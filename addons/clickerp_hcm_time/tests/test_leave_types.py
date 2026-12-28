from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_attendance import TimeCase


@tagged('post_install', '-at_install')
class TestLeaveTypes(TimeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Type = cls.env['hr.work.entry.type']
        make = lambda name, code, **vals: cls.Type.create({'name': name, 'code': code, 'requires_allocation': False, 'country_id': cls.company.country_id.id, 'leave_validation_type': 'manager', **vals})
        cls.sick = make('Sakit Uji', 'SAKITUJI', count_as='absence', sequence=90)
        cls.rare = make('Cuti Jarang Uji', 'JARANGUJI', count_as='absence', sequence=1)
        cls.overtime = make('Lembur Uji', 'LEMBURUJI', count_as='working_time', amount_rate=1.5)
        cls.outside = make('Di Luar Kontrak Uji', 'LUARUJI', count_as='working_time', amount_rate=0)
        cls.mine = cls.sick | cls.rare | cls.overtime | cls.outside
        cls.staff.leave_manager_id = cls.boss_user

    def choices(self, user=None, employee=None):
        """Yang benar-benar tampil di isian Jenis pada Ajukan Cuti, menurut urutannya."""
        user, employee = user or self.staff_user, employee or self.staff
        leave = self.env['hr.leave'].with_user(user).new({'employee_id': employee.id})
        domain = [('id', 'in', leave.allowed_work_entry_type_ids.ids), '|', ('requires_allocation', '=', False), ('has_valid_allocation', '=', True)]
        found = self.Type.with_user(user).with_context(employee_id=employee.id).web_name_search('', {'display_name': {}}, domain, limit=200)
        return self.Type.browse([row['id'] for row in found])

    def leave(self, kind, day, **vals):
        return self.env['hr.leave'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'work_entry_type_id': kind.id, 'request_date_from': day, 'request_date_to': day, **vals})

    def test_payroll_types_are_not_requested(self):
        self.mine._hcm_hide_non_leave()
        self.assertEqual(self.choices() & self.mine, self.sick | self.rare)
        self.assertTrue((self.overtime | self.outside).filtered('active') == self.overtime | self.outside)

    def test_payroll_still_uses_them(self):
        self.mine._hcm_hide_non_leave()
        kind = self.env.ref('clickerp_payroll_id.structure_type_id_employee')
        self.staff.version_id.write({'wage': 5000000, 'structure_type_id': kind.id})
        slip = self.env['hr.payslip'].sudo().create({'employee_id': self.staff.id, 'date_from': '2026-06-01', 'date_to': '2026-06-30', 'struct_id': kind.default_struct_id.id, 'company_id': self.company.id})
        slip.worked_days_line_ids = [(5,), (0, 0, {'work_entry_type_id': self.overtime.id, 'number_of_hours': 3, 'number_of_days': 1})]
        self.assertEqual(slip.worked_days_line_ids.name, 'Lembur Uji')
        self.assertIn(self.overtime, self.Type.with_user(self.hr_manager).search([('count_as', '=', 'working_time')]))

    def test_manager_turns_it_on_again(self):
        self.mine._hcm_hide_non_leave()
        with self.assertRaises(AccessError):
            self.outside.with_user(self.staff_user).time_off_selectable = True
        self.outside.with_user(self.hr_manager).time_off_selectable = True
        self.assertIn(self.outside, self.choices())
        self.mine._hcm_hide_non_leave()
        self.assertIn(self.outside, self.choices(), 'pilihan orang tidak ditimpa')

    def test_type_in_real_use_stays(self):
        """Bekerja dari rumah juga jam kerja, tetapi bila sudah dipakai mengajukan, ia tidak boleh hilang."""
        self.overtime.amount_rate = 1
        self.leave(self.overtime, '2026-06-15').sudo().action_approve()
        self.mine._hcm_hide_non_leave()
        self.assertTrue(self.overtime.time_off_selectable)
        self.assertFalse(self.outside.time_off_selectable)

    def test_new_type_is_never_lost_silently(self):
        self.mine._hcm_hide_non_leave()
        new = self.Type.create({'name': 'Dinas Luar Uji', 'code': 'DINASUJI', 'count_as': 'working_time', 'requires_allocation': False, 'country_id': self.company.country_id.id})
        self.assertIn(new, self.choices())
        action = self.policy.with_user(self.hr_manager).action_leave_types()
        self.assertIn(self.overtime, self.Type.with_user(self.hr_manager).search(action['domain']), 'yang tersembunyi tetap terdaftar di tempat menyalakannya')

    def test_most_used_first(self):
        self.assertLess(list(self.choices()).index(self.rare), list(self.choices()).index(self.sick))
        self.leave(self.sick, '2026-06-15')
        self.leave(self.sick, '2026-06-16')
        self.leave(self.rare, '2026-06-17')
        order = list(self.choices(self.boss_user, self.boss))
        self.assertEqual(order[:2], [self.sick, self.rare])
        self.assertLess(self.rare.sequence, self.sick.sequence, 'urutan buatan orang tidak diubah')

    def test_names_are_indonesian(self):
        self.Type._hcm_indonesian_names()
        for xmlid, name in (('generic_work_entry_type_sick_leave', 'Sakit'), ('generic_work_entry_type_unpaid_leave', 'Cuti Tanpa Gaji'), ('generic_work_entry_type_legal_leave', 'Cuti Tahunan')):
            self.assertEqual(self.env.ref(f'hr_work_entry.{xmlid}').with_context(lang='id_ID').name, name)
        own = self.env.ref('hr_work_entry.generic_work_entry_type_sick_leave').with_context(lang='id_ID')
        own.name = 'Sakit dengan Surat'
        self.Type._hcm_indonesian_names()
        self.assertEqual(own.name, 'Sakit dengan Surat')
