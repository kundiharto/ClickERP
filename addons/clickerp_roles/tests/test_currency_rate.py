from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_currency_rate.lib import sources


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCurrencyRateBridge(TransactionCase):

    def test_automatic_rate_reaches_the_pricing_engine(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        company = self.env['res.company'].create({'name': 'PT Uji Kurs Harga', 'currency_id': self.env.ref('base.IDR').id})
        self.env['res.currency.rate'].search([('company_id', '=', False)]).unlink()
        feed = self.env['clickerp.currency.feed']._ensure_feeds(company)
        service, today = self.env['pi.pricing.service'], feed._today()
        self.assertIsNone(service._rate(usd, company, today))
        with patch.object(sources, 'cross_rates', return_value={'USD': {today - timedelta(days=1): 1 / Decimal(16250)}}):
            feed._fetch()
        self.assertAlmostEqual(service._rate(usd, company, today), 16250, 2)

    def test_settings_menu(self):
        menu = self.env.ref('clickerp_roles.menu_clickerp_settings_currency')
        self.assertEqual(menu.action, self.env.ref('clickerp_currency_rate.action_feed_current'))
