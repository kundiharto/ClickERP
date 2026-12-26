from odoo.tests import tagged

from .common import PayCase


@tagged('post_install', '-at_install')
class TestTaxMethod(PayCase):

    def _with(self, method):
        self.employee.version_id.l10n_id_tax_method = method
        return self._slip()

    def test_gross_is_unchanged(self):
        slip = self._with('gross')
        self.assertLess(self._line(slip, 'PPH21'), 0)
        self.assertFalse(slip.line_ids.filtered(lambda l: l.code in ('TUNJ_PPH', 'PPH21_DTP') and l.total))

    def test_company_bears_the_tax(self):
        gross, nett = self._with('gross'), self._with('nett')
        self.assertEqual(self._line(nett, 'PPH21'), self._line(gross, 'PPH21'))
        self.assertAlmostEqual(self._line(nett, 'PPH21') + self._line(nett, 'PPH21_DTP'), 0)
        self.assertAlmostEqual(nett.net_wage, gross.net_wage - self._line(gross, 'PPH21'))
        self.assertAlmostEqual(nett.employer_cost, gross.employer_cost - self._line(gross, 'PPH21'))

    def test_gross_up_meets_its_own_tax(self):
        gross, up = self._with('gross'), self._with('gross_up')
        allowance, tax = self._line(up, 'TUNJ_PPH'), -self._line(up, 'PPH21')
        self.assertGreater(allowance, -self._line(gross, 'PPH21'))
        self.assertAlmostEqual(allowance, tax, delta=1)
        self.assertAlmostEqual(up.net_wage, gross.net_wage - self._line(gross, 'PPH21'), delta=1)

    def test_gross_up_settles_for_many_wages(self):
        for wage in (5000000, 5400000, 6200000, 10050000, 23456789, 87654321, 1500000000):
            with self.subTest(wage=wage):
                person = self._employee(f'Gaji {wage}', wage=wage)
                person.version_id.l10n_id_tax_method = 'gross_up'
                slip = self._slip(person)
                self.assertAlmostEqual(self._line(slip, 'TUNJ_PPH'), -self._line(slip, 'PPH21'), delta=1)
