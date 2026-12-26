from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .test_attendance import TimeCase


@tagged('post_install', '-at_install')
class TestLeave(TimeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer_leave = new_test_user(cls.env, 'cuti_petugas', groups='base.group_user,hr_holidays.group_hr_holidays_user')
        cls.kind = cls.env['hr.work.entry.type'].create({'name': 'Cuti Uji', 'code': 'CUTIUJI', 'count_as': 'absence', 'requires_allocation': False, 'leave_validation_type': 'manager'})
        cls.annual = cls.env['hr.work.entry.type'].create({'name': 'Cuti Tahunan Uji', 'code': 'TAHUNUJI', 'count_as': 'absence', 'requires_allocation': True, 'leave_validation_type': 'manager'})
        cls.policy.annual_type_id = cls.annual
        cls.staff.leave_manager_id = cls.boss_user
        cls.Delegation = cls.env['clickerp.approval.delegation']

    def leave(self, employee, first, last=None, user=None, kind=None, **vals):
        return self.env['hr.leave'].with_user(user or employee.user_id).create({'employee_id': employee.id, 'work_entry_type_id': (kind or self.kind).id, 'request_date_from': first, 'request_date_to': last or first, **vals})

    # ------------------------------------------------------------------ siapa yang memutuskan
    def test_officer_cannot_approve_own_leave(self):
        self.other.user_id = self.officer_leave
        leave = self.leave(self.other, '2026-06-15')
        with self.assertRaises(UserError):
            leave.action_approve()
        self.assertEqual(leave.state, 'confirm')
        self.policy.leave_self_approve = True
        leave.action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_leave_of_the_boss_hands_over_and_returns(self):
        waiting = self.leave(self.staff, '2026-06-22')
        self.boss.leave_manager_id = self.hr_manager
        away = self.leave(self.boss, '2026-06-10', '2026-06-12', hcm_substitute_id=self.other_user.id)
        self.assertTrue(away.hcm_is_approver)
        with self.assertRaises((AccessError, UserError)):
            waiting.with_user(self.other_user).action_approve()
        away.sudo().action_approve()
        delegation = self.Delegation.search([('origin_model', '=', 'hr.leave'), ('origin_id', '=', away.id)])
        self.assertEqual((delegation.user_id, delegation.substitute_id, delegation.state), (self.boss_user, self.other_user, 'active'))
        self.env.invalidate_all()
        self.assertEqual(waiting.sudo().activity_ids.user_id, self.other_user)
        waiting.with_user(self.other_user).action_approve()
        self.assertEqual(waiting.state, 'validate')
        self.assertIn('mewakili', ' '.join(waiting.sudo().message_ids.mapped('body')))
        away.sudo().action_refuse()
        self.env.invalidate_all()
        self.assertEqual(delegation.state, 'cancelled')
        later = self.leave(self.staff, '2026-06-23')
        with self.assertRaises((AccessError, UserError)):
            later.with_user(self.other_user).action_approve()

    def test_manager_stands_in_when_nobody_is_chosen(self):
        self.boss.leave_manager_id = self.hr_manager
        self.leave(self.boss, '2026-06-10').sudo().action_approve()
        self.assertEqual(self.Delegation._resolve(self.boss_user)[0], self.hr_manager)

    def test_no_substitute_for_people_who_approve_nothing(self):
        self.leave(self.staff, '2026-06-10', hcm_substitute_id=self.other_user.id).sudo().action_approve()
        self.assertFalse(self.Delegation.search([('user_id', '=', self.staff_user.id)]))

    def test_a_bad_substitute_never_blocks_the_leave(self):
        self.Delegation.create({'user_id': self.other_user.id, 'substitute_id': self.boss_user.id, 'date_from': '2026-06-09', 'date_to': '2026-06-20', 'reason': 'Uji'})
        self.policy.substitute_mode = 'chosen_only'
        leave = self.leave(self.boss, '2026-06-10', hcm_substitute_id=self.other_user.id)
        leave.sudo().action_approve()
        self.assertEqual(leave.state, 'validate')
        self.assertIn('belum terpasang', ' '.join(leave.sudo().message_ids.mapped('body')))

    # ------------------------------------------------------------------ tim
    def test_team_limit(self):
        team = self.env['hr.department'].create({'name': 'Tim Uji'})
        people = self.env['hr.employee'].create([{'name': f'Anggota {n}'} for n in range(3)])
        (people | self.staff).write({'department_id': team.id})
        first = self.leave(people[0], '2026-06-15', '2026-06-16', user=self.env.user)
        first.sudo().action_approve()
        leave = self.leave(self.staff, '2026-06-16', '2026-06-18')
        self.assertIn('2 dari 4', leave.hcm_team_note)
        self.policy.team_leave_rule = 'block'
        with self.assertRaises(UserError):
            leave.with_user(self.boss_user).action_approve()
        self.policy.team_leave_percent = 50
        leave.with_user(self.boss_user).action_approve()
        self.assertEqual(leave.state, 'validate')

    # ------------------------------------------------------------------ hak cuti
    def test_annual_entitlement(self):
        new = self.env['hr.employee'].create({'name': 'Baru Setahun', 'contract_date_start': date(2025, 5, 1)})
        fresh = self.env['hr.employee'].create({'name': 'Belum Setahun', 'contract_date_start': date(2026, 1, 1)})
        self.policy.annual_prorate = True
        given = self.policy._give_annual()
        days = {a.employee_id: (a.number_of_days, a.date_from, a.date_to, a.state) for a in given}
        self.assertEqual(days[self.staff], (12, date(2026, 1, 1), date(2026, 12, 31), 'validate'))
        self.assertEqual(days[new][:2], (8, date(2026, 5, 1)))
        self.assertNotIn(fresh, days)
        self.assertNotIn(self.other, days)      # tanpa tanggal mulai kontrak
        self.assertFalse(self.policy._give_annual())

    def test_carry_over(self):
        self.policy.write({'carry_days': 5, 'carry_month': '3'})
        self.env['hr.leave.allocation'].create({'name': 'Lama', 'employee_id': self.staff.id, 'work_entry_type_id': self.annual.id, 'number_of_days': 12, 'date_from': '2025-01-01', 'date_to': '2025-12-31',
                                                'hcm_year': 2025, 'hcm_kind': 'annual', 'state': 'confirm'})._action_validate()
        self.leave(self.staff, '2025-03-03', '2025-03-12', user=self.env.user, kind=self.annual).sudo().action_approve()
        carry = self.policy._give_annual().filtered(lambda a: a.hcm_kind == 'carry')
        self.assertEqual((carry.employee_id, carry.number_of_days, carry.date_to), (self.staff, 4, date(2026, 3, 31)))
        self.assertFalse(self.policy._give_annual())

    # ------------------------------------------------------------------ libur
    def holidays(self, text):
        load = self.env['hcm.holiday.load'].with_user(self.hr_manager).create({'text': text, 'source': 'SK Uji'})
        return load, load.action_save()

    def off(self, day):
        return self.env['resource.calendar.leaves'].search([('resource_id', '=', False), ('company_id', '=', self.company.id), ('date_from', '<=', f'{day} 05:00:00'), ('date_to', '>=', f'{day} 05:00:00')])

    def test_holidays_are_not_counted_and_not_doubled(self):
        self.holidays('17 Juni 2026 Libur Uji\n18 Juni 2026 Cuti Bersama Uji')
        self.holidays('17 Juni 2026 Libur Uji Baru\n18 Juni 2026 Cuti Bersama Uji')
        self.assertEqual((self.off('2026-06-17').name, self.off('2026-06-17').hcm_kind, self.off('2026-06-18').hcm_kind), ('Libur Uji Baru', 'national', 'joint'))
        self.assertEqual(self.leave(self.staff, '2026-06-15', '2026-06-19').number_of_days, 3)

    def test_joint_leave_rules(self):
        self.policy.joint_leave_rule = 'work'
        self.holidays('18 Juni 2026 Cuti Bersama Uji')
        self.assertFalse(self.off('2026-06-18'))
        self.policy.joint_leave_rule = 'deduct'
        self.policy._give_annual()
        for _time in range(2):
            _load, result = self.holidays('18 Juni 2026 Cuti Bersama Uji')
        taken = self.env['hr.leave'].search([('employee_id', 'in', (self.staff | self.other).ids), ('work_entry_type_id', '=', self.annual.id)])
        self.assertEqual((taken.employee_id, taken.number_of_days, taken.state), (self.staff, 1, 'validate'))
        self.assertIn('Orang Lain Uji', result['params']['message'])

    def test_only_hr_manager_fills_holidays(self):
        with self.assertRaises(AccessError):
            self.env['hcm.holiday.load'].with_user(self.staff_user).create({'text': '17 Juni 2026 Libur'})

    # ------------------------------------------------------------------ bentrok
    def test_conflicts_are_reported(self):
        self.leave(self.staff, '2026-06-09').sudo().action_approve()
        self.Attendance.create({'employee_id': self.staff.id, 'check_in': '2026-06-09 01:30:00', 'check_out': '2026-06-09 09:00:00'})
        self.env['clickerp.planning.slot'].create({'resource_id': self.staff.resource_id.id, 'start_datetime': '2026-06-09 01:00:00', 'end_datetime': '2026-06-09 10:00:00', 'state': 'published'})
        self.env['hcm.attendance.issue']._sync(self.company)
        kinds = self.env['hcm.attendance.issue'].search([('employee_id', '=', self.staff.id)]).mapped('kind')
        self.assertEqual(sorted(kinds), ['leave', 'shift'])
