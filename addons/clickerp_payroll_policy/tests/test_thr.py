"""THR: masa kerja 5 bulan, tepat 12 bulan, kurang dari sebulan, tidak ganda, dan mengikuti aturan perusahaan."""
from datetime import date, datetime

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import PolicyCase

HOLIDAY = date(2037, 6, 20)


@tagged('post_install', '-at_install', 'clickerp_payroll_policy')
class TestThr(PolicyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.policy = cls.env['hr.thr.policy'].search([('company_id', '=', cls.company.id)]) or cls.env['hr.thr.policy'].create({})
        cls.policy.write({'min_months': 1, 'full_months': 12, 'month_count': 'full', 'rounding': 0, 'leaver_days': 30, 'deadline_days': 7, 'remind_days': 7, 'holiday_date': HOLIDAY,
                          'holiday_name': 'Hari Raya Uji', 'tier_ids': [Command.clear()], 'reminded_for': False,
                          'base_rule_ids': [Command.set(cls.env.ref('clickerp_payroll_id.rule_id_tunj_tetap').ids)]})
        cls.full = cls._employee('Tepat Setahun', wage=6000000, start=date(2036, 6, 20))
        cls.five = cls._employee('Lima Bulan', wage=6000000, start=date(2037, 1, 20))
        cls.new = cls._employee('Baru Masuk', wage=6000000, start=date(2037, 5, 21))

    def _wizard(self, user=None, **vals):
        Wizard = self.env['hr.thr.wizard']
        return (Wizard.with_user(user) if user else Wizard).create({'holiday_date': HOLIDAY, **vals})

    def _row(self, wizard, employee):
        return wizard.line_ids.filtered(lambda l: l.employee_id == employee)

    def _thr(self, employee):
        return self.env['hr.salary.attachment'].search([('employee_id', '=', employee.id), ('salary_rule_id.code', '=', 'THR')])

    def _allowance(self, employee, amount, **vals):
        return self.env['hr.salary.attachment'].create({'employee_id': employee.id, 'salary_rule_id': self.env.ref('clickerp_payroll_id.rule_id_tunj_tetap').id, 'amount': amount,
                                                        'date_start': date(2036, 6, 20), 'is_recurring': True, **vals})

    # ------------------------------------------------------------------ jumlahnya
    def test_amount_by_service(self):
        self._allowance(self.full, 600000)
        self._allowance(self.five, 1200000)
        wizard = self._wizard()
        full, five, new = (self._row(wizard, e) for e in (self.full, self.five, self.new))
        self.assertEqual((full.status, full.base, full.amount, full.included), ('ok', 6600000, 6600000, True))
        self.assertEqual((five.status, five.base, five.amount), ('ok', 7200000, 3000000), '5/12 dari gaji pokok dan tunjangan tetap')
        self.assertEqual((new.status, new.amount, new.included), ('none', 0, False))

    def test_one_day_short(self):
        self.full.contract_date_start = date(2036, 6, 21)
        self.new.contract_date_start = date(2037, 5, 20)
        wizard = self._wizard()
        self.assertAlmostEqual(self._row(wizard, self.full).amount, 6000000 * 11 / 12, places=2)
        self.assertAlmostEqual(self._row(wizard, self.new).amount, 500000, places=2)

    def test_company_rules(self):
        self.policy.write({'tier_ids': [Command.create({'years_from': 1, 'multiplier': 1.5}), Command.create({'years_from': 5, 'multiplier': 2})], 'rounding': 100000, 'min_months': 0, 'month_count': 'day'})
        self.five.contract_date_start = date(2037, 1, 5)        # 5 bulan 15 hari
        wizard = self._wizard()
        self.assertEqual(self._row(wizard, self.full).amount, 9000000)
        self.assertEqual(self._row(wizard, self.five).amount, 2800000, '5,5/12 × 6 juta = 2,75 juta, dibulatkan ke atas')
        self.assertEqual(self._row(wizard, self.new).status, 'ok')
        self.assertFalse(self.policy.compliance_note)
        self.policy.write({'min_months': 3, 'deadline_days': 3, 'base_rule_ids': [Command.clear()]})
        self.assertEqual(len(self.policy.compliance_note.split('\n')), 3)

    def test_rehired_counts_last_period(self):
        """Yang pernah keluar lalu masuk lagi: masa kerjanya sejak masuk yang terakhir."""
        person = self._employee('Masuk Lagi', wage=6000000, start=date(2034, 1, 1), contract_date_end=date(2036, 1, 31))
        person.create_version({'date_version': date(2037, 2, 20), 'contract_date_start': date(2037, 2, 20), 'contract_date_end': False})
        self.assertAlmostEqual(self._row(self._wizard(), person).amount, 6000000 * 4 / 12, places=2)

    def test_leaver_is_a_decision(self):
        near = self._employee('Baru Keluar', start=date(2030, 1, 1), contract_date_end=date(2037, 6, 10))
        far = self._employee('Lama Keluar', start=date(2030, 1, 1), contract_date_end=date(2037, 5, 1))
        wizard = self._wizard()
        self.assertEqual((self._row(wizard, near).status, self._row(wizard, near).included), ('check', False))
        self.assertGreater(self._row(wizard, near).amount, 0)
        self.assertFalse(self._row(wizard, far))

    # ------------------------------------------------------------------ dibuat sekali
    def test_create_twice(self):
        wizard, other = self._wizard(user=self.payroll_user), self._wizard()
        action = wizard.action_create()
        made = self.env['hr.salary.attachment'].search(action['domain'])
        self.assertIn(self.full, made.employee_id)
        self.assertNotIn(self.new, made.employee_id)
        self.assertEqual(self._thr(self.five).amount, 2500000)
        self.assertFalse(self._thr(self.five).is_recurring)
        self.assertIn('masa kerja', self._thr(self.five).description)
        with self.assertRaises(UserError):
            other.action_create()       # jendela yang sudah terbuka sejak sebelum yang pertama dibuat
        again = self._wizard()
        self.assertEqual((self._row(again, self.full).status, self._row(again, self.full).included), ('have', False))
        with self.assertRaises(UserError):
            again.action_create()
        self.assertEqual(len(self._thr(self.full)), 1)
        # yang dihapus boleh disiapkan lagi, dan tahun berikutnya mulai dari awal
        self._thr(self.full).unlink()
        self.assertEqual(self._row(self._wizard(), self.full).status, 'ok')
        self.assertEqual(self._row(self._wizard(holiday_date=date(2038, 6, 9)), self.five).status, 'ok')

    def test_manual_thr_is_recognised(self):
        """THR yang diketik HR sendiri, di Penyesuaian atau langsung di slip, juga terhitung sudah punya."""
        rule = self.env.ref('clickerp_payroll_id.rule_id_thr')
        self.env['hr.salary.attachment'].create({'employee_id': self.full.id, 'salary_rule_id': rule.id, 'amount': 6000000, 'date_start': date(2037, 5, 1)})
        slip = self._slip(self.five, date(2037, 5, 1), date(2037, 5, 31))
        slip.input_line_ids = [Command.create({'salary_rule_id': rule.id, 'amount': 2500000})]
        wizard = self._wizard()
        self.assertEqual([self._row(wizard, e).status for e in (self.full, self.five)], ['have', 'have'])

    def test_goes_into_payslip(self):
        with freeze_time('2037-05-04'):
            wizard = self._wizard()
            self.assertEqual(wizard.date_start, date(2037, 5, 1), 'gaji Mei dibayar 31 Mei, sebelum batas 13 Juni')
            self.assertFalse(wizard.pay_note)
            wizard.action_create()
        slip = self._slip(self.five, date(2037, 5, 1), date(2037, 5, 31))
        self.assertEqual(self._line(slip, 'THR'), 2500000)
        with freeze_time('2037-06-04'):
            late = self._wizard()
            self.assertEqual(late.date_start, date(2037, 6, 1))
            self.assertIn('batas pembayaran', late.pay_note)

    def test_form(self):
        with Form(self.env['hr.thr.wizard'].with_user(self.payroll_user)) as form:
            form.holiday_date = HOLIDAY
            position = next(i for i in range(len(form.line_ids)) if form.line_ids.edit(i).employee_id == self.five)
            with form.line_ids.edit(position) as line:
                line.amount = 2600000
        form.record.action_create()
        self.assertEqual(self._thr(self.five).amount, 2600000)

    # ------------------------------------------------------------------ tanggal dan pengingat
    def test_holiday_from_calendar(self):
        self.policy.holiday_date = False
        Leave = self.env['resource.calendar.leaves']
        for name, start in (('Cuti bersama Hari Raya Uji', datetime(2037, 6, 17, 17)), ('Hari Raya Uji 1458 H', datetime(2037, 6, 19, 17)), ('Hari Raya Uji 1457 H', datetime(2036, 6, 29, 17))):
            Leave.create({'name': name, 'date_from': start, 'date_to': start.replace(day=start.day + 1, hour=16), 'company_id': self.company.id, 'calendar_id': False})
        with freeze_time('2037-01-10'):
            self.policy.invalidate_recordset()
            self.assertEqual((self.policy.next_holiday, self.policy.deadline), (HOLIDAY, date(2037, 6, 13)))
        with freeze_time('2038-01-10'):
            self.policy.invalidate_recordset()
            self.assertFalse(self.policy.next_holiday)
            self.assertFalse(self.policy._date_unknown())
        with freeze_time('2038-05-10'):
            self.assertTrue(self.policy._date_unknown())

    def test_reminder(self):
        warning = self.env.ref('clickerp_payroll_policy.warning_thr_due')
        manager = self.env.ref('base.user_admin')
        manager.company_ids = [Command.link(self.company.id)]
        remind_from = self.policy.remind_from       # Sabtu 13 Juni 2037 dikurangi 7 hari kerja
        self.assertEqual(remind_from, date(2037, 6, 4))
        with freeze_time('2037-06-03'):
            self.env['hr.thr.policy']._cron_remind()
            self.assertFalse(self.policy.activity_ids)
            self.assertFalse(warning._get_records()[0])
        with freeze_time('2037-06-04'):
            self.env['hr.thr.policy']._cron_remind()
            self.env['hr.thr.policy']._cron_remind()
            mine = self.policy.activity_ids.filtered(lambda a: a.user_id == manager)
            self.assertEqual(len(mine), 1)
            self.assertEqual(mine.date_deadline, date(2037, 6, 13))
            self.assertIn(self.full, warning._get_records()[0])
            self._wizard().action_create()
            self.assertFalse(warning._get_records()[0])
            self.assertFalse(self.policy.activity_ids)

    def test_company_without_rule_uses_defaults(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Uji THR'})
        rule = self.env['hr.thr.policy']._for(other)
        self.assertFalse(rule._origin)
        self.assertEqual((rule.min_months, rule.full_months, rule.deadline_days, rule.company_id), (1, 12, 7, other))
        self.assertFalse(rule._waiting())
