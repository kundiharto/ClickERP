"""Slip yang dibuat dua kali, gaji yang berubah sesudah slip disahkan, dan penyesuaian yang dihapus."""
from ast import literal_eval
from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools.misc import formatLang

from .test_payroll import PayrollCommon


@tagged('post_install', '-at_install', 'clickerp_payroll')
class TestChangesAfterPayslip(PayrollCommon):

    def _wizard(self, **vals):
        return self.env['hr.payslip.run.wizard'].create({'date_start': self.start, 'date_end': self.end, 'struct_id': self.struct.id, **vals})

    def _runs(self):
        return self.env['hr.payslip.run'].search([('date_start', '=', self.start), ('struct_id', '=', self.struct.id)])

    def _live(self, emp):
        return self.Slip.search([('employee_id', '=', emp.id)])._not_reversed()

    def _attachment(self, emp, rule='rule_alw', **vals):
        return self.env['hr.salary.attachment'].create({
            'employee_id': emp.id, 'salary_rule_id': self.env.ref(f'clickerp_payroll.{rule}').id, 'amount': 300000, 'date_start': self.start, 'is_recurring': True, **vals})

    # ------------------------------------------------------------------ pay run kedua
    def test_second_run_same_month(self):
        first, late = self._emp('Ani'), None
        wizard = self._wizard()
        self.assertFalse(wizard.existing_note)
        wizard.action_create()
        run = self._runs()
        self.assertIn(first, run.slip_ids.employee_id)

        again = self._wizard()
        self.assertEqual(again.existing_run_ids, run)
        self.assertIn(run.name, again.existing_note)
        self.assertEqual(again.missing_count, 0)
        self.assertEqual(again.action_open_existing()['res_id'], run.id)
        with self.assertRaises(UserError):
            again.action_create()
        self.assertEqual(self._runs(), run)

        late = self._emp('Susulan')
        follow = self._wizard()
        self.assertEqual(follow.missing_count, 1)
        follow.action_create()
        second = self._runs() - run
        self.assertEqual(second.slip_ids.employee_id, late)
        self.assertEqual(len(self._live(first)), 1)
        run.action_generate_slips()
        self.assertNotIn(late, run.slip_ids.employee_id, 'Tambah Karyawan juga tidak mengulang slip di pay run lain')

    def test_second_run_in_form(self):
        """Jendelanya memberi tahu sebelum disimpan, juga setelah tipe karyawan dipilih."""
        kind = self.env['hr.employee.type'].search([], limit=1)
        self._emp('Ani', employee_type_id=kind.id)
        self._wizard(employee_type_ids=[Command.set(kind.ids)]).action_create()
        self._emp('Baru', employee_type_id=kind.id)
        with Form(self.env['hr.payslip.run.wizard']) as form:
            form.struct_id = self.struct
            form.date_start, form.date_end = self.start, self.end
            form.employee_type_ids.add(kind)
            self.assertTrue(form.existing_note)
            self.assertEqual(form.missing_count, 1)

    def test_extra_slips_need_reason(self):
        emp = self._emp('Ani')
        self._wizard().action_create()
        first = self._runs()
        with self.assertRaises(UserError):
            self._wizard(extra_slips=True, extra_reason='  ').action_create()
        self._wizard(extra_slips=True, extra_reason='Rapel kenaikan').action_create()
        extra = self._runs() - first
        self.assertEqual(extra.extra_reason, 'Rapel kenaikan')
        self.assertIn(emp, extra.slip_ids.employee_id)
        slip = extra.slip_ids.filtered(lambda s: s.employee_id == emp)
        self.assertNotIn('tumpang tindih', slip.warning_text or '')
        self.assertNotIn(slip, self.env.ref('clickerp_payroll.warning_duplicate')._get_records()[0])

    def test_reversed_slip_can_be_made_again(self):
        """Gaji yang sudah dibalik tanpa pengganti belum dibayar, jadi orangnya tidak boleh terlewat."""
        emp = self._emp('Ani')
        slip = self._slip(emp)
        slip.action_validate()
        run = self.env['hr.payslip.run'].create({'name': 'Tes', 'date_start': self.start, 'date_end': self.end, 'struct_id': self.struct.id})
        self.assertNotIn(emp, run._eligible_employees())
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_revert()
        self.assertIn(emp, run._eligible_employees())

    def test_corrected_slip_is_not_duplicate(self):
        slip = self._slip(self._emp())
        slip.action_validate()
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        new = self._live(slip.employee_id)
        self.assertEqual(len(new), 1)
        self.assertFalse((slip | new) & self.env.ref('clickerp_payroll.warning_duplicate')._get_records()[0])
        self.assertNotIn('tumpang tindih', new.warning_text or '')

    def test_other_structure_is_not_a_repeat(self):
        """Struktur khusus bonus yang tidak memakai hari kerja boleh dibayar di bulan yang sama."""
        emp = self._emp()
        self._slip(emp)
        bonus = self.struct.copy({'name': 'Bonus', 'use_worked_day_lines': False})
        run = self.env['hr.payslip.run'].create({'name': 'Bonus', 'date_start': self.start, 'date_end': self.end, 'struct_id': bonus.id})
        self.assertIn(emp, run._eligible_employees())

    # ------------------------------------------------------------------ gaji berubah sesudah slip disahkan
    def test_raise_after_validation_flags(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        warning = self.env.ref('clickerp_payroll.warning_leave_modified')
        self.assertNotIn(slip, warning._get_records()[0])
        emp.create_version({'date_version': date(2037, 1, 16), 'wage': 10000000})
        self.assertTrue(slip.leave_modified)
        self.assertIn(slip, warning._get_records()[0])
        self.assertIn(formatLang(self.env, 1000000, currency_obj=slip.currency_id), slip.change_note, 'separuh bulan dengan gaji naik 2 juta')
        # jendela koreksi menunjukkan selisih bersihnya, dan membukanya tidak menyimpan apa pun
        before = self.Slip.search_count([])
        wizard = self.env['hr.payslip.correction.wizard'].with_context(default_payslip_ids=slip.ids).create({})
        self.assertAlmostEqual(wizard.net_gap, 1000000, places=2)
        self.assertEqual(self.Slip.search_count([]), before)
        self.assertEqual(slip.state, 'validated')
        wizard.action_correct()
        self.assertFalse(slip.leave_modified)
        self.assertAlmostEqual(self._live(emp).net_wage, 9000000, places=2)

    def test_change_outside_period_does_not_flag(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        version = emp.create_version({'date_version': date(2037, 2, 1), 'wage': 10000000})
        self.assertFalse(slip.leave_modified)
        version.date_version = date(2037, 1, 16)            # tanggal berlakunya dimajukan ke dalam periode
        self.assertTrue(slip.leave_modified)
        version.date_version = date(2037, 2, 1)             # dikembalikan: slipnya sudah benar lagi
        self.assertFalse(slip.leave_modified)
        version.date_version = date(2037, 1, 16)
        self.assertTrue(slip.leave_modified)
        version.unlink()
        self.assertFalse(slip.leave_modified)

    def test_early_end_flags_and_other_data_does_not(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        emp.write({'job_title': 'Penyelia', 'resource_calendar_id': self.calendar.id})
        self.assertFalse(slip.leave_modified)
        emp.contract_date_end = date(2037, 1, 15)
        self.assertTrue(slip.leave_modified)

    def test_wage_change_on_draft_asks_to_recompute(self):
        emp = self._emp()
        slip = self._slip(emp)
        emp.wage = 9000000
        self.assertFalse(slip.leave_modified)
        self.assertIn('Hitung', slip.warning_text)
        slip.action_compute_sheet()
        self.assertFalse(slip.change_note)
        self.assertEqual(slip.net_wage, 9000000)
        emp.wage = 9500000
        slip.action_validate()                              # disahkan tanpa dihitung ulang
        self.assertTrue(slip.leave_modified)

    def test_keep_needs_reason(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        emp.wage = 9000000
        wizard = self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]})
        with self.assertRaises(UserError):
            wizard.action_keep()
        self.assertTrue(slip.leave_modified)
        wizard.keep_reason = 'Dibayar lewat bonus Februari'
        wizard.action_keep()
        self.assertFalse(slip.leave_modified)
        self.assertIn('Dibayar lewat bonus Februari', ''.join(slip.message_ids.mapped('body')))

    def test_keep_all_flagged(self):
        emp = self._emp()
        january, february = self._slip(emp), self._slip(emp, date_from=date(2037, 2, 1), date_to=date(2037, 2, 28))
        (january | february).action_validate()
        emp.wage = 9000000
        self.assertTrue(january.leave_modified and february.leave_modified)
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(january.ids)], 'scope': 'all', 'keep_reason': 'Salah ketik'}).action_keep()
        self.assertFalse(january.leave_modified or february.leave_modified)

    def test_hr_officer_without_payroll_also_flags(self):
        officer = new_test_user(self.env, 'hr_saja_uji', groups='hr.group_hr_manager')
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        emp.with_user(officer).wage = 9000000
        self.assertTrue(slip.leave_modified)

    def test_recurring_allowance_added_later(self):
        emp = self._emp()
        slip = self._slip(emp)
        slip.action_validate()
        attachment = self._attachment(emp)
        self.assertTrue(slip.leave_modified)
        attachment.date_start = date(2037, 2, 1)
        self.assertFalse(slip.leave_modified)
        self._attachment(emp, rule='rule_bonus', is_recurring=False)
        self.assertFalse(slip.leave_modified, 'yang satu kali ikut slip berikutnya')

    def test_recurring_amount_does_not_reopen_old_months(self):
        emp = self._emp(start=date(2025, 1, 1))
        attachment = self._attachment(emp, date_start=date(2025, 1, 1))
        old, now = self._slip(emp, date_from=date(2025, 1, 1), date_to=date(2025, 1, 31)), self._slip(emp)
        (old | now).action_validate()
        attachment.amount = 500000
        self.assertFalse(old.leave_modified)
        self.assertTrue(now.leave_modified)

    # ------------------------------------------------------------------ penyesuaian dihapus
    def test_deleted_attachment_leaves_the_slip(self):
        emp = self._emp()
        attachment = self._attachment(emp, rule='rule_bonus', is_recurring=False)
        slip = self.Slip.create({'employee_id': emp.id, 'date_from': self.start, 'date_to': self.end, 'struct_id': self.struct.id,
                                 'input_line_ids': [Command.create({'salary_rule_id': self.env.ref('clickerp_payroll.rule_alw').id, 'amount': 125000})]})
        slip.action_compute_sheet()
        self.assertEqual(self._line(slip, 'BONUS'), 300000)
        attachment.unlink()
        self.assertIn('dihapus', slip.warning_text)
        slip.action_compute_sheet()
        self.assertFalse(slip.line_ids.filtered(lambda l: l.code == 'BONUS'))
        self.assertEqual(slip.input_line_ids.mapped('amount'), [125000], 'yang diketik orang tetap ada')
        self.assertIn('Dihapus manual: Penyesuaian', ''.join(emp.message_ids.mapped('body')))

    def test_used_attachment_cannot_be_deleted(self):
        emp = self._emp()
        attachment = self._attachment(emp)
        slip = self._slip(emp)
        slip.action_validate()
        with self.assertRaisesRegex(UserError, 'Selesai'):
            attachment.unlink()
        self.assertTrue(attachment.exists())
        self.assertEqual(slip.input_line_ids.attachment_id, attachment)

    def test_deletion_visible_in_audit_trail(self):
        user = new_test_user(self.env, 'payroll_hapus_uji', groups='clickerp_payroll.group_payroll_manager')
        emp = self._emp('Citra Hapus')
        self._attachment(emp, description='Koperasi').with_user(user).unlink()
        action = self.env['ir.actions.act_window']._for_xml_id('clickerp_payroll.action_audit_trail')
        found = self.env['mail.message'].with_user(user).search([*literal_eval(action['domain']), ('payroll_employee', 'ilike', 'Citra Hapus'), ('body', 'like', ' manual: ')])
        self.assertIn('Koperasi', ''.join(found.mapped('body')))
        self.assertEqual(found.author_id, user.partner_id)
