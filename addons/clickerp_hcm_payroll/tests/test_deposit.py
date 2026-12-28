"""Rekap Setoran: tiga jumlah tiap bulan, sama dengan utang di jurnal gajinya, dan tugasnya selesai saat uangnya benar-benar dibukukan keluar."""
import io
from datetime import date

import openpyxl

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from .common import JUNE, PayCase

COMPANY = ('BPJS_KES_CO', 'JKK', 'JKM', 'JHT_CO', 'JP_CO')
EMPLOYEE = ('BPJS_KES_EMP', 'JHT_EMP', 'JP_EMP', 'PPH21')
HEALTH, LABOR = ('BPJS_KES_CO', 'BPJS_KES_EMP'), ('JKK', 'JKM', 'JHT_CO', 'JP_CO', 'JHT_EMP', 'JP_EMP')


class DepositCase(PayCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.accountant = new_test_user(cls.env, 'akuntan_setoran', groups='base.group_user,account.group_account_user')
        cls.rules.write({'pay_control': False, 'deposit_user_id': cls.accountant.id, 'deposit_health_day': 10, 'deposit_labor_day': 15, 'deposit_tax_day': 15, 'deposit_tolerance': 100})
        Account = cls.env['account.account'].with_company(cls.company)
        account = lambda name, kind, **vals: Account.create({'name': name, 'code': f'98{Account.search_count([]):05d}', 'account_type': kind, **vals})
        cls.expense, cls.wages = account('Beban Gaji Uji', 'expense'), account('Utang Gaji Uji', 'liability_current')
        cls.owed = {kind: account(f'Utang {kind} Uji', 'liability_current') for kind in ('health', 'labor', 'tax')}
        cls.bank = cls.env['account.journal'].create({'name': 'Bank Setoran Uji', 'type': 'bank', 'code': 'BSUJI', 'company_id': cls.company.id})
        cls.general = cls.env['account.journal'].create({'name': 'Gaji Uji', 'type': 'general', 'code': 'GJUJI', 'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        cls.struct.with_company(cls.company).journal_id = cls.general
        cls._map_accounts(cls.owed)
        cls.sari = cls._employee('Sari', wage=9000000)
        for person in cls.employee | cls.sari:
            person.version_id.write({'l10n_id_bpjs_kes': True, 'l10n_id_bpjs_tk': True, 'l10n_id_jp': True})

    @classmethod
    def _map_accounts(cls, owed):
        cls.struct.rule_ids.with_company(cls.company).write({'account_debit_id': False, 'account_credit_id': False})
        rule = lambda code: cls.struct.rule_ids.filtered(lambda r: r.code == code).with_company(cls.company)
        rule('GROSS').account_debit_id, rule('NET').account_credit_id = cls.expense, cls.wages
        kind = lambda code: 'health' if code in HEALTH else 'labor' if code in LABOR else 'tax'
        for code in COMPANY:
            rule(code).write({'account_debit_id': cls.expense.id, 'account_credit_id': owed[kind(code)].id})
        for code in EMPLOYEE:
            rule(code).account_debit_id = owed[kind(code)]

    def run_pay(self, people=None, period=JUNE):
        run = self.env['hr.payslip.run'].create({'name': 'Gaji Uji', 'date_start': period[0], 'date_end': period[1], 'struct_id': self.struct.id})
        slips = self.env['hr.payslip'].create([{'employee_id': p.id, 'date_from': period[0], 'date_to': period[1], 'struct_id': self.struct.id, 'payslip_run_id': run.id} for p in people or self.employee | self.sari])
        slips.action_compute_sheet()
        run.action_validate()
        return run

    def deposits(self, month=date(2025, 6, 1), company=None):
        found = self.env['hcm.deposit'].search([('company_id', '=', (company or self.company).id), ('month', '=', month)])
        return {d.kind: d for d in found}

    def total(self, slips, codes):
        return sum(abs(line.total) for line in slips.line_ids if line.code in codes)

    def pay(self, kind, amount, day='2025-07-08', post=True):
        """Entri jurnal biasa: utangnya berkurang, bank berkurang."""
        move = self.env['account.move'].create({'journal_id': self.bank.id, 'date': day, 'line_ids': [
            Command.create({'name': 'Setoran', 'account_id': self.owed[kind].id, 'debit': amount}), Command.create({'name': 'Setoran', 'account_id': self.bank.default_account_id.id, 'credit': amount})]})
        if post:
            move.action_post()
        return move


@tagged('post_install', '-at_install')
class TestDeposit(DepositCase):

    def test_three_amounts_equal_the_entries(self):
        run = self.run_pay()
        found = self.deposits()
        self.assertEqual(set(found), {'health', 'labor', 'tax'})
        slips = run.slip_ids
        self.assertAlmostEqual(found['health'].amount, self.total(slips, HEALTH), 2)
        self.assertAlmostEqual(found['labor'].amount, self.total(slips, LABOR), 2)
        self.assertAlmostEqual(found['tax'].amount, self.total(slips, ('PPH21',)), 2)
        self.assertAlmostEqual(found['health'].company_amount, self.total(slips, ('BPJS_KES_CO',)), 2)
        self.assertAlmostEqual(found['labor'].employee_amount, self.total(slips, ('JHT_EMP', 'JP_EMP')), 2)
        for kind, deposit in found.items():
            entries = slips.move_id.line_ids.filtered(lambda l: l.account_id == self.owed[kind])
            self.assertAlmostEqual(deposit.amount, -sum(entries.mapped('balance')), 2, kind)
            self.assertAlmostEqual(deposit.journal_amount, deposit.amount, 2)
            self.assertEqual(deposit.line_ids.employee_id, self.employee | self.sari)
            self.assertAlmostEqual(sum(deposit.line_ids.mapped('amount')), deposit.amount, 2)
            self.assertEqual((deposit.state, deposit.remaining), ('todo', deposit.amount))

    def test_due_dates_and_one_task_each(self):
        self.run_pay()
        found = self.deposits()
        self.assertEqual({k: d.date_due for k, d in found.items()}, {'health': date(2025, 7, 10), 'labor': date(2025, 7, 15), 'tax': date(2025, 7, 15)})
        for deposit in found.values():
            self.assertEqual((deposit.activity_ids.user_id, deposit.activity_ids.date_deadline), (self.accountant, deposit.date_due))
        self.run_pay(self._employee('Tambahan'))
        self.assertEqual({len(d.activity_ids) for d in found.values()}, {1}, 'pay run tambahan menambah jumlah, bukan tugasnya')

    def test_task_comes_with_the_lock(self):
        self.rules.pay_control = True
        slip = self._slip()
        slip.with_user(self.maker).action_send_review()
        self.assertFalse(self.deposits())
        slip.with_user(self.checker).action_approve_pay()
        self.assertEqual(slip.state, 'validated')
        self.assertEqual(set(self.deposits()) & {'tax'}, {'tax'})
        self.assertEqual(self.deposits()['tax'].activity_ids.user_id, self.accountant)

    def test_extra_run_and_correction_in_the_same_month(self):
        run = self.run_pay()
        before = self.deposits()['labor'].amount
        extra = self.run_pay(self._employee('Tambahan', wage=5000000).with_context(x=1))
        self.assertAlmostEqual(self.deposits()['labor'].amount, before + self.total(extra.slip_ids, LABOR), 2)
        slip = run.slip_ids.filtered(lambda s: s.employee_id == self.sari)
        slip.version_id.wage = 12000000
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [(6, 0, slip.ids)]}).action_correct()
        new = self.env['hr.payslip'].search([('employee_id', '=', self.sari.id), ('state', '=', 'draft')])
        new.action_validate()
        deposit = self.deposits()['labor']
        slips = self.env['hr.payslip'].search([('company_id', '=', self.company.id), ('state', '=', 'validated'), ('date_to', '=', JUNE[1])])
        self.assertEqual(len(slips), 5)
        self.assertAlmostEqual(deposit.amount, self.total(run.slip_ids - slip | extra.slip_ids | new, LABOR), 2)
        self.assertAlmostEqual(deposit.journal_amount, deposit.amount, 2)
        self.assertAlmostEqual(deposit.line_ids.filtered(lambda l: l.employee_id == self.sari).amount, self.total(new, LABOR), 2)

    def test_reopened_slips_take_the_recap_with_them(self):
        run = self.run_pay()
        run.action_draft()
        self.assertFalse(self.deposits())
        run.action_validate()
        self.assertEqual(len(self.deposits()), 3)

    # ------------------------------------------------------------------ selesai sendiri
    def test_booked_payment_finishes_the_task(self):
        self.run_pay()
        deposit, other = self.deposits()['health'], self.deposits()['labor']
        draft = self.pay('health', deposit.amount, post=False)
        self.assertEqual(deposit.state, 'todo', 'entri yang belum diposting belum berarti sudah dibayar')
        draft.action_post()
        self.assertEqual((deposit.state, deposit.remaining, deposit.paid_date), ('done', 0, date(2025, 7, 8)))
        self.assertFalse(deposit.activity_ids)
        self.assertEqual((other.state, len(other.activity_ids)), ('todo', 1))
        draft.button_draft()
        self.assertEqual((deposit.state, len(deposit.activity_ids)), ('todo', 1), 'pembayarannya dibatalkan')

    def test_part_is_not_all(self):
        self.run_pay()
        deposit = self.deposits()['tax']
        self.pay('tax', deposit.amount - 50000)
        self.assertEqual((deposit.state, len(deposit.activity_ids)), ('todo', 1))
        self.assertAlmostEqual(deposit.remaining, 50000, 2)
        self.pay('tax', 50000, '2025-07-12')
        self.assertEqual((deposit.state, deposit.paid_date), ('done', date(2025, 7, 12)))

    def test_rounding_is_forgiven(self):
        self.run_pay()
        deposit = self.deposits()['health']
        self.pay('health', deposit.amount - 60)
        self.assertEqual(deposit.state, 'done')

    def test_payment_from_the_bank_statement(self):
        """Mutasi bank yang akun lawannya diubah dari akun sementara ke akun utangnya."""
        self.run_pay()
        deposit = self.deposits()['health']
        line = self.env['account.bank.statement.line'].create({'journal_id': self.bank.id, 'date': '2025-07-09', 'payment_ref': 'BPJS', 'amount': -deposit.amount})
        self.assertEqual(deposit.state, 'todo')
        suspense = line.move_id.line_ids.filtered(lambda l: l.account_id == self.bank.suspense_account_id)
        line.move_id.with_context(skip_readonly_check=True).write({'line_ids': [Command.update(suspense.id, {'account_id': self.owed['health'].id})]})
        self.assertEqual(deposit.state, 'done')

    def test_reconciled_payment(self):
        self.owed['tax'].reconcile = True
        run = self.run_pay()
        deposit = self.deposits()['tax']
        owed = run.slip_ids.move_id
        owed.action_post()
        move = self.pay('tax', deposit.amount)
        self.assertEqual(deposit.state, 'done')
        lines = (owed | move).line_ids.filtered(lambda l: l.account_id == self.owed['tax'])
        lines.reconcile()
        self.assertEqual((deposit.state, deposit.booked_amount), ('done', deposit.amount), 'dicocokkan tidak dihitung dua kali')
        lines.remove_move_reconcile()
        self.assertEqual(deposit.state, 'done')

    def test_money_paid_before_belongs_to_another_month(self):
        """Setoran Mei yang kebetulan sama besar tidak menutup rekap Juni."""
        self.run_pay()
        deposit = self.deposits()['health']
        self.pay('health', deposit.amount, '2025-06-10')
        self.assertEqual(deposit.state, 'todo')

    def test_each_month_its_own_payment(self):
        self.run_pay()
        self.run_pay(period=(date(2025, 7, 1), date(2025, 7, 31)))
        june, july = self.deposits()['tax'], self.deposits(date(2025, 7, 1))['tax']
        june.with_user(self.accountant).proof_number = 'NTPN-1'
        june.with_user(self.accountant).action_mark_deposited()
        self.pay('tax', june.amount, '2025-08-02')      # dibukukan belakangan; bulan Juni sudah ditandai
        self.assertEqual((june.state, july.state), ('done', 'todo'))
        self.pay('tax', july.amount, '2025-08-12')
        self.assertEqual(july.state, 'done')

    def test_reversed_payment_does_not_count(self):
        self.run_pay()
        deposit = self.deposits()['health']
        move = self.pay('health', deposit.amount)
        move._reverse_moves([{'date': '2025-07-20'}]).action_post()
        self.assertEqual(deposit.state, 'todo')

    def test_shared_account_needs_the_exact_amount(self):
        owed = {**self.owed, 'labor': self.owed['health']}
        self._map_accounts(owed)
        self.run_pay()
        health, labor = self.deposits()['health'], self.deposits()['labor']
        self.pay('health', labor.amount)
        self.assertEqual((health.state, labor.state), ('todo', 'done'))
        self.pay('health', 12345)
        self.assertAlmostEqual(health.remaining, health.amount, 2, 'tidak ditebak milik siapa')

    # ------------------------------------------------------------------ ditandai sendiri
    def test_marked_by_hand_with_a_number(self):
        self.run_pay()
        deposit = self.deposits()['tax'].with_user(self.accountant)
        with self.assertRaisesRegex(UserError, 'Nomor Bukti'):
            deposit.action_mark_deposited()
        deposit.write({'proof_number': 'NTPN-99', 'paid_date': '2025-07-14'})
        deposit.action_mark_deposited()
        self.assertEqual((deposit.state, deposit.paid_date, deposit.remaining), ('done', date(2025, 7, 14), 0))
        self.assertFalse(deposit.sudo().activity_ids)
        deposit.action_unmark()
        self.assertEqual((deposit.state, len(deposit.sudo().activity_ids)), ('todo', 1))

    def test_later_correction_opens_what_is_missing(self):
        self.run_pay()
        deposit = self.deposits()['health']
        paid = deposit.amount
        deposit.proof_number = 'BPJS-1'
        deposit.action_mark_deposited()
        extra = self.run_pay(self._employee('Susulan', wage=6000000))
        self.assertEqual(extra.slip_ids.line_ids.filtered(lambda l: l.code == 'BPJS_KES_CO').slip_id.state, 'validated')
        self.assertEqual((deposit.state, len(deposit.activity_ids)), ('todo', 1))
        self.assertAlmostEqual(deposit.remaining, deposit.amount - paid, 2)

    def test_without_payable_accounts(self):
        self._map_accounts({kind: self.env['account.account'] for kind in self.owed})
        self.struct.rule_ids.with_company(self.company).write({'account_debit_id': False, 'account_credit_id': False})
        self.run_pay()
        deposit = self.deposits()['tax']
        self.assertGreater(deposit.amount, 0)
        self.assertEqual((deposit.journal_amount, deposit.state), (0, 'todo'))
        self.assertIn('akun utang', deposit.note)

    def test_figures_only_move_by_themselves(self):
        self.run_pay()
        deposit = self.deposits()['tax'].with_user(self.accountant)
        for vals in ({'state': 'done'}, {'amount': 1}, {'manual_amount': 1}, {'user_id': self.env.uid}):
            with self.assertRaises(UserError):
                deposit.write(vals)
        with self.assertRaises(AccessError):
            self.env['hcm.deposit'].with_user(self.accountant).create({'company_id': self.company.id, 'month': '2025-01-01', 'kind': 'tax'})

    # ------------------------------------------------------------------ siapa melihat apa
    def sheets(self, user):
        action = self.env['hcm.deposit'].with_user(user).search([('month', '=', '2025-06-01')]).action_export()
        file = self.env['hcm.deposit.export'].with_user(user).browse(int(action['url'].split('/')[4]))
        self.assertEqual(file.create_uid, user)
        return openpyxl.load_workbook(io.BytesIO(file.file.content)), file

    def test_receiver_sees_the_totals_not_the_people(self):
        self.run_pay()
        deposit = self.deposits()['tax'].with_user(self.accountant)
        self.assertGreater(deposit.amount, 0)
        with self.assertRaises(AccessError):
            deposit.read(['line_ids'])
        with self.assertRaises(AccessError):
            deposit.sudo().line_ids.with_user(self.accountant).read(['amount'])
        self.assertNotIn('line_ids', self.env['hcm.deposit'].with_user(self.accountant).get_view(view_type='form')['arch'])
        book, _file = self.sheets(self.accountant)
        self.assertEqual(book.sheetnames, ['Setoran'])
        self.assertNotIn('Sari', str([[c.value for c in row] for row in book['Setoran'].rows]))

    def test_payroll_downloads_the_details(self):
        self.run_pay()
        book, file = self.sheets(self.payroll_user)
        self.assertEqual(book.sheetnames, ['Setoran', 'Rincian per Karyawan'])
        self.assertIn('Sari', str([[c.value for c in row] for row in book['Rincian per Karyawan'].rows]))
        self.assertTrue(self.env['hcm.audit.log'].search_count([('action', '=', 'export_payroll'), ('employee_id', '=', self.sari.id)]))
        with self.assertRaises(AccessError):
            file.with_user(self.accountant).read(['file'])

    def test_nobody_else_sees_them(self):
        self.run_pay()
        everyone = self.env['hcm.deposit'].with_context(active_test=False)
        with self.assertRaises(AccessError):
            self.deposits()['tax'].with_user(self.staff_user).read(['amount'])
        self.assertFalse(everyone.with_user(self.staff_user).search([]))
        self.rules.deposit_user_id = self.staff_user
        self.assertEqual(len(everyone.with_user(self.staff_user).search([])), 3, 'penerima tugasnya, apa pun perannya')
        with self.assertRaises(AccessError):
            self.deposits()['tax'].with_user(self.staff_user).read(['line_ids'])

    def test_other_company_is_apart(self):
        self.run_pay()
        away = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        stranger = new_test_user(self.env, 'akuntan_lain', groups='base.group_user,account.group_account_user', company_id=away.id, company_ids=[(6, 0, away.ids)])
        self.assertFalse(self.env['hcm.deposit'].with_user(stranger).search([]))
        self.assertNotIn(stranger, self.env['hcm.policy']._for(self.company)._deposit_receiver())

    # ------------------------------------------------------------------ pengaturan
    def test_settings_move_the_open_ones(self):
        self.run_pay()
        found = self.deposits()
        found['tax'].proof_number = 'NTPN-1'
        found['tax'].action_mark_deposited()
        self.rules.write({'deposit_labor_day': 31, 'deposit_tax_day': 20, 'deposit_user_id': self.payroll_user.id})
        self.assertEqual((found['labor'].date_due, found['tax'].date_due), (date(2025, 7, 31), date(2025, 7, 15)))
        self.assertEqual((found['labor'].activity_ids.user_id, found['labor'].activity_ids.date_deadline), (self.payroll_user, date(2025, 7, 31)))
        self.assertEqual(self.env['hcm.deposit']._due_date(date(2025, 1, 1), 31), date(2025, 2, 28))

    def test_health_may_be_due_in_the_payroll_month_itself(self):
        """Perusahaan yang membayar iuran bulan berjalan: tenggatnya di bulan gajinya, sedangkan dua setoran lain tidak ikut berubah."""
        self.run_pay()
        found = self.deposits()
        self.assertEqual(found['health'].date_due, date(2025, 7, 10))
        self.rules.deposit_health_same_month = True
        self.assertEqual({k: d.date_due for k, d in found.items()}, {'health': date(2025, 6, 10), 'labor': date(2025, 7, 15), 'tax': date(2025, 7, 15)})
        self.assertEqual(found['health'].activity_ids.date_deadline, date(2025, 6, 10))
        self.assertIn('bulan yang sama', dict(self.rules._summary_lines())['Setoran BPJS dan PPh 21'])

    def test_same_month_payment_before_the_payroll_counts(self):
        """Iuran bulan berjalan dibayar tanggal 10, sebelum gajinya dihitung di akhir bulan. Pembayaran itu milik bulan ini, bukan bulan lalu."""
        self.rules.deposit_health_same_month = True
        self.run_pay()
        health = self.deposits()['health']
        self.pay('health', health.amount, day='2025-06-09')
        self.assertEqual((health.state, health.paid_date), ('done', date(2025, 6, 9)))
        labor = self.deposits()['labor']
        self.pay('labor', labor.amount, day='2025-06-09')
        self.assertEqual(labor.state, 'todo', 'setoran yang tenggatnya bulan berikutnya tetap memakai aturan lama')

    def test_receiver_falls_back_to_an_accountant(self):
        self.rules.deposit_user_id = False
        receiver = self.rules._deposit_receiver()
        self.assertTrue(receiver.has_group('account.group_account_user'))
        self.accountant.active = False
        self.rules.deposit_user_id = self.accountant
        self.assertNotEqual(self.rules._deposit_receiver(), self.accountant)

    def test_reminders_can_be_off(self):
        self.rules.deposit_task = False
        self.run_pay()
        self.assertEqual(len(self.deposits()), 3)
        self.assertFalse(self.env['mail.activity'].search([('res_model', '=', 'hcm.deposit'), ('res_id', 'in', [d.id for d in self.deposits().values()])]))

    def test_tax_borne_by_the_company(self):
        self.employee.version_id.l10n_id_tax_method = 'nett'
        run = self.run_pay(self.employee)
        deposit = self.deposits()['tax']
        self.assertGreater(deposit.amount, 0)
        self.assertEqual((deposit.company_amount, deposit.employee_amount), (deposit.amount, 0))
        self.assertAlmostEqual(deposit.amount, self.total(run.slip_ids, ('PPH21',)), 2)

    # ------------------------------------------------------------------ layar dan data lama
    def test_pay_run_opens_its_deposits(self):
        run = self.run_pay()
        self.assertEqual(run.with_user(self.payroll_user).deposit_count, 3)
        action = run.with_user(self.payroll_user).action_open_deposits()
        self.assertEqual(len(self.env['hcm.deposit'].search(action['domain'])), 3)

    def test_forms_open_for_their_readers(self):
        self.run_pay()
        for user in (self.accountant, self.payroll_user):
            form = Form(self.deposits()['tax'].with_user(user))
            form.proof_number = 'NTPN-5'
            form.save()

    def test_older_slips_are_brought_in_quietly(self):
        """Slip yang divalidasi sebelum fitur ini ada: bulan ini dan bulan lalu saja, dan yang tenggatnya sudah lewat tidak menjadi tugas."""
        today = fields.Date.context_today(self.env['hcm.deposit'])
        month = today.replace(day=1)
        run = self.run_pay(period=(month, today))
        self.run_pay()
        old = self.deposits(month)
        amount = old['labor'].amount
        run.slip_ids.move_id.line_ids.hcm_deposit_id = False
        self.env['hcm.deposit'].search([]).unlink()
        self.env['hcm.deposit']._backfill()
        self.assertFalse(self.deposits())
        new = self.deposits(month)
        self.assertAlmostEqual(new['labor'].amount, amount, 2)
        self.assertAlmostEqual(new['labor'].journal_amount, amount, 2)
        for deposit in new.values():
            self.assertEqual(bool(deposit.activity_ids), deposit.state == 'todo' and deposit.date_due >= today)
