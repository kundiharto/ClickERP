import csv
import io
from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged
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
