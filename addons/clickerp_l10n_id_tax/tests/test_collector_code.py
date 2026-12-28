from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestCollectorCode(TransactionCase):
    """Pajak pemungut dengan kode selain 02/03 menghasilkan Faktur Pajak yang harus diganti."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.acc_rev = cls.env['account.account'].create({'code': '999317', 'name': 'Pendapatan Pemungut Uji', 'account_type': 'income'})
        Tax = cls.env['account.tax']
        cls.tax_sale = Tax.create({'name': 'PPN Jual Uji P', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'ppn'})
        cls.tax_wapu = Tax.create({'name': 'WAPU Uji P', 'amount': -11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'collected'})
        cls.customer = cls.env['res.partner'].create({'name': 'Rumah Sakit Uji', 'is_company': True, 'vat': '0987654321098765'})

    def _draft(self, taxes):
        return self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.customer.id,
            'invoice_line_ids': [Command.create({'name': 'Jual', 'quantity': 1, 'price_unit': 1000, 'account_id': self.acc_rev.id, 'tax_ids': [Command.set(taxes.ids)]})]})

    def test_warned_until_the_code_fits(self):
        move = self._draft(self.tax_sale | self.tax_wapu)
        self.assertEqual(move.l10n_id_kode_transaksi, '04')
        self.assertTrue(move.clickerp_collector_code)
        move.l10n_id_kode_transaksi = '02'
        self.assertFalse(move.clickerp_collector_code)
        self.assertFalse(self._draft(self.tax_sale).clickerp_collector_code, 'pajak biasa tidak diperingatkan')

    def test_group_tax_is_recognised(self):
        group = self.env['account.tax'].create({'name': 'Grup WAPU', 'amount_type': 'group', 'amount': 0, 'type_tax_use': 'sale',
                                                'children_tax_ids': [Command.set((self.tax_sale | self.tax_wapu).ids)]})
        self.assertTrue(self._draft(group).clickerp_collector_code)

    def test_one_click_sets_the_invoice_and_the_customer(self):
        contact = self.env['res.partner'].create({'name': 'Bagian Pengadaan', 'parent_id': self.customer.id})
        move = self._draft(self.tax_sale | self.tax_wapu)
        move.partner_id = contact
        move.with_context(collector_code='02').action_set_collector_code()
        self.assertEqual((move.l10n_id_kode_transaksi, self.customer.l10n_id_kode_transaksi), ('02', '02'))
        self.assertFalse(move.clickerp_collector_code)
        again = self._draft(self.tax_sale | self.tax_wapu)
        self.assertEqual(again.l10n_id_kode_transaksi, '02', 'faktur berikutnya langsung benar')
        with self.assertRaises(UserError):
            again.with_context(collector_code='04').action_set_collector_code()

    def test_after_posting(self):
        move = self._draft(self.tax_sale | self.tax_wapu)
        move.action_post()
        self.assertTrue(move.clickerp_collector_code)
        move.with_context(collector_code='03').action_set_collector_code()
        self.assertEqual(move.l10n_id_kode_transaksi, '03')
        late = self._draft(self.tax_sale | self.tax_wapu)
        late.l10n_id_kode_transaksi = '04'
        late.clickerp_fp_number = '0400012345678901'
        late.action_post()
        with self.assertRaisesRegex(UserError, 'Coretax'):
            late.with_context(collector_code='03').action_set_collector_code()

    def test_shown_on_the_form(self):
        with Form(self._draft(self.tax_sale | self.tax_wapu)) as form:
            self.assertTrue(form.clickerp_collector_code)
