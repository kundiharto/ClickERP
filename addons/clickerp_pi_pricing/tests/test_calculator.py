"""Rumus murni: tidak menyentuh basis data maupun AI."""
from decimal import Decimal as Dec

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..lib.calculator import (Modifier, PricingConfigError, PricingInput, WinLoss, compute, freshness, override_tier, price_for, resolve_modifiers,
                              variable_pct)


def data(**kw):
    base = {'unit_cost': Dec(10_000_000), 'fixed_cost': Dec(200_000), 'variable': Dec('0.02'), 'floor_margin': Dec('0.15'),
            'target_margin': Dec('0.25'), 'list_uplift': Dec('0.10'), 'rounding_step': Dec(100_000), 'max_negative': Dec('0.08'),
            'max_positive': Dec('0.15')}
    return PricingInput(**{**base, **kw})


@tagged('post_install', '-at_install', 'clickerp_pi_pricing')
class TestCalculator(BaseCase):

    def test_reference_example(self):
        """HPP 10 jt + biaya tetap 200 rb, variabel 2%, lantai 15%, target 25%, langkah 100 rb."""
        res = compute(data(qty=Dec(3)))
        self.assertEqual(res['floor']['price'], Dec(12_300_000))
        self.assertEqual(res['recommended']['price'], Dec(14_000_000))
        self.assertEqual(res['list']['price'], Dec(15_400_000))
        # margin & laba nyata dihitung dari harga setelah pembulatan
        self.assertEqual(res['floor']['net_profit_unit'], Dec(1_854_000))
        self.assertEqual(res['recommended']['net_profit_unit'], Dec(3_520_000))
        self.assertEqual(res['recommended']['net_profit'], Dec(10_560_000))
        self.assertEqual(round(res['recommended']['margin'], 6), Dec('0.251429'))
        self.assertGreaterEqual(res['floor']['margin'], Dec('0.15'))

    def test_margin_not_markup(self):
        self.assertEqual(price_for(Dec(75), Dec('0.25'), Dec(0)), Dec(100))

    def test_rounding_never_goes_below_floor(self):
        for step in (1, 500, 1000, 100_000, 5_000_000):
            for cost in ('9999999.99', '10000000', '7654321.12'):
                res = compute(data(unit_cost=Dec(cost), target_margin=Dec('0.15'), list_uplift=Dec(0), rounding_step=Dec(step)))
                floor, rec, top = (res[k]['price'] for k in ('floor', 'recommended', 'list'))
                self.assertGreaterEqual(res['floor']['margin'], Dec('0.15'))
                self.assertLessEqual(floor, rec)
                self.assertLessEqual(rec, top)
                self.assertEqual(floor % step, 0)

    def test_guard_85_percent(self):
        res = compute(data(target_margin=Dec('0.95')))
        self.assertTrue(res['guard_applied'])
        self.assertEqual(res['effective_margin'] + res['variable'], Dec('0.85'))
        with self.assertRaises(PricingConfigError):
            compute(data(floor_margin=Dec('0.84')))
        with self.assertRaises(PricingConfigError):
            compute(data(unit_cost=Dec(0)))

    def test_stacking_modes(self):
        def m(key, delta, mode='stack', group='', seq=10, addon=0):
            return Modifier(key=key, name=str(key), delta=Dec(delta), mode=mode, group=group, sequence=seq, addon=Dec(addon))

        wide = (Dec('0.5'), Dec('0.5'))
        rules = [m(1, '-0.02'), m(2, '0.01'), m(3, '-0.03', 'max_wins_in_group', 'v'), m(4, '-0.05', 'max_wins_in_group', 'v')]
        total, used, skipped, cap = resolve_modifiers(rules, *wide)
        self.assertEqual((total, [r.key for r in used], [r.key for r in skipped], cap), (Dec('-0.06'), [1, 2, 4], [3], False))
        total, used, _s, _c = resolve_modifiers([*rules, m(5, '-0.01', 'exclusive', seq=20), m(6, '-0.04', 'exclusive', seq=5)], *wide)
        self.assertEqual((total, [r.key for r in used]), (Dec('-0.04'), [6]))
        self.assertEqual(resolve_modifiers([m(1, '-0.06'), m(2, '-0.06')], Dec('0.08'), Dec('0.15'))[0::3], (Dec('-0.08'), True))
        self.assertEqual(resolve_modifiers([m(1, '0.10'), m(2, '0.10')], Dec('0.08'), Dec('0.15'))[0::3], (Dec('0.15'), True))
        # biaya tambahan aturan yang kalah tetap dihitung
        res = compute(data(fixed_cost=Dec(0), modifiers=(m(1, '-0.01', 'exclusive'), m(2, '0', addon=200_000))))
        self.assertEqual(res['direct_cost'], Dec(10_200_000))

    def test_modifiers_clamped_to_floor_margin(self):
        res = compute(data(max_negative=Dec('0.5'), modifiers=(Modifier(1, 'diskon', Dec('-0.30')),)))
        self.assertTrue(res['floor_clamped'])
        self.assertEqual(res['recommended']['price'], res['floor']['price'])

    def test_freshness_boundaries(self):
        def level(age, **kw):
            return freshness(age, 30, 90, **kw)[0]

        self.assertEqual([level(a) for a in (0, 30, 31, 90, 91)], ['high', 'high', 'medium', 'medium', 'low'])
        self.assertEqual(level(1, expired=True), 'low')
        self.assertEqual(level(1, fx_change=Dec('0.0499'), fx_threshold=Dec('0.05')), 'high')
        self.assertEqual(level(1, fx_change=Dec('0.05'), fx_threshold=Dec('0.05')), 'low')
        self.assertEqual(level(1, fx_change=Dec('-0.05'), fx_threshold=Dec('0.05')), 'low')

    def test_winloss_blend(self):
        prices = (Dec(13_000_000), Dec(13_000_000), Dec(13_000_000))
        few = compute(data(winloss=WinLoss(won=3, customers=2, prices=prices)))
        self.assertFalse(few['blended'])
        self.assertEqual(few['recommended']['price'], Dec(14_000_000))
        enough = compute(data(winloss=WinLoss(won=3, customers=3, prices=prices)))
        self.assertTrue(enough['blended'])
        self.assertEqual(enough['recommended']['price'], Dec(13_700_000))   # 0,7 × 13.972.602,74 + 0,3 × 13.000.000
        for outlier in (Dec(5_000_000), Dec(99_000_000)):
            res = compute(data(winloss=WinLoss(won=3, customers=3, prices=(outlier,) * 3)))
            self.assertFalse(res['blended'])
            self.assertGreaterEqual(res['recommended']['price'], res['floor']['price'])

    def test_approved_price_is_the_floor(self):
        res = compute(data(approved_price=Dec(14_500_000)))
        self.assertEqual((res['floor']['price'], res['recommended']['price']), (Dec(14_500_000), Dec(14_500_000)))
        self.assertTrue(res['floor_from_approved'])
        self.assertGreaterEqual(res['list']['price'], Dec(15_400_000))

    def test_variable_cost_and_tier(self):
        self.assertEqual(variable_pct(Dec('0.01'), 45, Dec('0.01')), Dec('0.025'))
        self.assertEqual(override_tier(Dec(95), Dec(100), Dec(1))[2], 'l1')
        self.assertEqual(override_tier(Dec('94.99'), Dec(100), Dec(1))[2], 'l2')
        self.assertEqual(override_tier(Dec(99), Dec(100), Dec(-1))[2], 'l2')
