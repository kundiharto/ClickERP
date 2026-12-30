from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from ..lib import sources
from ..models.currency_feed import CurrencyFeed
from ..models.insight_rules import currency_feed_problem

TODAY = date(2035, 3, 9)


@tagged('post_install', '-at_install', 'clickerp_currency_rate')
class TestCurrencyFeed(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.idr, cls.usd = cls.env.ref('base.IDR'), cls.env.ref('base.USD')
        cls.env['res.currency'].search([]).filtered(lambda c: c not in cls.idr + cls.usd and not cls.env['res.company'].search_count([('currency_id', '=', c.id)])).active = False
        (cls.idr + cls.usd).active = True
        cls.company = cls.env['res.company'].create({'name': 'PT Uji Kurs', 'currency_id': cls.idr.id})
        cls.env['res.currency.rate'].search([('company_id', '=', False)]).unlink()
        cls.startClassPatcher(patch.object(CurrencyFeed, '_today', lambda self: TODAY))
        cls.feed = cls.env['clickerp.currency.feed']._ensure_feeds(cls.company)

    def _fetch(self, per_unit, **kw):
        """per_unit: {selisih hari: Rupiah per dolar} atau galat"""
        def fake(source, company, codes, start, end):
            self.asked = (source, company, sorted(codes), start, end)
            if isinstance(per_unit, Exception):
                raise per_unit
            return {code: {TODAY - timedelta(days=ago): 1 / Decimal(value) for ago, value in per_unit.items()} if code == 'USD' else {} for code in codes}
        with patch.object(sources, 'cross_rates', side_effect=fake):
            return self.feed._fetch(**kw)

    def _rates(self):
        rates = self.env['res.currency.rate'].with_company(self.company).search([('company_id', '=', self.company.id), ('currency_id', '=', self.usd.id)], order='name')
        return [((TODAY - r.name).days, round(r.inverse_company_rate, 2), r.clickerp_source) for r in rates]

    def _manual(self, ago, value):
        return self.env['res.currency.rate'].with_company(self.company).create(
            {'name': TODAY - timedelta(days=ago), 'currency_id': self.usd.id, 'company_id': self.company.id, 'inverse_company_rate': value})

    def test_01_first_fetch_fills_the_month_and_converts(self):
        self.assertEqual((self.feed.enabled, self.feed.source, self.feed.state), (True, 'bi', 'new'))
        self.assertEqual(self._fetch({3: 16000, 2: 16100, 1: 16200}), 3)
        self.assertEqual(self.asked[3:], (TODAY - timedelta(days=31), TODAY))
        self.assertEqual(self._rates(), [(3, 16000, 'bi'), (2, 16100, 'bi'), (1, 16200, 'bi')])
        self.assertEqual((self.feed.state, self.feed.last_date), ('ok', TODAY - timedelta(days=1)))
        self.assertAlmostEqual(self.usd._convert(10, self.idr, self.company, TODAY), 162000, 0)
        self.assertEqual(self.feed.latest_rate_ids.filtered(lambda r: r.currency_id == self.usd).name, TODAY - timedelta(days=1))
        self.assertEqual(self._fetch({1: 16200}), 0, 'Mengulang tidak menggandakan')
        self.assertEqual(self.asked[3], TODAY - timedelta(days=1))

    def test_02_manual_rates_are_never_overwritten(self):
        self._manual(1, 15000)
        self._fetch({1: 16000, 0: 15500})
        self.assertEqual(self._rates(), [(1, 15000, 'manual'), (0, 15500, 'bi')])
        auto = self.env['res.currency.rate'].search([('company_id', '=', self.company.id), ('clickerp_source', '=', 'bi')])
        auto.with_company(self.company).inverse_company_rate = 15600
        self.assertEqual(auto.clickerp_source, 'manual', 'Kurs otomatis yang diubah orang menjadi milik orang itu')
        self._fetch({0: 15500})
        self.assertEqual(self._rates()[-1], (0, 15600, 'manual'))

    def test_03_strange_jump_is_held_until_accepted(self):
        self._fetch({2: 16000})
        self.assertEqual(self._fetch({1: 160, 0: 16050}), 1, 'Hanya hari yang janggal yang ditahan')
        self.assertEqual((self.feed.state, self.feed.has_held), ('problem', True))
        self.assertIn('USD', self.feed.message)
        self.env['res.currency.rate'].search([('company_id', '=', self.company.id), ('name', '=', TODAY)]).unlink()
        self._fetch({0: 25000})
        self.assertEqual(self._rates(), [(2, 16000, 'bi')])
        self._fetch({0: 25000}, accept_jump=True)
        self.assertEqual((self._rates()[-1], self.feed.state, self.feed.has_held), ((0, 25000, 'bi'), 'ok', False))

    def test_04_failure_keeps_rates_and_warns_after_a_day(self):
        self._fetch({1: 16000})
        self._fetch(sources.SourceError('sumber tidak bisa dihubungi'))
        self.assertEqual((self.feed.state, len(self._rates())), ('retry', 1))
        self.assertIn('tidak bisa dihubungi', self.feed.message)
        self.feed.failing_since -= timedelta(hours=25)
        since = self.feed.failing_since
        self._fetch(sources.SourceError('sumber tidak bisa dihubungi'))
        self.assertEqual((self.feed.state, self.feed.failing_since), ('problem', since))
        self.assertIn('perlu diperiksa', currency_feed_problem(self.env)['title'])
        self._fetch({0: 16010})
        self.assertEqual((self.feed.state, self.feed.failing_since, self.feed.message), ('ok', False, False))

    def test_05_stale_source_and_unknown_currency(self):
        self._fetch({12: 16000})
        self.assertEqual(self.feed.state, 'problem', 'Sumber menjawab, tetapi tidak menerbitkan kurs baru')
        self.env['res.currency'].with_context(active_test=False).search([('name', '=', 'INR')]).active = True
        self._fetch({0: 16000})
        self.assertEqual(self.feed.state, 'ok')
        self.assertIn('INR', self.feed.message)

    def test_06_defaults(self):
        Feed = self.env['clickerp.currency.feed']
        manual = self.env['res.company'].create({'name': 'PT Isi Sendiri', 'currency_id': self.idr.id})
        self.env['res.currency.rate'].create({'name': TODAY - timedelta(days=7), 'currency_id': self.usd.id, 'company_id': manual.id, 'rate': 1 / 16000})
        self.assertFalse(Feed._ensure_feeds(manual).enabled, 'Perusahaan yang rutin mengisi kurs sendiri tidak diubah kebiasaannya')
        foreign = self.env['res.company'].create({'name': 'Uji Dolar', 'currency_id': self.usd.id})
        self.assertEqual((Feed._ensure_feeds(foreign).enabled, Feed._ensure_feeds(foreign).source), (False, 'ecb'))
        branch = self.env['res.company'].create({'name': 'Cabang', 'parent_id': self.company.id})
        with self.assertRaises(ValidationError):
            Feed.create({'company_id': branch.id})

    def test_07_switching_off_stops_the_schedule(self):
        self.env['clickerp.currency.feed']._ensure_feeds()        # perusahaan lain di database ini boleh belum punya pengaturan
        self.env['clickerp.currency.feed'].search([]).enabled = False
        self.assertEqual(self.feed.state, 'off')
        with patch.object(sources, 'cross_rates', side_effect=AssertionError('tidak boleh dipanggil')) as call:
            self.env['clickerp.currency.feed']._cron_fetch()
        self.assertFalse(call.called)

    def test_08_access(self):
        clerk = new_test_user(self.env, 'kurs_staf', groups='account.group_account_invoice', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        boss = new_test_user(self.env, 'kurs_manajer', groups='account.group_account_manager', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        self.assertEqual(self.feed.with_user(clerk).source, 'bi')
        for method in ('action_fetch', 'action_accept_held'):
            with self.assertRaises(AccessError):
                getattr(self.feed.with_user(clerk), method)()
        with patch.object(sources, 'cross_rates', return_value={'USD': {TODAY: Decimal(1) / 16000}}):
            self.assertEqual(self.feed.with_user(boss).action_fetch()['params']['type'], 'success')
        self.assertEqual(self.env['clickerp.currency.feed'].with_user(clerk).with_company(self.company).action_open_current()['res_id'], self.feed.id)
        other = self.env['clickerp.currency.feed']._ensure_feeds(self.env['res.company'].create({'name': 'PT Lain', 'currency_id': self.idr.id}))
        with self.assertRaises(AccessError):
            other.with_user(boss).enabled = False
