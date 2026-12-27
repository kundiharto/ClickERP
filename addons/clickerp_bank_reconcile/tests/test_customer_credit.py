from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_reconcile import D, TestBankReconcile


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile')
class TestCustomerCredit(TestBankReconcile):
    """Uang yang melebihi tagihan tetap atas nama pemiliknya, supaya bisa dipakai atau dikembalikan."""

    def _rest(self, st):
        return st.move_id.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled)

    def test_rest_on_receivable_carries_the_invoice_customer(self):
        inv, st = self._inv(1000000), self._st(1250000, 'TRSF TANPA NAMA')
        st.clickerp_reconcile([{'aml_id': self._recv(inv).id}], {'account_id': self._recv(inv).account_id.id})
        self.assertEqual((self._rest(st).partner_id, self._rest(st).balance), (self.cust, -250000))

    def test_one_click_keeps_the_rest_as_credit(self):
        inv, later, st = self._inv(1000000), self._inv(400000), self._st(1250000, 'TRSF TANPA NAMA')
        match = [{'aml_id': self._recv(inv).id}]
        self.assertEqual(st.clickerp_preview(match)['credit_to'], self.cust.display_name)
        st.clickerp_reconcile(match, {'keep_credit': True})
        self.assertTrue(st.is_reconciled)
        self.assertEqual((inv.payment_state, self._rest(st).partner_id, self._rest(st).balance), ('paid', self.cust, -250000))
        self.assertEqual([c['amount'] for c in later.invoice_outstanding_credits_debits_widget['content']], [250000], 'tampil di faktur berikutnya')

    def test_supplier_side(self):
        bill, st = self._inv(1000000, 'in_invoice'), self._st(-1250000, 'TRSF KELUAR')
        st.clickerp_reconcile([{'aml_id': self._recv(bill).id}], {'keep_credit': True})
        rest = st.move_id.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable' and not l.reconciled)
        self.assertEqual((rest.partner_id, rest.balance), (self.vend, 250000))

    def test_not_offered_when_the_owner_is_unclear(self):
        first, second = self._inv(1000000), self._inv(1000000, partner=self.env['res.partner'].create({'name': 'Mitra Lain'}))
        both, st = [{'aml_id': self._recv(m).id} for m in (first, second)], self._st(2250000, 'TRSF')
        self.assertFalse(st.clickerp_preview(both)['credit_to'], 'dua pelanggan: orang yang harus menentukan')
        with self.assertRaises(UserError):
            st.clickerp_reconcile(both, {'keep_credit': True})
        self.assertFalse(self._st(900000, 'KURANG').clickerp_preview(both[:1])['credit_to'], 'kurang bayar bukan kredit')
        with self.assertRaises(UserError):
            self._st(900000, 'KURANG').clickerp_reconcile(both[:1], {'keep_credit': True})

    def test_receivable_without_a_name_is_refused(self):
        account = self._recv(self._inv(1000000)).account_id
        with self.assertRaisesRegex(UserError, 'siapa'):
            self._st(500000, 'SETORAN TUNAI').clickerp_set_account(account.id)
        named = self._st(500000, 'SETORAN TUNAI', partner=self.cust)
        named.clickerp_set_account(account.id)
        self.assertEqual(self._rest(named).partner_id, self.cust)

    def test_money_sent_back_is_offered_the_credit(self):
        inv, st = self._inv(1000000), self._st(1250000, 'TRSF')
        st.clickerp_reconcile([{'aml_id': self._recv(inv).id}], {'keep_credit': True})
        credit, back = self._rest(st), self._st(-250000, 'KEMBALI')
        self.assertIn(credit.id, [s['id'] for s in back.clickerp_suggest()])
        back.clickerp_reconcile([{'aml_id': credit.id}])
        self.assertTrue(back.is_reconciled and credit.reconciled)
