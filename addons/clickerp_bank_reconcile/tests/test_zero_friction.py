from datetime import date

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

D = date(2031, 1, 10)


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile', 'zf1')
class TestReconcileZeroFriction(TransactionCase):
    """Rekonsiliasi massal bisa dipratinjau, saran punya pita keyakinan, nomor dokumen dicocokkan utuh (ZF-024)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.St = cls.env['account.bank.statement.line']
        cls.cust = cls.env['res.partner'].create({'name': 'Pelanggan Rekon ZF'})

    def _inv(self, amount, ref=None):
        m = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.cust.id, 'invoice_date': D, 'invoice_date_due': D, 'date': D, 'ref': ref,
            'invoice_line_ids': [(0, 0, {'name': 'Barang', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _st(self, amount, label, partner=None):
        return self.St.create({'journal_id': self.journal.id, 'date': D, 'payment_ref': label, 'amount': amount,
                               'partner_id': partner.id if partner else False})

    def test_preview_writes_nothing_then_selected_lines_only(self):
        i1, i2 = self._inv(1234001), self._inv(1234002)
        s1, s2 = self._st(1234001, f'TRF {i1.name}', self.cust), self._st(1234002, f'TRF {i2.name}', self.cust)
        rows = {r['id']: r for r in self.St.clickerp_auto_preview(self.journal.id)}
        self.assertFalse(s1.is_reconciled or s2.is_reconciled)
        self.assertEqual(rows[s1.id]['target'], i1.name)
        self.assertEqual(rows[s1.id]['confidence'], 'high')
        res = self.St.clickerp_auto_reconcile(self.journal.id, line_ids=[s1.id])
        self.assertEqual(res['reconciled'], 1)
        self.assertTrue(s1.is_reconciled)
        self.assertFalse(s2.is_reconciled)

    def test_preview_does_not_offer_one_invoice_twice(self):
        inv = self._inv(1234003)
        s1, s2 = (self._st(1234003, f'TRF {inv.name}', self.cust) for _i in range(2))
        ids = [r['id'] for r in self.St.clickerp_auto_preview(self.journal.id)]
        self.assertEqual(len({s1.id, s2.id} & set(ids)), 1)

    def test_short_ref_and_partial_number_do_not_match(self):
        self._inv(1234004, ref='1')
        st = self._st(1234004, 'Setoran 21 Januari', self.cust)
        self.St.clickerp_auto_reconcile(self.journal.id)
        self.assertFalse(st.is_reconciled, 'rujukan "1" tidak boleh cocok dengan angka 21')
        self.assertFalse(self.St._clickerp_label_has('bayar INV/2031/00012', 'INV/2031/0001'))
        self.assertTrue(self.St._clickerp_label_has('BAYAR INV 2031 00012 LUNAS', 'INV/2031/00012'))

    def test_suggestions_have_confidence(self):
        inv = self._inv(1234005)
        st = self._st(1234005, f'TRF {inv.name}', self.cust)
        self.assertEqual(st.clickerp_suggest()[0]['confidence'], 'high')
        st2 = self._st(1234005, 'tanpa nomor', self.cust)
        self.assertEqual(st2.clickerp_suggest()[0]['confidence'], 'low')
