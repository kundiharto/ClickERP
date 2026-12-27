from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools import BinaryBytes

ASK = 'clickerp_l10n_id_tax.activity_ask_withheld'


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestAskWithheld(TransactionCase):
    """Bukti potong yang lama ditunggu diminta oleh salesperson pelanggannya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['clickerp.tax.withheld'].search([]).write({'cancelled': True})
        cls.Slip = cls.env['clickerp.tax.withheld']
        cls.sales = new_test_user(cls.env, 'potong_sales', 'base.group_user')
        cls.customer = cls.env['res.partner'].create({'name': 'PT Pemotong Uji', 'is_company': True, 'user_id': cls.sales.id})
        cls.object = cls.env['clickerp.tax.object'].search([], limit=1)

    def _slip(self, days, partner=None):
        return self.Slip.create({'partner_id': (partner or self.customer).id, 'tax_object_id': self.object.id, 'amount': 25000,
                                 'date': fields.Date.context_today(self.Slip) - timedelta(days=days)})

    def _asks(self, partner=None):
        return (partner or self.customer).activity_search([ASK])

    def test_01_one_activity_per_customer(self):
        self._slip(30)
        self.Slip._cron_ask_salesperson()
        self.assertFalse(self._asks(), 'tepat 30 hari')
        first, second = self._slip(31), self._slip(45, self.env['res.partner'].create({'name': 'Keuangan', 'parent_id': self.customer.id}))
        self.Slip._cron_ask_salesperson()
        self.Slip._cron_ask_salesperson()
        activity = self._asks()
        self.assertEqual((len(activity), activity.user_id), (1, self.sales))
        self.assertIn('(2)', activity.summary)
        self.assertTrue(activity.with_user(self.sales).note, 'dapat dibuka tanpa hak akuntansi')
        first.file = BinaryBytes(b'%PDF-1.4')
        self.assertTrue(self._asks(), 'masih ada yang ditunggu')
        self.Slip.search([('id', '!=', second.id), ('state', '=', 'waiting')])._cancel('uji')
        second.file = BinaryBytes(b'%PDF-1.4')
        self.assertFalse(self._asks())

    def test_02_turned_off_or_nobody(self):
        self._slip(90)
        config = self.env['clickerp.tax.config']._get()
        config.withheld_remind_days = 0
        self.Slip._cron_ask_salesperson()
        self.assertFalse(self._asks())
        config.withheld_remind_days = 30
        self.customer.user_id = False
        self.Slip._cron_ask_salesperson()
        self.assertFalse(self._asks(), 'tanpa salesperson, cukup kartu Insights')
        with self.assertRaises(ValidationError):
            config.withheld_remind_days = -1
