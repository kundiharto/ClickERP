from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax', 'zf1')
class TestTaxZeroFriction(TransactionCase):
    """NPWP salah panjang tidak boleh diam-diam menaikkan tarif; objek pajak terisi dari kebiasaan; faktur pajak tidak ganda (ZF-022/026)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.acc_pph = A.create({'code': '999401', 'name': 'Utang PPh ZF', 'account_type': 'liability_current'})
        cls.acc_exp = A.create({'code': '999406', 'name': 'Beban Jasa ZF', 'account_type': 'expense'})
        cls.acc_exp2 = A.create({'code': '999407', 'name': 'Beban Lain ZF', 'account_type': 'expense'})
        journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.env['clickerp.tax.config']._get(cls.env.company).write({'journal_id': journal.id, 'withholding_account_id': cls.acc_pph.id})
        cls.obj = cls.env.ref('clickerp_l10n_id_tax.obj_pph23_jasa_teknik')
        cls.vendor = cls.env['res.partner'].create({'name': 'Vendor ZF', 'vat': '01.234.567.8-901.234'})

    def _bill(self, partner, obj=None, fp=None, post=True):
        move = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': partner.id, 'invoice_date': date(2030, 3, 10), 'date': date(2030, 3, 10),
            'clickerp_fp_number': fp,
            'invoice_line_ids': [Command.create({'name': 'Jasa', 'quantity': 1, 'price_unit': 1000000, 'account_id': self.acc_exp.id,
                                                 'tax_ids': [Command.clear()], 'clickerp_tax_object_id': obj.id if obj else False})]})
        if post:
            move.action_post()
        return move

    def _raw_vat(self, partner, vat):
        # nilai lama/impor yang tidak lewat validasi NPWP bawaan
        self.env.cr.execute('UPDATE res_partner SET vat=%s WHERE id=%s', (vat, partner.id))
        partner.invalidate_recordset()

    def test_wrong_length_npwp_blocks_withholding(self):
        bad = self.env['res.partner'].create({'name': 'Vendor NPWP Kurang'})
        self._raw_vat(bad, '01234567890123')
        self.assertIn('14', bad.clickerp_npwp_warning or '')
        with self.assertRaisesRegex(UserError, 'NPWP'):
            self._bill(bad, self.obj)

    def test_wrong_length_npwp_ok_without_withholding(self):
        bad = self.env['res.partner'].create({'name': 'Vendor NPWP Kurang'})
        self._raw_vat(bad, '01234567890123')
        self.assertEqual(self._bill(bad).state, 'posted')

    def test_no_npwp_and_foreign_vendor_not_blocked(self):
        none = self.env['res.partner'].create({'name': 'Tanpa NPWP'})
        self.assertFalse(none.clickerp_npwp_warning)
        self.assertTrue(self._bill(none, self.obj).clickerp_withholding_ids.higher_rate)
        foreign = self.env['res.partner'].create({'name': 'Foreign Ltd', 'country_id': self.env.ref('base.sg').id})
        self._raw_vat(foreign, 'M12345')
        self.assertFalse(foreign.clickerp_npwp_warning)
        self.assertEqual(self._bill(foreign, self.obj).state, 'posted')

    def test_tax_object_defaults_from_last_bill(self):
        self._bill(self.vendor, self.obj)
        f = Form(self.env['account.move'].with_context(default_move_type='in_invoice'))
        f.partner_id = self.vendor
        with f.invoice_line_ids.new() as line:
            line.name = 'Jasa lagi'
            line.account_id = self.acc_exp
            self.assertEqual(line.clickerp_tax_object_id, self.obj)
        with f.invoice_line_ids.new() as line:
            line.name = 'Beban lain'
            line.account_id = self.acc_exp2
            self.assertFalse(line.clickerp_tax_object_id)

    def test_duplicate_tax_invoice_number_blocked(self):
        self._bill(self.vendor, fp='0100250000000099')
        with self.assertRaisesRegex(UserError, 'Faktur Pajak'):
            self._bill(self.vendor, fp='010.025.0000000099')
        other = self.env['res.partner'].create({'name': 'Vendor Lain'})
        self.assertEqual(self._bill(other, fp='0100250000000099').state, 'posted')

    def test_accounting_user_can_read_contact_with_nik(self):
        """NIK dibatasi ketika modul duplikat kontak terpasang; status NPWP tetap harus terbaca oleh staf akuntansi."""
        person = self.env['res.partner'].create({'name': 'Orang ZF', 'clickerp_nik': '3171234567890009'})
        user = self.env['res.users'].create({'name': 'Staf ZF', 'login': 'staf_zf_npwp', 'group_ids': [
            Command.set([self.env.ref('base.group_user').id, self.env.ref('account.group_account_invoice').id])]})
        self.env.invalidate_all()
        seen = person.with_user(user)
        self.assertTrue(seen.clickerp_has_npwp)
        self.assertFalse(seen.clickerp_npwp_warning)
