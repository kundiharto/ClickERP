from odoo.tests import tagged

from . import test_reconcile


@tagged('post_install', '-at_install', 'clickerp_bank_reconcile')
class TestNamesInNarration(test_reconcile.TestBankReconcile):
    """Nama pelanggan yang tertulis di keterangan bank mendahulukan tagihannya, tanpa pernah memvalidasi sendiri."""

    def _customers(self, *names):
        return [self._inv(777100, partner=self.env['res.partner'].create({'name': name, 'is_company': True})) for name in names]

    def test_50_one_name_among_equal_amounts(self):
        invoices = self._customers('PT Lentera Kencana Uji', 'CV Bintang Selatan Uji', 'PT Mahkota Zamrud Uji', 'UD Rimba Kelana Uji', 'PT Samudra Pualam Uji')
        st = self._st(777100, 'TRSF E-BANKING CR 0512 PT MAHKOTA ZAMRUD UJI PEMBAYARAN')
        found = st.clickerp_suggest()
        self.assertEqual(found[0]['move_name'], invoices[2].name)
        self.assertIn('Nama tertulis di keterangan', found[0]['why'])
        self.assertGreater(found[0]['score'], found[1]['score'])
        self.assertNotEqual(found[0]['confidence'], 'high', 'tetap orang yang memutuskan')
        self.assertFalse(st.is_reconciled)

    def test_51_similar_names_need_a_person(self):
        first, second = self._customers('PT Lentera Kencana', 'PT Lentera Kencana Teknik')
        found = self._st(777100, 'TRF LENTERA KENCANA').clickerp_suggest()
        top = {row['move_name']: row for row in found[:2]}
        self.assertEqual(set(top), {first.name, second.name})
        self.assertEqual({row['score'] for row in top.values()}, {40})
        self.assertEqual({row['confidence'] for row in top.values()}, {'low'})
        self.assertIn('pilih yang benar', found[0]['why'])

    def test_52_truncated_and_common_words(self):
        invoice, = self._customers('PT Lentera Kencanawungu')
        self.assertIn('Nama tertulis', self._st(777100, 'TRF PT LENTERA KENCANA').clickerp_suggest()[0]['why'])
        for label in ('TRF PT CV PEMBAYARAN', 'TRF LENTERA', 'TRANSFER 777100'):
            rows = [row for row in self._st(777100, label).clickerp_suggest() if row['move_name'] == invoice.name]
            self.assertEqual(rows[0]['why'], 'Jumlah sama', label)

    def test_53_other_amount_and_direction(self):
        invoice, = self._customers('PT Lentera Kencana')
        found = self._st(500000, 'TRF LENTERA KENCANA').clickerp_suggest()
        self.assertEqual((found[0]['move_name'], found[0]['confidence']), (invoice.name, 'low'), 'bayar sebagian tetap terlihat')
        self.assertNotIn(invoice.name, [row['move_name'] for row in self._st(-500000, 'TRF LENTERA KENCANA').clickerp_suggest()])

    def test_54_filled_partner_wins(self):
        self._customers('PT Lentera Kencana')
        self.assertEqual(self._st(1, 'TRF LENTERA KENCANA', partner=self.cust)._clickerp_named(), {})


# Hanya meminjam penyiapan; tes induknya dijalankan di berkasnya sendiri.
for _name in dir(test_reconcile.TestBankReconcile):
    if _name.startswith('test_') and callable(getattr(test_reconcile.TestBankReconcile, _name)):
        setattr(TestNamesInNarration, _name, None)
