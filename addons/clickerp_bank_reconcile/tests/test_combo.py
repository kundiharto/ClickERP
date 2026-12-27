"""Satu transfer untuk beberapa faktur."""
from odoo.tests import tagged

from .test_reconcile import TestBankReconcile as Fixture


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile')
class TestCombo(Fixture):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({'clickerp_bank_fee_max': 10_000, 'clickerp_bank_fee_account_id': cls.expense.id})

    def names(self, combo):
        return {item['move_name'] for item in combo['items']}

    def apply(self, st, combo):
        deduction = combo['deduction']
        return st.clickerp_reconcile([{'aml_id': item['id'], 'full': True} for item in combo['items']],
                                     deduction and {'account_id': deduction['account_id'], 'label': deduction['label']})

    def test_01_three_invoices(self):
        first, second, third, _other = self._inv(1_100_000), self._inv(2_350_000), self._inv(775_000), self._inv(9_000_000)
        st = self._st(4_225_000, 'transfer', self.cust)
        result = st.clickerp_combos()
        self.assertEqual((len(result['combos']), result['ambiguous'], result['more']), (1, False, False))
        combo = result['combos'][0]
        self.assertEqual((self.names(combo), combo['kind'], combo['confidence']), ({first.name, second.name, third.name}, 'exact', 'high'))
        self.assertFalse(st.is_reconciled, 'menyarankan belum membukukan')
        self.apply(st, combo)
        self.assertTrue(st.is_reconciled)
        self.assertFalse(any((first | second | third).mapped('amount_residual')))
        st.clickerp_undo()
        self.assertEqual((first | second | third).mapped('amount_residual'), [1_100_000, 2_350_000, 775_000])

    def test_02_transfer_fee(self):
        first, second = self._inv(1_000_000), self._inv(500_000)
        st = self._st(1_493_500, 'transfer', self.cust)
        combo = st.clickerp_combos()['combos'][0]
        self.assertEqual((combo['kind'], combo['gap'], combo['confidence']), ('fee', 6_500, 'medium'))
        self.apply(st, combo)
        self.assertTrue(st.is_reconciled)
        self.assertFalse(first.amount_residual or second.amount_residual)
        self.assertEqual(st.move_id.line_ids.filtered(lambda l: l.account_id == self.expense).debit, 6_500)
        self.assertFalse(self._st(1_480_000, 'kurang banyak', self.cust).clickerp_combos()['combos'])
        self.env.company.clickerp_bank_fee_max = 0
        self._inv(300_000)
        self.assertFalse(self._st(293_500, 'transfer', self.cust).clickerp_combos()['combos'])

    def test_03_equal_possibilities_are_asked(self):
        for amount in (1_000_000, 3_000_000, 1_500_000, 2_500_000):
            self._inv(amount)
        result = self._st(4_000_000, 'transfer', self.cust).clickerp_combos()
        self.assertTrue(result['ambiguous'])
        self.assertEqual({combo['confidence'] for combo in result['combos']}, {'low'})
        self.assertEqual(len(result['combos']), 2)

    def test_04_label_decides(self):
        a, b, _c, _d = [self._inv(amount) for amount in (1_000_000, 3_000_000, 1_500_000, 2_500_000)]
        for partner in (self.cust, None):   # tanpa mitra pun, nomor faktur di label menunjukkan pelanggannya
            result = self._st(4_000_000, f'bayar {a.name} {b.name}', partner).clickerp_combos()
            self.assertEqual((self.names(result['combos'][0]), result['combos'][0]['confidence'], result['ambiguous']), ({a.name, b.name}, 'high', False))

    def test_05_vendor_bills_with_fee(self):
        bills = self._inv(400_000, 'in_invoice') | self._inv(250_000, 'in_invoice')
        st = self._st(-652_500, 'bayar tagihan', self.vend)
        combo = st.clickerp_combos()['combos'][0]
        self.assertEqual((combo['kind'], combo['gap']), ('fee', -2_500))
        self.apply(st, combo)
        self.assertTrue(st.is_reconciled)
        self.assertFalse(any(bills.mapped('amount_residual')))

    def test_06_many_invoices_stay_bounded(self):
        for i in range(30):
            self._inv(1_000_000 + i * 1_000)
        st = self._st(7_777_000, 'transfer', self.cust)
        result = st.clickerp_combos()
        self.assertLessEqual(len(result['combos']), 5)
        self.assertTrue(result['more'] and result['ambiguous'])

    def test_07_no_partner_no_guess(self):
        self._inv(1_000_000)
        self._inv(2_000_000)
        self.assertFalse(self._st(3_000_000, 'setoran').clickerp_combos()['combos'])


for _name in [n for n in dir(Fixture) if n.startswith('test_') and n not in vars(TestCombo)]:
    setattr(TestCombo, _name, None)   # tes milik kelas dasarnya tidak diulang
