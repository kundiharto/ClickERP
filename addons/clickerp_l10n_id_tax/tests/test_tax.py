from datetime import date
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestIdTax(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.company = cls.env.company
        cls.acc_pph = A.create({'code': '999301', 'name': 'Utang PPh Uji', 'account_type': 'liability_current'})
        cls.acc_out = A.create({'code': '999302', 'name': 'PPN Keluaran Uji', 'account_type': 'liability_current'})
        cls.acc_in = A.create({'code': '999303', 'name': 'PPN Masukan Uji', 'account_type': 'asset_current'})
        cls.acc_pay = A.create({'code': '999304', 'name': 'Utang PPN Uji', 'account_type': 'liability_current'})
        cls.acc_over = A.create({'code': '999305', 'name': 'PPN Lebih Bayar Uji', 'account_type': 'asset_current'})
        cls.acc_exp = A.create({'code': '999306', 'name': 'Beban Jasa Uji', 'account_type': 'expense'})
        cls.acc_rev = A.create({'code': '999307', 'name': 'Pendapatan Uji', 'account_type': 'income'})
        cls.journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.company.id)], limit=1)
        cls.conf = cls.env['clickerp.tax.config']._get(cls.company)
        cls.conf.write({'journal_id': cls.journal.id, 'withholding_account_id': cls.acc_pph.id, 'ppn_output_account_id': cls.acc_out.id,
                        'ppn_input_account_id': cls.acc_in.id, 'ppn_payable_account_id': cls.acc_pay.id, 'ppn_overpaid_account_id': cls.acc_over.id})
        Tax = cls.env['account.tax']
        cls.tax_sale = Tax.create({'name': 'PPN Jual Uji', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'ppn'})
        cls.tax_buy = Tax.create({'name': 'PPN Beli Uji', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'purchase', 'clickerp_ppn_kind': 'ppn'})
        cls.tax_wapu = Tax.create({'name': 'WAPU Uji', 'amount': -11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'collected'})
        P = cls.env['res.partner']
        cls.v_npwp = P.create({'name': 'Vendor Ber-NPWP', 'vat': '01.234.567.8-901.234'})
        cls.v_none = P.create({'name': 'Vendor Tanpa NPWP'})
        cls.v_nik = P.create({'name': 'Vendor NIK', 'clickerp_nik': '3171234567890001'})
        cls.customer = P.create({'name': 'Pelanggan Uji', 'vat': '0987654321098765'})

    # ------------------------------------------------------------------ helpers
    def _att_bytes(self, att):
        raw = att.raw
        return raw.content if hasattr(raw, 'content') else raw

    def o(self, xid):
        return self.env.ref('clickerp_l10n_id_tax.obj_' + xid)

    def _bill(self, partner, lines, day=date(2030, 3, 10), post=True, taxes=None, fp=None, credit=None):
        move = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': partner.id, 'invoice_date': day, 'date': day,
            'clickerp_fp_number': fp, **({'clickerp_credit_status': credit} if credit else {}),
            'invoice_line_ids': [Command.create({'name': 'Jasa', 'quantity': 1, 'price_unit': amt, 'account_id': self.acc_exp.id,
                                                 'tax_ids': [Command.set(taxes.ids)] if taxes else [Command.clear()],
                                                 'clickerp_tax_object_id': obj.id if obj else False}) for amt, obj in lines]})
        if post:
            move.action_post()
        return move

    def _invoice(self, amount, day, taxes=None, partner=None, fp=None):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': (partner or self.customer).id, 'invoice_date': day, 'date': day,
            'clickerp_fp_number': fp,
            'invoice_line_ids': [Command.create({'name': 'Jual', 'quantity': 1, 'price_unit': amount, 'account_id': self.acc_rev.id,
                                                 'tax_ids': [Command.set((taxes or self.tax_sale).ids)]})]})
        move.action_post()
        return move

    # ------------------------------------------------------------------ master & partner
    def test_01_partner_npwp(self):
        self.assertEqual(self.v_npwp.clickerp_npwp, '0123456789012340'[:0] + '0' + '012345678901234')
        self.assertTrue(self.v_npwp.clickerp_has_npwp)
        self.assertEqual(self.v_npwp.clickerp_nitku, self.v_npwp.clickerp_npwp + '000000')
        self.assertFalse(self.v_none.clickerp_has_npwp)
        self.assertEqual(self.v_nik.clickerp_npwp, '3171234567890001')
        with self.assertRaises(ValidationError):
            self.v_none.clickerp_nik = '123'

    def test_02_seed_objects(self):
        self.assertEqual(self.o('pph23_jasa_teknik').rate_no_npwp, 4)
        self.assertEqual(self.o('pph23_dividen').rate, 15)
        self.assertTrue(self.env['clickerp.tax.object'].search_count([('kind', '=', 'pph4a2')]))

    # ------------------------------------------------------------------ pemotongan
    def test_10_pph23_with_npwp(self):
        bill = self._bill(self.v_npwp, [(10_000_000, self.o('pph23_jasa_teknik'))])
        wh = bill.clickerp_withholding_ids
        self.assertEqual(len(wh), 1)
        self.assertEqual((wh.dpp, wh.rate, wh.amount), (10_000_000, 2.0, 200_000))
        self.assertFalse(wh.higher_rate)
        self.assertEqual(wh.state, 'draft')
        self.assertEqual(wh.tax_move_id.state, 'posted')
        credit = wh.tax_move_id.line_ids.filtered(lambda l: l.credit)
        self.assertEqual(credit.account_id, self.acc_pph)
        self.assertEqual(credit.credit, 200_000)
        self.assertEqual(bill.amount_residual, 9_800_000)  # utang usaha berkurang oleh potongan

    def test_11_pph23_without_npwp_double_rate(self):
        bill = self._bill(self.v_none, [(10_000_000, self.o('pph23_jasa_teknik'))])
        wh = bill.clickerp_withholding_ids
        self.assertEqual((wh.rate, wh.amount), (4.0, 400_000))
        self.assertTrue(wh.higher_rate)
        self.assertEqual(bill.amount_residual, 9_600_000)

    def test_12_nik_counts_as_npwp(self):
        wh = self._bill(self.v_nik, [(1_000_000, self.o('pph23_jasa_teknik'))]).clickerp_withholding_ids
        self.assertEqual(wh.rate, 2.0)

    def test_13_pph23_royalty_15_and_30(self):
        a = self._bill(self.v_npwp, [(1_000_000, self.o('pph23_royalti'))]).clickerp_withholding_ids
        b = self._bill(self.v_none, [(1_000_000, self.o('pph23_royalti'))]).clickerp_withholding_ids
        self.assertEqual((a.amount, b.amount), (150_000, 300_000))

    def test_14_pph21_tenaga_ahli_dpp_50(self):
        a = self._bill(self.v_npwp, [(10_000_000, self.o('pph21_tenaga_ahli'))]).clickerp_withholding_ids
        b = self._bill(self.v_none, [(10_000_000, self.o('pph21_tenaga_ahli'))]).clickerp_withholding_ids
        self.assertEqual((a.dpp, a.amount), (5_000_000, 250_000))
        self.assertEqual((b.rate, b.amount), (6.0, 300_000))

    def test_15_pph22_and_final_4a2(self):
        w22 = self._bill(self.v_npwp, [(20_000_000, self.o('pph22_pemungut_barang'))]).clickerp_withholding_ids
        self.assertEqual(w22.amount, 300_000)
        w4 = self._bill(self.v_none, [(100_000_000, self.o('pph4a2_konstruksi_besar'))]).clickerp_withholding_ids
        self.assertEqual((w4.rate, w4.amount), (2.65, 2_650_000))  # final: tidak ada tarif lebih tinggi
        self.assertFalse(w4.higher_rate)
        wsewa = self._bill(self.v_npwp, [(50_000_000, self.o('pph4a2_sewa_tanah'))]).clickerp_withholding_ids
        self.assertEqual(wsewa.amount, 5_000_000)

    def test_16_multiple_objects_and_lines_per_bill(self):
        bill = self._bill(self.v_npwp, [(1_000_000, self.o('pph23_jasa_teknik')), (2_000_000, self.o('pph23_jasa_teknik')),
                                        (4_000_000, self.o('pph23_royalti')), (500_000, None)])
        whs = bill.clickerp_withholding_ids
        self.assertEqual(len(whs), 2)
        self.assertEqual(sorted(whs.mapped('amount')), [60_000, 600_000])
        self.assertEqual(bill.clickerp_withholding_count, 2)

    def test_17_no_object_no_withholding(self):
        bill = self._bill(self.v_npwp, [(1_000_000, None)])
        self.assertFalse(bill.clickerp_withholding_ids)
        self.assertEqual(bill.amount_residual, 1_000_000)

    def test_18_withholding_is_idempotent_on_repost(self):
        bill = self._bill(self.v_npwp, [(10_000_000, self.o('pph23_jasa_teknik'))])
        bill._clickerp_create_withholdings()
        self.assertEqual(len(bill.clickerp_withholding_ids), 1)
        bill.button_draft()
        self.assertEqual(bill.clickerp_withholding_ids.state, 'cancel')
        self.assertEqual(bill.clickerp_withholding_ids.tax_move_id.state, 'cancel')
        bill.action_post()
        active = bill.clickerp_withholding_ids.filtered(lambda w: w.state != 'cancel')
        self.assertEqual(len(active), 1)
        self.assertEqual(bill.amount_residual, 9_800_000)

    def test_19_issue_number_cancel_and_block_draft(self):
        bill = self._bill(self.v_npwp, [(10_000_000, self.o('pph23_jasa_teknik'))])
        wh = bill.clickerp_withholding_ids
        self.assertEqual(wh.name, '/')
        wh.action_issue()
        self.assertEqual(wh.state, 'issued')
        self.assertRegex(wh.name, r'^BP/\d{4}/\d{2}/\d{5}$')
        self.assertEqual(wh.period_label, '03/2030')
        with self.assertRaises(UserError):
            bill.button_draft()
        with self.assertRaises(UserError):
            wh.unlink()
        wh.action_cancel()
        self.assertEqual(wh.state, 'cancel')
        self.assertEqual(bill.amount_residual, 10_000_000)
        bill.button_draft()  # sekarang boleh

    def test_20_manual_withholding_without_bill(self):
        wh = self.env['clickerp.tax.withholding'].create({
            'partner_id': self.v_none.id, 'tax_object_id': self.o('pph23_jasa_konsultan').id, 'gross': 5_000_000})
        self.assertEqual(wh.amount, 200_000)
        self.assertFalse(wh.tax_move_id)
        wh.action_issue()
        wh.action_cancel()

    def test_21_missing_account_blocks_with_clear_message(self):
        self.conf.withholding_account_id = False
        with self.assertRaisesRegex(UserError, 'Akun'):
            self._bill(self.v_npwp, [(1_000_000, self.o('pph23_jasa_teknik'))])
        self.conf.withholding_account_id = self.acc_pph

    def test_22_object_specific_account(self):
        other = self.env['account.account'].create({'code': '999399', 'name': 'Utang PPh 23 Uji', 'account_type': 'liability_current'})
        obj = self.o('pph23_jasa_teknik')
        obj.with_company(self.company).payable_account_id = other
        wh = self._bill(self.v_npwp, [(1_000_000, obj)]).clickerp_withholding_ids
        self.assertEqual(wh.tax_move_id.line_ids.filtered(lambda l: l.credit).account_id, other)
        obj.with_company(self.company).payable_account_id = False

    # ------------------------------------------------------------------ PPN masa
    def _period(self, year, month):
        return self.env['clickerp.tax.vat.period'].create({'year': year, 'month': str(month)})

    def test_30_vat_period_compute(self):
        self._invoice(100_000_000, date(2031, 5, 5), fp='04002500000000001')
        self._bill(self.v_npwp, [(40_000_000, None)], day=date(2031, 5, 6), taxes=self.tax_buy, fp='0100250000000099')
        self._bill(self.v_npwp, [(10_000_000, None)], day=date(2031, 5, 7), taxes=self.tax_buy, fp='0100250000000098', credit='not_creditable')
        self._bill(self.v_none, [(10_000_000, None)], day=date(2031, 5, 8), taxes=self.tax_buy)  # tanpa faktur
        self._invoice(50_000_000, date(2031, 6, 1))  # masa lain
        p = self._period(2031, 5)
        p.action_compute()
        self.assertEqual(len(p.line_ids), 4)
        self.assertEqual((p.out_dpp, p.out_vat), (100_000_000, 11_000_000))
        self.assertEqual(p.in_vat_creditable, 4_400_000)
        self.assertEqual(p.in_vat_not_creditable, 2_200_000)  # 1,1 jt dikecualikan + 1,1 jt tanpa faktur
        self.assertEqual((p.underpaid, p.overpaid), (6_600_000, 0))
        self.assertEqual(p.issue_count, 1)  # hanya faktur masukan tanpa nomor & tanpa NPWP
        again = p.net
        p.action_compute()
        self.assertEqual(p.net, again)  # penghitungan ulang idempoten
        self.assertEqual(len(p.line_ids), 4)

    def test_31_fp_date_moves_period_and_credit_note(self):
        inv = self._invoice(10_000_000, date(2032, 1, 30), fp='04002500000000007')
        inv.clickerp_fp_date = date(2032, 2, 2)
        self.assertFalse(self._period(2032, 1).action_compute() and self.env['clickerp.tax.vat.period'].search([('year', '=', 2032), ('month', '=', '1')]).line_ids)
        feb = self._period(2032, 2)
        feb.action_compute()
        self.assertEqual(feb.out_vat, 1_100_000)
        cn = inv._reverse_moves([{'invoice_date': date(2032, 2, 20), 'date': date(2032, 2, 20)}])
        cn.clickerp_fp_number = '04002500000000008'
        cn.action_post()
        feb.action_compute()
        self.assertEqual(feb.out_vat, 0.0)  # retur mengurangi PPN keluaran

    def test_32_collected_vat_excluded_from_settlement(self):
        self._invoice(100_000_000, date(2033, 4, 5), taxes=self.tax_sale | self.tax_wapu, fp='03002500000000001')
        p = self._period(2033, 4)
        p.action_compute()
        self.assertEqual(p.out_vat, 11_000_000)
        self.assertEqual(p.out_collected, 11_000_000)
        self.assertEqual(p.net, 0.0)

    def test_33_close_creates_balanced_move_and_is_idempotent(self):
        self._invoice(100_000_000, date(2034, 1, 5), fp='04002500000000001')
        self._bill(self.v_npwp, [(40_000_000, None)], day=date(2034, 1, 6), taxes=self.tax_buy, fp='0100250000000099')
        p = self._period(2034, 1)
        p.action_close()
        self.assertEqual(p.state, 'closed')
        move = p.move_id
        self.assertEqual(move.state, 'posted')
        self.assertEqual(sum(move.line_ids.mapped('debit')), sum(move.line_ids.mapped('credit')))
        by_acc = {l.account_id: l.balance for l in move.line_ids}
        self.assertEqual(by_acc[self.acc_out], 11_000_000)
        self.assertEqual(by_acc[self.acc_in], -4_400_000)
        self.assertEqual(by_acc[self.acc_pay], -6_600_000)
        count = self.env['account.move'].search_count([('ref', 'like', 'Penutupan Masa PPN 01/2034')])
        p.action_close()  # kedua kali: tidak membuat jurnal baru
        self.assertEqual(self.env['account.move'].search_count([('ref', 'like', 'Penutupan Masa PPN 01/2034')]), count)
        self.assertEqual(p.move_id, move)
        with self.assertRaises(UserError):
            p.action_compute()
        with self.assertRaises(UserError):
            p.unlink()

    def test_34_overpaid_compensation_to_next_period(self):
        self._invoice(10_000_000, date(2035, 1, 5), fp='04002500000000001')
        self._bill(self.v_npwp, [(60_000_000, None)], day=date(2035, 1, 6), taxes=self.tax_buy, fp='0100250000000099')
        jan = self._period(2035, 1)
        feb = self._period(2035, 2)
        with self.assertRaises(UserError):  # Februari tidak boleh ditutup sebelum Januari
            feb.action_close()
        jan.action_close()
        self.assertEqual(jan.overpaid, 5_500_000)  # 6,6 jt masukan - 1,1 jt keluaran
        self.assertEqual(jan.move_id.line_ids.filtered(lambda l: l.account_id == self.acc_over).debit, 5_500_000)
        self._invoice(100_000_000, date(2035, 2, 5), fp='04002500000000002')
        feb.action_close()
        self.assertEqual(feb.carry_in, 5_500_000)
        self.assertEqual(feb.underpaid, 11_000_000 - 5_500_000)
        self.assertEqual(sum(feb.move_id.line_ids.mapped('debit')), sum(feb.move_id.line_ids.mapped('credit')))
        # buka kembali hanya dari yang terakhir
        with self.assertRaises(UserError):
            jan.action_reopen()
        feb.action_reopen()
        self.assertEqual(feb.state, 'draft')
        self.assertEqual(feb.move_id.state, 'cancel')
        jan.action_reopen()
        self.assertEqual(jan.state, 'draft')

    def test_35_refund_option_not_carried(self):
        self._bill(self.v_npwp, [(60_000_000, None)], day=date(2036, 1, 6), taxes=self.tax_buy, fp='0100250000000099')
        jan = self._period(2036, 1)
        jan.overpaid_action = 'refund'
        jan.action_close()
        feb = self._period(2036, 2)
        feb.action_compute()
        self.assertEqual(feb.carry_in, 0.0)

    # ------------------------------------------------------------------ PPN yang sudah dihitung di masa tertutup
    def _closed_january(self, year, **bill):
        """Tagihan ber-PPN 1,1 juta yang dihitung di Januari, lalu Januarinya ditutup."""
        move = self._bill(self.v_npwp, [(10_000_000, None)], day=date(year, 1, 20), taxes=self.tax_buy, **{'fp': '0100250000000077', **bill})
        jan = self._period(year, 1)
        self._close(jan)
        return move, jan

    def _close(self, period, reason='Nomor fakturnya menyusul'):
        """Menutup masa seperti di layar: alasannya diisi bila diminta."""
        action = period.action_close()
        if period.state == 'draft':
            wizard = self.env[action['res_model']].browse(action['res_id'])
            wizard.reason = reason
            wizard.action_confirm()
        self.assertEqual(period.state, 'closed')

    def test_36_credited_tax_invoice_cannot_move_to_another_period(self):
        bill, jan = self._closed_january(2041)
        self.assertEqual(jan.in_vat_creditable, 1_100_000)
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2041'):
            bill.clickerp_fp_date = date(2041, 2, 3)
        bill.clickerp_fp_date = date(2041, 1, 25)       # masih di masa yang sama
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2041'):
            bill.clickerp_credit_status = 'not_creditable'
        jan.action_reopen()
        bill.clickerp_fp_date = date(2041, 2, 3)
        jan.action_compute()
        self.assertEqual(jan.in_vat_creditable, 0.0)

    def test_37_credited_bill_is_never_counted_twice(self):
        bill, jan = self._closed_january(2042)
        with patch.object(self.registry['account.move'], '_clickerp_check_reported'):   # dikembalikan ke draf sebelum pengaman ini ada
            bill.button_draft()
        bill.write({'name': False, 'invoice_date': date(2042, 2, 5), 'date': date(2042, 2, 5)})
        bill.action_post()
        self.assertEqual(bill.date, date(2042, 2, 5))
        feb = self._period(2042, 2)
        feb.action_compute()
        self.assertFalse(feb.line_ids.filtered(lambda l: l.move_id == bill))
        self.assertEqual(feb.in_vat_creditable, 0.0)
        note = str(feb.message_ids[:1].body)
        self.assertIn(bill.name, note)
        self.assertIn(jan.name, note)

    def test_38_late_tax_invoice_is_still_credited_once_it_arrives(self):
        bill, jan = self._closed_january(2043, fp=None)
        self.assertEqual((jan.in_vat_creditable, jan.in_vat_not_creditable), (0.0, 1_100_000))
        bill.write({'clickerp_fp_number': '0100250000000078', 'clickerp_fp_date': date(2043, 2, 4)})
        feb = self._period(2043, 2)
        feb.action_compute()
        self.assertEqual(feb.in_vat_creditable, 1_100_000)

    def test_39_reported_sale_cannot_move_either(self):
        inv = self._invoice(10_000_000, date(2044, 1, 9), fp='04002500000000044')
        self._period(2044, 1).action_close()
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2044'):
            inv.clickerp_fp_date = date(2044, 2, 1)

    # ------------------------------------------------------------------ dokumen baru di masa yang sudah ditutup
    def test_43_late_invoice_is_refused_until_the_period_reopens(self):
        jan = self._period(2045, 1)
        self._close(jan)
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2045'), self.cr.savepoint():
            self._invoice(10_000_000, date(2045, 1, 15))
        self.assertEqual(self._invoice(10_000_000, date(2045, 2, 1)).state, 'posted')   # masa yang masih terbuka
        jan.action_reopen()
        inv = self._invoice(10_000_000, date(2045, 1, 15))
        jan.action_compute()
        self.assertEqual(jan.line_ids.move_id, inv)

    def test_44_only_documents_that_count_are_refused(self):
        jan = self._period(2046, 1)
        self._close(jan)
        day = date(2046, 1, 15)
        plain = self.env['account.tax'].create({'name': 'Bukan PPN Uji', 'amount': 1, 'amount_type': 'percent', 'type_tax_use': 'sale'})
        self.assertEqual(self._invoice(1_000_000, day, taxes=plain).state, 'posted')
        self.assertEqual(self._bill(self.v_npwp, [(1_000_000, None)], day=day).state, 'posted')
        self.assertEqual(self._bill(self.v_npwp, [(1_000_000, None)], day=day, taxes=self.tax_buy, credit='not_creditable').state, 'posted')
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2046'), self.cr.savepoint():
            self._bill(self.v_npwp, [(1_000_000, None)], day=day, taxes=self.tax_buy, fp='0100250000000046')
        late = self._bill(self.v_npwp, [(1_000_000, None)], day=day, taxes=self.tax_buy, fp='0100250000000046', post=False)
        late.clickerp_fp_date = date(2046, 2, 3)      # dikreditkan di masa yang masih terbuka
        late.action_post()
        self.assertEqual(late.state, 'posted')

    def test_45_reported_document_cannot_go_back_to_draft(self):
        inv = self._invoice(10_000_000, date(2047, 1, 9), fp='04002500000000047')
        jan = self._period(2047, 1)
        self._close(jan)
        for action in (inv.button_draft, inv.button_cancel):
            with self.assertRaisesRegex(UserError, 'Masa PPN 01/2047'), self.cr.savepoint():
                action()
            self.assertEqual(inv.state, 'posted')
        jan.action_reopen()
        inv._clickerp_fp_withdraw('replaced')        # Faktur Pajaknya sudah dibuat, jadi keadaannya di Coretax harus dijawab
        self.assertEqual(inv.state, 'draft')

    def test_46_uncredited_bill_can_still_be_corrected(self):
        bill, jan = self._closed_january(2048, fp=None)
        bill.button_draft()
        bill.ref = 'Dibetulkan'
        bill.action_post()
        self.assertEqual((bill.state, jan.state), ('posted', 'closed'))

    def test_47_posted_document_cannot_slip_into_a_closed_period(self):
        inv = self._invoice(10_000_000, date(2049, 2, 9), fp='04002500000000049')
        jan = self._period(2049, 1)
        self._close(jan)
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2049'), self.cr.savepoint():
            inv.clickerp_fp_date = date(2049, 1, 31)
        bill = self._bill(self.v_npwp, [(1_000_000, None)], day=date(2049, 1, 15), taxes=self.tax_buy, fp='0100250000000049', credit='not_creditable')
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2049'), self.cr.savepoint():
            bill.clickerp_credit_status = 'creditable'

    def test_48_guard_works_for_people_without_tax_access(self):
        self._close(self._period(2050, 1))
        clerk = self._user('penagih_uji', ['base.group_user', 'account.group_account_invoice'])
        draft = self._bill(self.v_npwp, [(1_000_000, None)], day=date(2050, 1, 15), taxes=self.tax_buy, fp='0100250000000050', post=False)
        with self.assertRaisesRegex(UserError, 'Masa PPN 01/2050'):
            draft.with_user(clerk).action_post()

    def test_49_closing_with_problems_needs_a_reason(self):
        self._invoice(10_000_000, date(2051, 1, 9), fp='04002500000000051')
        jan = self._period(2051, 1)
        self.assertIs(jan.action_close(), True)      # tanpa masalah: langsung tertutup
        self.assertEqual(jan.state, 'closed')
        self._invoice(10_000_000, date(2051, 2, 9))
        self._invoice(10_000_000, date(2051, 2, 10), partner=self.v_none)
        feb = self._period(2051, 2)
        action = feb.action_close()
        self.assertEqual((feb.state, feb.move_id.id), ('draft', False))
        wizard = self.env[action['res_model']].browse(action['res_id'])
        self.assertEqual(wizard.issue_count, 2)
        self.assertIn('2 × Nomor Faktur Pajak kosong', wizard.issue_summary)
        self.assertIn('1 × Lawan transaksi tanpa NPWP/NIK', wizard.issue_summary)
        Form(wizard).save()       # “Lihat Fakturnya” menyimpan dialognya dulu, jadi alasan yang masih kosong tidak boleh menahannya
        self.assertEqual(self.env['clickerp.tax.vat.line'].search(wizard.action_view_issues()['domain']), feb.line_ids)
        for reason in (False, '   '):
            wizard.reason = reason
            with self.assertRaisesRegex(UserError, 'alasan'):
                wizard.action_confirm()
        wizard.reason = 'Nomor menyusul dari Coretax'
        wizard.action_confirm()
        self.assertEqual((feb.state, feb.close_reason), ('closed', 'Nomor menyusul dari Coretax'))
        self.assertIn('Nomor menyusul dari Coretax', str(feb.message_ids[:1].body))
        feb.action_reopen()
        self.assertFalse(feb.close_reason)
        self.assertEqual(feb.action_close()['res_model'], wizard._name)     # ditanya lagi, bukan memakai alasan lama

    # ------------------------------------------------------------------ laporan
    def test_40_reports_and_exports(self):
        bill = self._bill(self.v_npwp, [(10_000_000, self.o('pph23_jasa_teknik'))], day=date(2037, 3, 10))
        bill.clickerp_withholding_ids.action_issue()
        self._bill(self.v_none, [(10_000_000, self.o('pph21_tenaga_ahli'))], day=date(2037, 3, 11)).clickerp_withholding_ids.action_issue()
        self._bill(self.v_none, [(1_000_000, self.o('pph23_royalti'))], day=date(2037, 3, 12))  # draf
        wiz = self.env['clickerp.tax.report.wizard'].create({'date_from': date(2037, 3, 1), 'date_to': date(2037, 3, 31)})
        self.assertEqual(len(wiz._withholdings()), 2)
        wiz.include_draft = True
        self.assertEqual(len(wiz._withholdings()), 3)
        wiz.include_draft = False
        recap = dict((k, (d, p, n)) for k, d, p, n in wiz.recap_by_kind())
        self.assertEqual(recap['PPh Pasal 23'][1], 200_000)
        self.assertEqual(recap['PPh Pasal 21 (bukan pegawai)'][1], 300_000)
        wiz.kind = 'pph23'
        self.assertEqual(len(wiz._withholdings()), 1)
        wiz.kind = False
        xlsx = wiz.action_export_xlsx()
        csv = wiz.action_export_csv()
        for act, magic in ((xlsx, b'PK'), (csv, b'\xef\xbb\xbf')):
            att = self.env['ir.attachment'].browse(int(act['url'].split('/')[3].split('?')[0]))
            self.assertTrue(self._att_bytes(att).startswith(magic))
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_l10n_id_tax.report_withholding_list', wiz.ids)[0]
        self.assertIn(b'Daftar Bukti Potong', html)
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_l10n_id_tax.report_pph_recap', wiz.ids)[0]
        self.assertIn(b'Rekap PPh', html)
        wh = bill.clickerp_withholding_ids
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_l10n_id_tax.report_withholding', wh.ids)[0]
        self.assertIn(wh.name.encode(), html)

    def test_41_vat_period_exports(self):
        self._invoice(100_000_000, date(2038, 1, 5), fp='04002500000000001')
        p = self._period(2038, 1)
        p.action_compute()
        for act in (p.action_export_xlsx(), p.action_export_csv()):
            att = self.env['ir.attachment'].browse(int(act['url'].split('/')[3].split('?')[0]))
            self.assertTrue(self._att_bytes(att))
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_l10n_id_tax.report_vat_period', p.ids)[0]
        self.assertIn(b'Masa PPN 01/2038', html)

    def test_42_fp_number_validation(self):
        inv = self._invoice(1_000_000, date(2039, 1, 5))
        with self.assertRaises(ValidationError):
            inv.clickerp_fp_number = '123'
        inv.clickerp_fp_number = '04.002-25.00000001'

    # ------------------------------------------------------------------ izin & isolasi
    def _user(self, login, groups, company=None):
        company = company or self.company
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set([self.env.ref(g).id for g in groups])]})

    def test_50_permissions(self):
        bill = self._bill(self.v_npwp, [(1_000_000, self.o('pph23_jasa_teknik'))])
        wh = bill.clickerp_withholding_ids
        tax_user = self._user('pajak_user', ['base.group_user', 'clickerp_l10n_id_tax.group_tax_user'])
        plain = self._user('bukan_pajak', ['base.group_user'])
        self.assertEqual(wh.with_user(tax_user).name, '/')
        with self.assertRaises(AccessError):
            wh.with_user(plain).read(['name'])
        with self.assertRaises(AccessError):
            self.env['clickerp.tax.object'].with_user(tax_user).create({'name': 'X', 'kind': 'pph23', 'rate': 1})
        p = self.env['clickerp.tax.vat.period'].with_user(tax_user).create({'year': 2040, 'month': '1'})
        with self.assertRaises(UserError):  # Akuntan Pajak tidak boleh menutup masa
            p.action_close()
        mgr = self._user('pajak_mgr', ['base.group_user', 'clickerp_l10n_id_tax.group_tax_manager'])
        self.assertTrue(self.env['clickerp.tax.object'].with_user(mgr).create({'name': 'X', 'kind': 'pph23', 'rate': 1}))
        p.with_user(mgr).action_close()
        self.assertEqual(p.state, 'closed')

    def test_51_company_isolation(self):
        company_b = self.env['res.company'].create({'name': 'PT Cabang B Uji'})
        wh_a = self.env['clickerp.tax.withholding'].create({'partner_id': self.v_npwp.id, 'tax_object_id': self.o('pph23_jasa_teknik').id, 'gross': 1})
        wh_b = self.env['clickerp.tax.withholding'].create({'company_id': company_b.id, 'partner_id': self.v_npwp.id,
                                                            'tax_object_id': self.o('pph23_jasa_teknik').id, 'gross': 1})
        per_b = self.env['clickerp.tax.vat.period'].create({'company_id': company_b.id, 'year': 2041, 'month': '1'})
        user_a = self._user('pajak_a', ['base.group_user', 'clickerp_l10n_id_tax.group_tax_user'])
        self.assertIn(wh_a, self.env['clickerp.tax.withholding'].with_user(user_a).search([]))
        self.assertNotIn(wh_b, self.env['clickerp.tax.withholding'].with_user(user_a).search([]))
        self.assertNotIn(per_b, self.env['clickerp.tax.vat.period'].with_user(user_a).search([]))
        with self.assertRaises(AccessError):
            wh_b.with_user(user_a).read(['name'])
        self.assertNotEqual(self.env['clickerp.tax.config']._get(company_b), self.conf)

    def test_52_roles_have_distinct_groups(self):
        self.assertTrue(self.env.ref('clickerp_l10n_id_tax.group_tax_manager').implied_ids.filtered(
            lambda g: g == self.env.ref('clickerp_l10n_id_tax.group_tax_user')))
