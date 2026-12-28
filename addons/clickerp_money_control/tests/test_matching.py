from datetime import timedelta

from odoo.tests import tagged

from .common import D, MoneyCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestMatching(MoneyCommon):
    """Lima tingkat ditentukan aturan tertulis, dan data yang bertentangan selalu disebut."""

    def _best(self, line):
        found = line._money_candidates()
        return found[0] if found else None

    def test_exact_needs_number_and_amount(self):
        invoice = self._inv(self.andal, 1200000)
        best = self._best(self._in(1200000, f'TRF {invoice.name}'))
        self.assertEqual((best['level'], best['partner'], best['amls'], best['conflicts']), ('exact', self.andal, self._recv(invoice), []))

    def test_number_with_another_amount_is_only_possible(self):
        invoice = self._inv(self.andal, 1200000)
        best = self._best(self._in(1500000, f'TRF {invoice.name}', D + timedelta(days=60)))
        self.assertEqual(best['level'], 'possible')
        self.assertIn('lebih', best['notes'][0])
        self.assertGreater(best['gap'], 0)

    def test_same_amount_for_two_customers_is_never_strong(self):
        first, second = self._inv(self.andal, 777000), self._inv(self.bintang, 777000)
        found = self._in(777000)._money_candidates()
        self.assertEqual({c['partner'] for c in found[:2]}, {self.andal, self.bintang})
        self.assertEqual({c['level'] for c in found[:2]}, {'possible'})
        self.assertTrue(first and second)

    def test_registered_account_and_amount_are_strong(self):
        self._inv(self.andal, 888000)
        self.env['res.partner.bank'].create({'account_number': '12-345-678', 'partner_id': self.andal.id})
        best = self._best(self._in(888000, account_number='12345678'))
        self.assertEqual((best['level'], best['partner']), ('strong', self.andal))

    def test_account_that_paid_before(self):
        old, new = self._inv(self.andal, 100000), self._inv(self.andal, 432100)
        line = self._in(100000, 'LAMA', D - timedelta(days=30), account_number='555 666')
        line.clickerp_reconcile([{'aml_id': self._recv(old).id}])
        self.assertFalse(line.partner_id, 'pemiliknya terbaca dari faktur yang dilunasi')
        best = self._best(self._in(432100, account_number='555666'))
        self.assertEqual((best['level'], best['amls']), ('strong', self._recv(new)))

    def test_conflicts_lower_the_level_and_are_shown(self):
        invoice = self._inv(self.andal, 999000)
        self.env['res.partner.bank'].create({'account_number': '77001', 'partner_id': self.bintang.id})
        best = self._best(self._in(999000, f'TRF {invoice.name}', account_number='77001'))
        self.assertEqual(best['level'], 'strong', 'turun satu tingkat dari Persis')
        self.assertIn(self.bintang.name, best['conflicts'][0])
        early = self._best(self._in(999000, f'TRF {invoice.name}', D - timedelta(days=20)))
        self.assertIn('sebelum dokumennya terbit', early['conflicts'][0])

    def test_name_only_is_weak_or_possible(self):
        self._inv(self.andal, 654321, D + timedelta(days=90))
        best = self._best(self._in(50000, 'SETOR ANDALAN COBA', D))
        self.assertEqual((best['partner'], best['level']), (self.andal, 'weak'))

    def test_one_transfer_for_several_invoices(self):
        invoices = self._inv(self.andal, 300000) | self._inv(self.andal, 450000)
        best = self._best(self._in(750000, 'GABUNGAN', partner_id=self.andal.id))
        self.assertEqual((best['kind'], best['level'], best['amls'].move_id), ('combo', 'strong', invoices))

    def test_nothing_to_offer(self):
        self.assertFalse(self._in(13579, 'X')._money_candidates())

    # ------------------------------------------------------------------ temuan
    def test_paid_invoice_named_again(self):
        invoice = self._inv(self.andal, 610000)
        self._in(610000, f'TRF {invoice.name}').clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        case = self._case(self._in(610000, f'TRF {invoice.name}', D + timedelta(days=2)))
        self.assertEqual((case.finding, case.suggested_partner_id), ('paid_invoice', self.andal))
        self.assertIn(invoice.name, case.finding_note)

    def test_duplicate_within_the_window_only(self):
        first = self._in(420000, 'TRANSFER A', account_number='9090')
        twin, late = self._in(420000, 'TRANSFER B', D + timedelta(days=5), account_number='9090'), self._in(420000, 'TRANSFER C', D + timedelta(days=40), account_number='9090')
        self.assertEqual((self._case(twin).finding, self._case(late).finding, self._case(first).finding), ('duplicate', False, False), 'yang pertama bukan gandanya')
        self.assertEqual(self._case(twin).env['clickerp.fund.owner'].browse(self._case(twin).action_owner()['res_id']).treatment, 'credit')
        self.assertFalse(self._case(self._in(420000, 'ORANG LAIN', D + timedelta(days=5), account_number='1')).finding, 'jumlah sama saja belum cukup')

    def test_overpaid_only_for_the_named_invoice(self):
        invoice = self._inv(self.andal, 200000)
        self.assertEqual(self._case(self._in(260000, f'TRF {invoice.name}')).finding, 'overpaid')
        self.assertFalse(self._case(self._in(261000, 'TRANSFER', partner_id=self.andal.id)).finding)
