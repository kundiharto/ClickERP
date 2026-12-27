from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.clickerp_dashboard.models import dashboard as service
from odoo.addons.clickerp_dashboard.models.forecast import project
from odoo.addons.clickerp_dashboard.models.provinces import BY_NAME, PROVINCES, province_of, tidy
from odoo.addons.clickerp_dashboard.models.widgets_chart import MAX_SLICES, roll_up


@tagged('post_install', '-at_install')
class TestVisual(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.staff = new_test_user(cls.env, 'visual_staf', groups='base.group_user', tz='Asia/Jakarta')
        cls.mate = new_test_user(cls.env, 'visual_rekan', groups='base.group_user', tz='Asia/Jakarta')
        cls.Dash = cls.env['clickerp.dashboard']

    # ------------------------------------------------------------------ perkiraan
    def test_01_forecast_needs_enough_months(self):
        self.assertEqual(project([10, 20, 30], 6), [])
        self.assertEqual(project([0, 0, 0, 0, 0], 6), [], 'tanpa penjualan tidak ada yang diperkirakan')

    def test_02_forecast_follows_the_trend_and_dampens(self):
        out = project([100, 110, 120, 130, 140], 3)
        self.assertEqual(len(out), 3)
        middle = [m for m, _low, _high in out]
        self.assertTrue(140 < middle[0] < middle[1] < middle[2] < 170)
        self.assertLess(middle[2] - middle[1], middle[1] - middle[0])
        self.assertEqual([round(m, 6) for m, _l, _h in out], [round(low, 6) for _m, low, _h in out], 'garis lurus tanpa naik-turun: tanpa rentang')

    def test_03_one_odd_month_does_not_bend_the_line_and_never_negative(self):
        calm = project([100, 102, 104, 106, 108, 110], 1)[0][0]
        odd = project([100, 102, 900, 106, 108, 110], 1)[0][0]
        self.assertAlmostEqual(calm, odd, delta=10)
        for m, low, high in project([500, 380, 260, 140, 20], 6):
            self.assertTrue(0 <= low <= m <= high)

    # ------------------------------------------------------------------ provinsi
    def test_04_province_names_are_matched_across_spellings(self):
        self.assertEqual(len(BY_NAME), len(PROVINCES), 'dua provinsi melebur menjadi satu nama')
        for text, name in (('DKI Jakarta', 'Jakarta'), ('Sumatra Utara', 'Sumatera Utara'), ('D.I. Yogyakarta', 'Yogyakarta'), ('Kepulauan Bangka Belitung', 'Bangka Belitung'), ('Provinsi Bali', 'Bali')):
            self.assertEqual(BY_NAME.get(tidy(text)), name, text)
        abroad = self.env['res.country.state'].create({'name': 'Bali', 'code': 'ZZB', 'country_id': self.env.ref('base.sg').id})
        self.assertIsNone(province_of(abroad))
        self.assertIsNone(province_of(self.env['res.country.state']))

    # ------------------------------------------------------------------ pembagian kategori
    def test_05_many_categories_are_rolled_up_to_a_readable_level(self):
        if 'product.category' not in self.env:
            self.skipTest('modul produk tidak terpasang')
        Category = self.env['product.category']
        roots = Category.create([{'name': f'Induk {i}'} for i in range(3)])
        leaves = Category.create([{'name': f'Anak {r.name} {i}', 'parent_id': r.id} for r in roots for i in range(4)])
        out = roll_up([(leaf, 10) for leaf in leaves])
        self.assertEqual({rec: value for rec, value, _ids in out}, dict.fromkeys(roots, 40))
        self.assertEqual({i for _r, _v, ids in out for i in ids}, set(leaves.ids), 'kliknya harus tetap membuka semua kategori asal')
        # semuanya di satu induk: turun satu tingkat supaya pembagiannya bercerita
        one = leaves.filtered(lambda c: c.parent_id == roots[0])
        deep = Category.create([{'name': f'Cucu {c.name} {i}', 'parent_id': c.id} for c in one for i in range(2)])
        self.assertEqual({rec for rec, _v, _i in roll_up([(leaf, 10) for leaf in deep])}, set(one))
        few = [(leaf, 1) for leaf in leaves[:MAX_SLICES]]
        self.assertEqual([r[0] for r in roll_up(few)], [r[0] for r in few], 'yang sedikit dibiarkan apa adanya')
        blank = roll_up([(leaf, 10) for leaf in leaves] + [(Category, 5)])
        self.assertEqual([(v, i) for r, v, i in blank if not r], [(5, [])])

    # ------------------------------------------------------------------ susunan kartu
    def _layout(self, user):
        return self.Dash.with_user(user).get_layout('me')

    def test_06_arrangement_is_personal_and_can_be_reset(self):
        first = self._layout(self.staff)
        self.assertFalse(first['arranged'])
        self.assertGreater(len(first['cards']), 2)
        order = first['cards'][::-1]
        self.Dash.with_user(self.staff).save_arrangement('me', order=order[1:], hidden=order[:1])
        mine = self._layout(self.staff)
        self.assertEqual((mine['cards'], mine['hidden'], mine['arranged']), (order[1:], order[:1], True))
        self.assertEqual(self._layout(self.mate)['cards'], first['cards'], 'susunan orang lain tidak boleh ikut berubah')
        self.Dash.with_user(self.staff).save_arrangement('me')
        self.assertEqual(self._layout(self.staff)['cards'], first['cards'])

    def test_07_new_cards_appear_and_unknown_ones_are_dropped(self):
        cards = self._layout(self.staff)['cards']
        self.Dash.with_user(self.staff).save_arrangement('me', order=[cards[-1], 'kartu_karangan', cards[-1]], hidden=['kartu_karangan'])
        layout = self._layout(self.staff)
        self.assertEqual(layout['cards'], [cards[-1], *cards[:-1]])
        self.assertEqual(layout['hidden'], [])

    def test_08_arrangement_is_guarded(self):
        with self.assertRaises(UserError):
            self.Dash.with_user(self.staff).save_arrangement('company', order=[])
        portal = new_test_user(self.env, 'visual_portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            self.Dash.with_user(portal).save_arrangement('me', order=[])

    # ------------------------------------------------------------------ hak
    def test_09_staff_cannot_read_company_charts(self):
        charts = {c for v in service.VIEWS for c in v['charts']} - {'split', 'activity', 'attention'}     # tiga ini memang berisi miliknya sendiri
        res = self.Dash.with_user(self.staff).get_data([{'code': c} for c in charts][:service.MAX_WIDGETS])['widgets']
        for code, out in res.items():
            self.assertNotIn(out['status'], ('ok', 'error'), code)

    def test_10_admin_charts_never_fail(self):
        admin = self.env.ref('base.user_admin')
        codes = [c for c in self.Dash.with_user(admin).get_layout('company')['cards']][:service.MAX_WIDGETS]
        res = self.Dash.with_user(admin).get_data([{'code': c} for c in codes])['widgets']
        self.assertEqual([c for c, out in res.items() if out['status'] == 'error'], [])
