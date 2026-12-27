from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

D = date(2032, 3, 10)


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile')
class TestBankReconcile(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.St = cls.env['account.bank.statement.line']
        cls.expense = cls.env['account.account'].search([('account_type', '=', 'expense')], limit=1)
        cls.cust = cls.env['res.partner'].create({'name': 'Pelanggan Rekon'})
        cls.vend = cls.env['res.partner'].create({'name': 'Pemasok Rekon'})

    # ------------------------------------------------------------------ data
    def _inv(self, amount, move_type='out_invoice', partner=None):
        m = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (partner or (self.cust if move_type == 'out_invoice' else self.vend)).id,
            'invoice_date': D, 'invoice_date_due': D, 'date': D,
            'invoice_line_ids': [(0, 0, {'name': 'Barang', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _st(self, amount, label='Transfer', partner=None):
        return self.St.create({'journal_id': self.journal.id, 'date': D, 'payment_ref': label, 'amount': amount,
                               'partner_id': partner.id if partner else False})

    def _recv(self, inv):
        return inv.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable'))

    # ------------------------------------------------------------------ saran
    def test_suggestions_rank_label_amount_and_partner(self):
        inv = self._inv(1234000)
        other = self._inv(1234000, partner=self.env['res.partner'].create({'name': 'Mitra Lain'}))
        st = self._st(1234000, f'Pembayaran {inv.name} terima kasih', partner=self.cust)
        sug = st.clickerp_suggest()
        self.assertEqual(sug[0]['move_name'], inv.name)
        self.assertGreaterEqual(sug[0]['score'], 90)           # label + jumlah + mitra
        self.assertIn('Label memuat nomor/rujukan', sug[0]['why'])
        self.assertIn(other.name, [s['move_name'] for s in sug])  # jumlah sama saja tetap disarankan, skor lebih rendah
        self.assertLess([s for s in sug if s['move_name'] == other.name][0]['score'], sug[0]['score'])
        self.assertEqual(self._st(5, 'x').clickerp_suggest()[0:0], [])

    def _income_line(self, inv):
        """Baris pendapatan fakturnya, dengan akun yang bisa direkonsiliasi seperti bawaan bagan akun Indonesia."""
        line = inv.line_ids.filtered(lambda l: l.account_id.account_type == 'income')
        line.account_id.reconcile = True
        return line

    def test_transfer_to_vendor_is_not_offered_customer_income(self):
        inv, bill = self._inv(751300), self._inv(751300, 'in_invoice')
        income = self._income_line(inv)
        st = self._st(-751300)
        offered = [s['id'] for s in st.clickerp_suggest()]
        self.assertNotIn(income.id, offered)
        self.assertIn(self._recv(bill).id, offered)
        self.assertIn(income.id, [i['id'] for i in st.clickerp_search_items(inv.name)])     # tetap bisa dicari

    def test_same_amount_on_a_plain_entry_is_still_offered(self):
        payable = self.env['account.account'].create({'code': '999401', 'name': 'Utang Gaji Uji', 'account_type': 'liability_current', 'reconcile': True})
        cost = self.expense.copy({'code': '999402', 'reconcile': True})
        entry = self.env['account.move'].create({'move_type': 'entry', 'date': D, 'line_ids': [
            (0, 0, {'account_id': cost.id, 'debit': 751700, 'name': 'Gaji'}), (0, 0, {'account_id': payable.id, 'credit': 751700, 'name': 'Gaji'})]})
        entry.action_post()
        salary, expense = entry.line_ids.filtered(lambda l: l.credit), entry.line_ids.filtered(lambda l: l.debit)
        self.assertIn(salary.id, [s['id'] for s in self._st(-751700).clickerp_suggest()])
        self.assertNotIn(expense.id, [s['id'] for s in self._st(751700).clickerp_suggest()])

    def test_auto_rule_never_takes_customer_income(self):
        inv = self._inv(751900)
        self._income_line(inv)
        model = self.env['account.reconcile.model'].create({'name': 'Cocokkan otomatis uji', 'rule_type': 'matching_rule', 'trigger': 'auto_reconcile'})
        self.assertFalse(self._st(-751900, 'Pengembalian', partner=self.cust)._clickerp_auto_plan(model))

    def test_search_items_by_term_and_amount(self):
        inv = self._inv(777770)
        st = self._st(100, 'apapun')
        self.assertIn(inv.name, [i['move_name'] for i in st.clickerp_search_items(inv.name)])
        self.assertIn(inv.name, [i['move_name'] for i in st.clickerp_search_items('777.770,00'.replace('.', '').replace(',00', ''))])
        self.assertIn(inv.name, [i['move_name'] for i in st.clickerp_search_items('Pelanggan Rekon')])

    # ------------------------------------------------------------------ rekonsiliasi
    def test_full_match_marks_invoice_paid(self):
        inv = self._inv(1000000)
        st = self._st(1000000, inv.name, self.cust)
        info = st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])
        self.assertTrue(info['is_reconciled'])
        self.assertTrue(st.is_reconciled)
        self.assertIn(inv.payment_state, ('paid', 'in_payment'))
        self.assertAlmostEqual(self._recv(inv).amount_residual, 0.0)
        self.assertEqual(info['counterparts'][0]['account'].split()[0], self._recv(inv).account_id.code)

    def test_partial_payment_leaves_invoice_open(self):
        inv = self._inv(1000000)
        st = self._st(400000, 'cicil', self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])
        self.assertTrue(st.is_reconciled)
        self.assertAlmostEqual(self._recv(inv).amount_residual, 600000)
        self.assertEqual(inv.payment_state, 'partial')

    def test_statement_larger_than_invoice_then_second_match(self):
        a, b = self._inv(1000000), self._inv(500000)
        st = self._st(1500000, 'dua faktur', self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(a).id}])
        self.assertFalse(st.is_reconciled)                       # sisa 500.000 masih di penampung
        self.assertAlmostEqual(abs(st.amount_residual), 500000)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(b).id}])
        self.assertTrue(st.is_reconciled)

    def test_partial_amount_chosen_by_user(self):
        inv = self._inv(1000000)
        st = self._st(1000000, 'bayar sebagian', self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id, 'amount': 250000}])
        self.assertAlmostEqual(self._recv(inv).amount_residual, 750000)
        self.assertFalse(st.is_reconciled)

    def test_vendor_bill_outbound(self):
        bill = self._inv(300000, 'in_invoice')
        st = self._st(-300000, bill.name, self.vend)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(bill).id}])
        self.assertTrue(st.is_reconciled)
        self.assertIn(bill.payment_state, ('paid', 'in_payment'))

    def test_writeoff_to_account_closes_difference(self):
        inv = self._inv(1000000)
        st = self._st(990000, 'bayar kurang', self.cust)
        # tanpa 'full': faktur tinggal sisa 10.000 (pembayaran sebagian)
        st_partial = self._st(990000, 'kurang', self.cust)
        st_partial.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}], writeoff={'account_id': self.expense.id})
        self.assertAlmostEqual(self._recv(inv).amount_residual, 10000)
        inv2 = self._inv(1000000)
        st = self._st(990000, 'bayar kurang', self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv2).id, 'full': True}], writeoff={'account_id': self.expense.id, 'label': 'Selisih bayar'})
        self.assertTrue(st.is_reconciled)
        self.assertAlmostEqual(self._recv(inv2).amount_residual, 0.0)
        self.assertIn(inv2.payment_state, ('paid', 'in_payment'))
        wo = st.move_id.line_ids.filtered(lambda l: l.account_id == self.expense)
        self.assertEqual(len(wo), 1)
        self.assertEqual((wo.name, wo.debit), ('Selisih bayar', 10000.0))

    def test_set_account_books_whole_amount(self):
        st = self._st(-25000, 'BIAYA ADMIN')
        st.clickerp_set_account(self.expense.id, 'Biaya admin bank')
        self.assertTrue(st.is_reconciled)
        self.assertEqual(st.move_id.line_ids.filtered(lambda l: l.account_id == self.expense).debit, 25000)

    def test_reconcile_model_buttons_and_amount_types(self):
        Model = self.env['account.reconcile.model']
        fee = Model.create({'name': 'Ongkos Bank Uji', 'rule_type': 'reco_model', 'trigger': 'manual', 'match_label': 'contains',
                            'match_label_param': 'BIAYA ADMIN UJI', 'line_ids': [(0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage',
                                                                                       'amount_string': '100', 'label': 'Ongkos bank'})]})
        st = self._st(-15000, 'biaya admin uji bulan ini')
        self.assertIn(fee.id, [m['id'] for m in st.clickerp_models()])
        self.assertNotIn(fee.id, [m['id'] for m in self._st(-15000, 'lain-lain').clickerp_models()])
        st.clickerp_apply_model(fee.id)
        self.assertTrue(st.is_reconciled)
        # dua baris: 60% ke biaya, sisanya otomatis menutup (percentage dari saldo tersisa)
        split = Model.create({'name': 'Bagi Dua', 'rule_type': 'reco_model', 'trigger': 'manual', 'line_ids': [
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage', 'amount_string': '60', 'label': 'A'}),
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage', 'amount_string': '100', 'label': 'B'})]})
        st2 = self._st(-1000, 'split')
        st2.clickerp_apply_model(split.id)
        self.assertTrue(st2.is_reconciled)
        self.assertEqual(sorted(st2.move_id.line_ids.filtered(lambda l: l.account_id == self.expense).mapped('debit')), [400.0, 600.0])
        # jumlah tetap & dari label
        fixed = Model.create({'name': 'Tetap', 'rule_type': 'reco_model', 'trigger': 'manual', 'line_ids': [
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'fixed', 'amount_string': '-2500', 'label': 'Admin tetap'})]})
        st3 = self._st(-2500, 'tetap')
        st3.clickerp_apply_model(fixed.id)
        self.assertTrue(st3.is_reconciled)
        rx = Model.create({'name': 'Regex', 'rule_type': 'reco_model', 'trigger': 'manual', 'line_ids': [
            (0, 0, {'account_id': self.expense.id, 'amount_type': 'regex', 'amount_string': r'BRT: ([\d,]+)', 'label': 'dari label'})]})
        st4 = self._st(-3358.07, 'TRX BRT: 3358,07 C:')
        st4.clickerp_apply_model(rx.id)
        self.assertTrue(st4.is_reconciled)

    def test_undo_reconciliation(self):
        inv = self._inv(600000)
        st = self._st(600000, inv.name, self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])
        info = st.clickerp_undo()
        self.assertFalse(info['is_reconciled'])
        self.assertAlmostEqual(self._recv(inv).amount_residual, 600000)
        self.assertEqual(inv.payment_state, 'not_paid')

    # ------------------------------------------------------------------ otomatis
    def test_auto_reconcile_builtin_rule_and_models(self):
        inv = self._inv(2468000)
        st = self._st(2468000, f'TRF {inv.name}', self.cust)
        other = self._st(777, 'tidak ada kecocokan')
        self.env['account.reconcile.model'].create({
            'name': 'Bunga Otomatis Uji', 'rule_type': 'reco_model', 'trigger': 'auto_reconcile', 'match_label': 'contains',
            'match_label_param': 'BUNGA DEPOSITO UJI', 'line_ids': [(0, 0, {'account_id': self.expense.id, 'amount_type': 'percentage', 'amount_string': '100'})]})
        interest = self._st(5000, 'BUNGA DEPOSITO UJI')
        res = self.St.clickerp_auto_reconcile(self.journal.id)
        self.assertTrue(st.is_reconciled)
        self.assertTrue(interest.is_reconciled)
        self.assertFalse(other.is_reconciled)
        self.assertGreaterEqual(res['reconciled'], 2)

    def test_auto_reconcile_matching_rule_with_tolerance(self):
        inv = self._inv(1000000)
        self.env['account.reconcile.model'].create({
            'name': 'Cocok Toleransi Uji', 'rule_type': 'matching_rule', 'trigger': 'auto_reconcile', 'match_label': 'contains',
            'match_label_param': 'TOLERANSI UJI', 'payment_tolerance': 1000.0, 'payment_tolerance_type': 'amount'})
        st = self._st(999500, 'TOLERANSI UJI pembayaran', self.cust)
        self.St.clickerp_auto_reconcile(self.journal.id)
        self.assertTrue(st.is_reconciled)
        self.assertAlmostEqual(self._recv(inv).amount_residual, 500.0)

    # ------------------------------------------------------------------ galat & hak akses
    def test_error_cases(self):
        inv = self._inv(100000)
        st = self._st(100000, 'x', self.cust)
        st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])
        with self.assertRaises(UserError):
            st.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])        # sudah direkonsiliasi
        st2 = self._st(100000, 'y', self.cust)
        with self.assertRaises(UserError):
            st2.clickerp_reconcile(matches=[{'aml_id': self._recv(inv).id}])       # item sudah lunas
        with self.assertRaises(UserError):
            st2.clickerp_reconcile()                                                # tidak ada yang dipilih
        with self.assertRaises(UserError):
            st2.clickerp_reconcile(model_id=999999)
        with self.assertRaises(UserError):
            st2.clickerp_reconcile(matches=[{'aml_id': 99999999}])

    def test_user_without_accounting_rights_denied(self):
        user = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_br', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        st = self._st(1000, 'hak akses')
        with self.assertRaises(AccessError):
            st.with_user(user).clickerp_suggest()

    def test_lines_listing_and_journals(self):
        st = self._st(4321, 'daftar')
        data = self.St.clickerp_get_lines(self.journal.id)
        self.assertIn(st.id, [l['id'] for l in data['lines']])
        self.assertGreaterEqual(data['open_total'], 1)
        self.assertIn(self.journal.id, [j['id'] for j in self.St.clickerp_journals()])
        st.clickerp_set_account(self.expense.id)
        self.assertNotIn(st.id, [l['id'] for l in self.St.clickerp_get_lines(self.journal.id)['lines']])
        self.assertIn(st.id, [l['id'] for l in self.St.clickerp_get_lines(self.journal.id, only_open=False)['lines']])

    def test_netting_selected_journal_items(self):
        inv = self._inv(50000)
        credit = self.env['account.move'].create({'move_type': 'out_refund', 'partner_id': self.cust.id, 'invoice_date': D, 'date': D,
                                                  'invoice_line_ids': [(0, 0, {'name': 'Retur', 'quantity': 1, 'price_unit': 50000, 'tax_ids': [(5,)]})]})
        credit.action_post()
        lines = self._recv(inv) | self._recv(credit)
        res = lines.action_clickerp_reconcile_selected()
        self.assertIn('penuh', res['params']['message'])
        self.assertTrue(all(lines.mapped('reconciled')))
        with self.assertRaises(UserError):
            self._recv(inv).action_clickerp_reconcile_selected()
