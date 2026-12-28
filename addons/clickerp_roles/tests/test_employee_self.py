from datetime import date

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestEmployeeSelf(TransactionCase):
    """Akun yang dibuat dengan kolom peran tetap bisa mengajukan cuti dan absen, hanya untuk dirinya."""

    def test_every_role_carries_leave_and_attendance(self):
        for role in self.env.ref('clickerp_roles.privilege_roles').group_ids - self.env.ref('clickerp_roles.role_auditor'):      # auditor orang luar, bukan karyawan
            for name in ('hr_holidays.group_hr_holidays_employee', 'hr_attendance.group_hr_attendance_own'):
                self.assertIn(self.env.ref(name), role.all_implied_ids, role.name)

    def test_imported_account_takes_leave_and_checks_in(self):
        result = self.env['res.users'].with_context(no_reset_password=True).load(
            ['name', 'login', 'group_ids/id'], [['Gudang Impor', 'gudang_impor', 'clickerp_roles.role_warehouse']])
        self.assertFalse(result['messages'])
        user = self.env['res.users'].browse(result['ids'])
        self.assertFalse(user.has_group('hr_holidays.group_hr_holidays_responsible'))
        me, other = self.env['hr.employee'].create([{'name': 'Gudang Impor', 'user_id': user.id}, {'name': 'Rekan'}])
        kind = self.env['hr.work.entry.type'].create({'name': 'Cuti Uji Impor', 'code': 'UJIIMPOR', 'count_as': 'absence', 'requires_allocation': False})
        Leave = self.env['hr.leave'].with_user(user)
        vals = {'work_entry_type_id': kind.id, 'request_date_from': date(2027, 3, 1), 'request_date_to': date(2027, 3, 1)}
        self.assertTrue(Leave.create({**vals, 'employee_id': me.id}))
        with self.assertRaises(AccessError):
            Leave.create({**vals, 'employee_id': other.id})
        me.with_user(user)._attendance_action_change()
        self.assertEqual(me.attendance_state, 'checked_in')
        with self.assertRaises(AccessError):
            self.env['hr.attendance'].with_user(user).create({'employee_id': other.id, 'check_in': fields.Datetime.now()})
        visible = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()
        for menu in ('hr_holidays.menu_hr_holidays_root', 'hr_attendance.menu_hr_attendance_root'):
            self.assertIn(self.env.ref(menu).id, visible)
