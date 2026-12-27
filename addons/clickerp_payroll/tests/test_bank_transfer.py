import csv
import io
from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'clickerp_payroll')
class TestBankTransfer(TransactionCase):
    """Bayar dengan File Transfer Bank: isi berkasnya harus cocok dengan slip yang ditandai Dibayar."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.structure_type = cls.env.ref('clickerp_payroll.structure_type_employee')
        cls.officer = new_test_user(cls.env, 'petugas_transfer', groups='clickerp_payroll.group_payroll_user')

    def _bank(self, emp, number='0012-345-678', **kw):
        account = self.env['res.partner.bank'].create({
            'account_number': number, 'partner_id': emp.work_contact_id.id, 'bank_name': 'Bank Uji', **kw})
        emp.bank_account_ids = [Command.link(account.id)]
        return account

    def _slip(self, name, wage=8000000, bank=True, **kw):
        emp = self.env['hr.employee'].create({
            'name': name, 'contract_date_start': date(2037, 1, 1), 'wage': wage, 'structure_type_id': self.structure_type.id})
        if bank:
            self._bank(emp, **kw)
        slip = self.env['hr.payslip'].create({
            'employee_id': emp.id, 'date_from': date(2037, 1, 1), 'date_to': date(2037, 1, 31),
            'struct_id': self.structure_type.default_struct_id.id})
        slip.action_validate()
        self.env.flush_all()   # rekening di slip tersimpan saat dibuat, bukan dihitung saat dibayar
        self.assertEqual(slip.state, 'validated')
        return slip

    def _pay(self, slips, **kw):
        wizard = self.env['hr.payslip.pay.wizard'].with_user(self.officer).create({
            'payslip_ids': [Command.set(slips.ids)], 'mode': 'csv', 'payment_date': date(2037, 2, 1), **kw})
        wizard.action_pay()
        return wizard

    def _rows(self, wizard):
        return list(csv.DictReader(io.StringIO(wizard.file.content.decode())))

    def test_file_has_the_account_of_each_employee(self):
        slips = self._slip('Ani', 6000000, number='0012-345-678') + self._slip('Budi', 9000000, number='9988776655', holder_name='Siti Rahma')
        rows = self._rows(self._pay(slips))
        self.assertEqual([(r['Karyawan'], r['Bank'], r['No. Rekening'], r['Pemilik Rekening'], r['Jumlah'], r['Referensi']) for r in rows], [
            ('Ani', 'Bank Uji', '0012-345-678', 'Ani', '6000000.00', slips[0].number),
            ('Budi', 'Bank Uji', '9988776655', 'Siti Rahma', '9000000.00', slips[1].number)])
        self.assertEqual(slips.mapped('state'), ['paid', 'paid'])
        self.assertEqual(slips.mapped('paid_date'), [date(2037, 2, 1)] * 2)

    def test_employee_without_account_is_not_marked_paid(self):
        paid, skipped = self._slip('Ani'), self._slip('Tanpa Rekening', bank=False)
        wizard = self._pay(paid + skipped)
        self.assertEqual([r['Karyawan'] for r in self._rows(wizard)], ['Ani'])
        self.assertEqual(paid.state, 'paid')
        self.assertEqual(skipped.state, 'validated', 'slip yang tidak ada di berkas belum dibayar')
        self.assertFalse(skipped.paid_date)
        self.assertIn('Tanpa Rekening', wizard.skipped_note)
        self.assertNotIn('Ani', wizard.skipped_note)

    def test_included_employee_without_account_is_listed_and_paid(self):
        slips = self._slip('Ani') + self._slip('Tanpa Rekening', 7000000, bank=False)
        wizard = self._pay(slips, include_unpaid=True)
        row = self._rows(wizard)[1]
        self.assertEqual((row['Karyawan'], row['Bank'], row['No. Rekening'], row['Pemilik Rekening'], row['Jumlah']),
                         ('Tanpa Rekening', '', '', '', '7000000.00'))
        self.assertEqual(slips.mapped('state'), ['paid', 'paid'])
        self.assertFalse(wizard.skipped_note)

    def test_nothing_to_transfer_is_refused(self):
        slip = self._slip('Tanpa Rekening', bank=False)
        with self.assertRaisesRegex(UserError, 'Tanpa Rekening'):
            self._pay(slip)
        self.assertEqual(slip.state, 'validated')

    def test_account_added_after_validation_is_used(self):
        """Slip yang dilewati bisa dibayar begitu rekening karyawannya diisi."""
        slip = self._slip('Menyusul', bank=False)
        self._bank(slip.employee_id, number='555000111')
        self.assertEqual([r['No. Rekening'] for r in self._rows(self._pay(slip))], ['555000111'])
        self.assertEqual(slip.state, 'paid')

    def test_manual_payment_does_not_need_an_account(self):
        slip = self._slip('Tunai', bank=False)
        self._pay(slip, mode='manual')
        self.assertEqual(slip.state, 'paid')

    # ------------------------------------------------------------------ koreksi gaji
    def _correct(self, slip, wage):
        """Koreksi slip: pembalikannya langsung divalidasi, slip barunya dihitung dengan upah yang benar lalu divalidasi."""
        slip.employee_id.wage = wage
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        run = self.env['hr.payslip'].search([('refund_of_id', '=', slip.id)]).payslip_run_id
        run.slip_ids.filtered(lambda s: s.state == 'draft').action_validate()
        self.env.flush_all()
        self.assertEqual(sorted(run.slip_ids.mapped('net_wage')), sorted([-slip.net_wage, wage]))
        return run

    def _amounts(self, wizard):
        return [(r['Karyawan'], r['Jumlah']) for r in self._rows(wizard)]

    def test_correction_of_an_unpaid_slip_transfers_the_new_amount_once(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        wizard = self._pay(run.slip_ids)
        self.assertEqual(self._amounts(wizard), [('Ani', '7000000.00')])
        self.assertEqual((slip.state, run.state), ('paid', 'paid'), 'slip asalnya ikut selesai, jadi tidak bisa dibayar lagi')

    def test_the_replacement_slip_has_a_name(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        new = run.slip_ids.filtered(lambda s: not s.refund_of_id)
        self.assertEqual(new.name, f'Koreksi: {slip.name}')
        again = self._correct(new, 6000000).slip_ids.filtered(lambda s: not s.refund_of_id) - new
        self.assertEqual(again.name, new.name, 'awalannya tidak bertumpuk')

    def test_correction_of_a_paid_slip_transfers_the_difference(self):
        slip = self._slip('Ani', 8000000)
        self._pay(slip)
        run = self._correct(slip, 9000000)
        self.assertEqual(self._amounts(self._pay(run.slip_ids)), [('Ani', '1000000.00')])
        self.assertEqual(run.state, 'paid')

    def test_overpaid_employee_is_left_out_and_named(self):
        kept, over = self._slip('Budi', 5000000), self._slip('Ani', 8000000)
        self._pay(over)
        run = self._correct(over, 7000000)
        wizard = self._pay(run.slip_ids | kept)
        self.assertEqual(self._amounts(wizard), [('Budi', '5000000.00')])
        self.assertEqual(run.slip_ids.mapped('state'), ['validated', 'validated'], 'kelebihannya belum kembali')
        self.assertIn('Ani', wizard.skipped_note)
        self.assertIn('1.000.000', wizard.skipped_note.replace(',', '.'))
        self.assertNotIn('Budi', wizard.skipped_note)

    def test_only_overpaid_employees_makes_no_file(self):
        slip = self._slip('Ani', 8000000)
        self._pay(slip)
        run = self._correct(slip, 7000000)
        with self.assertRaisesRegex(UserError, 'Ani'):
            self._pay(run.slip_ids)

    def test_overpayment_is_cut_from_the_next_slip_paid_with_it(self):
        slip = self._slip('Ani', 8000000)
        self._pay(slip)
        run = self._correct(slip, 7000000)
        later = self.env['hr.payslip'].create({
            'employee_id': slip.employee_id.id, 'date_from': date(2037, 2, 1), 'date_to': date(2037, 2, 28), 'struct_id': slip.struct_id.id})
        later.action_validate()
        chosen = run.slip_ids | later
        action = self.env.ref('clickerp_payroll.server_action_payslip_pay').with_user(self.officer).with_context(
            active_model='hr.payslip', active_ids=chosen.ids, active_id=later.id).run()
        self.assertEqual(sorted(action['context']['default_payslip_ids']), sorted(chosen.ids), 'dipilih di daftar Slip Gaji')
        self.assertEqual(self._amounts(self._pay(chosen)), [('Ani', '6000000.00')])
        self.assertEqual((run.state, later.state), ('paid', 'paid'))

    def test_paying_the_original_run_transfers_the_corrected_amount(self):
        slip, other = self._slip('Ani', 8000000), self._slip('Budi', 5000000)
        run = self._correct(slip, 7000000)
        self.assertEqual(self._amounts(self._pay(slip | other)), [('Ani', '7000000.00'), ('Budi', '5000000.00')])
        self.assertEqual((slip.state, run.state), ('paid', 'paid'))

    def test_original_waits_for_nothing_while_its_replacement_is_a_draft(self):
        slip, other = self._slip('Ani', 8000000), self._slip('Budi', 5000000)
        run = self._correct(slip, 7000000)
        new = run.slip_ids.filtered(lambda s: not s.refund_of_id)
        new.action_payslip_draft()
        self.assertEqual(self._amounts(self._pay(slip | other)), [('Budi', '5000000.00')], 'slip asal dan pembaliknya saling menutup')
        self.assertEqual((slip.state, new.state), ('paid', 'draft'))
        new.action_validate()
        self.assertEqual(self._amounts(self._pay(new)), [('Ani', '7000000.00')])

    def test_replacement_paid_alone_still_counts_the_reversal(self):
        slip = self._slip('Ani', 8000000)
        self._pay(slip)
        run = self._correct(slip, 9000000)
        self.assertEqual(self._amounts(self._pay(run.slip_ids.filtered(lambda s: not s.refund_of_id))), [('Ani', '1000000.00')])
        self.assertEqual(run.state, 'paid')

    def test_manual_payment_also_settles_the_original(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        self._pay(run.slip_ids, mode='manual')
        self.assertEqual((slip.state, run.state), ('paid', 'paid'))

    def test_net_amount_is_shown_before_paying(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        wizard = self.env['hr.payslip.pay.wizard'].with_user(self.officer).create({'payslip_ids': [Command.set(run.slip_ids.ids)]})
        self.assertIn('Ani', wizard.settlement_note)
        self.assertIn('7.000.000', wizard.settlement_note.replace(',', '.'))
        # Di layar, jendelanya belum tersimpan saat jumlahnya ditampilkan.
        window = Form(self.env['hr.payslip.pay.wizard'].with_user(self.officer).with_context(default_payslip_ids=run.slip_ids.ids))
        self.assertEqual(window.settlement_note, wizard.settlement_note)
        plain = self.env['hr.payslip.pay.wizard'].with_user(self.officer).create({'payslip_ids': [Command.set(self._slip('Budi').ids)]})
        self.assertFalse(plain.settlement_note)

    def test_marking_unpaid_reopens_everything_settled_together(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        self._pay(run.slip_ids)
        run.with_user(self.officer).action_mark_unpaid()
        self.assertEqual((slip.state, run.state), ('validated', 'validated'))
        self.assertEqual(self._amounts(self._pay(run.slip_ids)), [('Ani', '7000000.00')])

    def test_correction_of_a_correction(self):
        slip = self._slip('Ani', 8000000)
        first = self._correct(slip, 7000000)
        second = self._correct(first.slip_ids.filtered(lambda s: not s.refund_of_id), 7500000)
        self.assertEqual(self._amounts(self._pay(second.slip_ids)), [('Ani', '7500000.00')])
        self.assertEqual((first | second).slip_ids.mapped('state'), ['paid'] * 4)
        self.assertEqual(slip.state, 'paid')

    def test_reversal_of_a_slip_reset_to_draft_waits(self):
        slip = self._slip('Ani', 8000000)
        run = self._correct(slip, 7000000)
        slip.state = 'draft'
        with self.assertRaisesRegex(UserError, 'Ani'):
            self._pay(run.slip_ids)

    def _bonus(self, slip):
        """Bonus sekali jalan 500.000 yang ikut terhitung di slip gaji."""
        slip.action_payslip_draft()
        bonus = self.env['hr.salary.attachment'].create({
            'employee_id': slip.employee_id.id, 'salary_rule_id': self.env.ref('clickerp_payroll.rule_bonus').id, 'amount': 500000,
            'date_start': date(2037, 1, 1)})
        slip.action_compute_sheet()
        slip.action_validate()
        self.assertEqual(slip.net_wage, 8500000)
        return bonus

    def test_bonus_on_a_paid_slip_survives_the_correction(self):
        slip = self._slip('Ani', 8000000)
        bonus = self._bonus(slip)
        self._pay(slip)
        self.assertEqual(bonus.state, 'close')
        slip.employee_id.wage = 9000000
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        run = self.env['hr.payslip'].search([('refund_of_id', '=', slip.id)]).payslip_run_id
        run.slip_ids.filtered(lambda s: s.state == 'draft').action_validate()
        self.assertEqual(self._amounts(self._pay(run.slip_ids)), [('Ani', '1000000.00')], 'bonusnya tidak hilang')
        self.assertEqual((bonus.paid_amount, bonus.state), (500000, 'close'))

    def test_bonus_on_an_unpaid_slip_is_counted_once(self):
        slip = self._slip('Ani', 8000000)
        bonus = self._bonus(slip)
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        run = self.env['hr.payslip'].search([('refund_of_id', '=', slip.id)]).payslip_run_id
        run.slip_ids.filtered(lambda s: s.state == 'draft').action_validate()
        self.assertEqual(self._amounts(self._pay(run.slip_ids)), [('Ani', '8500000.00')])
        self.assertEqual((bonus.paid_amount, bonus.state), (500000, 'close'))

    def test_marking_unpaid_gives_the_bonus_back(self):
        slip = self._slip('Ani', 8000000)
        bonus = self._bonus(slip)
        self._pay(slip)
        slip.with_user(self.officer).action_mark_unpaid()
        self.assertEqual((bonus.paid_amount, bonus.state), (0, 'open'))

    def test_last_month_of_a_recurring_deduction_survives_the_correction(self):
        slip = self._slip('Ani', 8000000)
        slip.action_payslip_draft()
        cut = self.env['hr.salary.attachment'].create({
            'employee_id': slip.employee_id.id, 'salary_rule_id': self.env.ref('clickerp_payroll.rule_deduction').id, 'amount': 250000,
            'date_start': date(2037, 1, 1), 'is_recurring': True, 'date_end': date(2037, 1, 31)})
        slip.action_compute_sheet()
        slip.action_validate()
        self._pay(slip)
        self.assertEqual((slip.net_wage, cut.state), (7750000, 'close'))
        slip.employee_id.wage = 9000000
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(slip.ids)]}).action_correct()
        run = self.env['hr.payslip'].search([('refund_of_id', '=', slip.id)]).payslip_run_id
        run.slip_ids.filtered(lambda s: s.state == 'draft').action_validate()
        self.assertEqual(self._amounts(self._pay(run.slip_ids)), [('Ani', '1000000.00')])
        self.assertEqual(cut.state, 'close')
