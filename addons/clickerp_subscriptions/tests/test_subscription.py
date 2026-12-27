from datetime import date
from unittest.mock import patch

from psycopg2 import errors

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_subscriptions')
class TestSubscription(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = cls.env.ref('clickerp_subscriptions.plan_monthly')
        cls.year = cls.env.ref('clickerp_subscriptions.plan_yearly')
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Langganan', 'email': 'sub@example.com'})
        cls.saas = cls.env['product.product'].create({'name': 'SaaS Bulanan', 'type': 'service', 'list_price': 100000, 'clickerp_recurring': True, 'invoice_policy': 'order'})
        cls.addon = cls.env['product.product'].create({'name': 'Add-on', 'type': 'service', 'list_price': 50000, 'clickerp_recurring': True, 'invoice_policy': 'order'})
        cls.setup = cls.env['product.product'].create({'name': 'Biaya Setup', 'type': 'service', 'list_price': 300000, 'invoice_policy': 'order'})

    def _sub(self, plan=None, lines=None, start=date(2034, 1, 1)):
        lines = lines or [(self.saas, 2)]
        order = self.env['sale.order'].create({
            'partner_id': self.customer.id, 'plan_id': (plan or self.plan).id, 'sub_start_date': start,
            'order_line': [(0, 0, {'product_id': p.id, 'product_uom_qty': q, 'price_unit': p.list_price, 'tax_ids': [(5,)]}) for p, q in lines]})
        order.action_confirm()
        return order

    def test_01_confirm_starts_subscription_and_mrr(self):
        order = self._sub(lines=[(self.saas, 2), (self.setup, 1)])
        self.assertEqual(order.sub_state, 'progress')
        self.assertEqual(order.sub_next_invoice_date, date(2034, 1, 1))
        self.assertEqual(order.sub_mrr, 200000, 'hanya produk berulang masuk MRR')
        self.assertEqual(order.sub_arr, 2400000)
        self.assertEqual(order.sub_log_ids.event, 'new')

    def test_02_yearly_plan_mrr_is_monthly_equivalent(self):
        order = self._sub(plan=self.year, lines=[(self.saas, 12)])
        self.assertEqual(order.sub_mrr, 100000)

    def test_03_invoice_cycle_advances_and_only_recurring_after_first(self):
        order = self._sub(lines=[(self.saas, 2), (self.setup, 1)])
        first = order._sub_create_invoice()
        self.assertEqual(first.amount_total, 500000, 'faktur pertama memuat biaya setup')
        self.assertEqual(order.sub_next_invoice_date, date(2034, 2, 1))
        second = order._sub_create_invoice()
        self.assertEqual(second.amount_total, 200000, 'faktur berikutnya hanya produk berulang')
        self.assertEqual(order.sub_next_invoice_date, date(2034, 3, 1))
        self.assertEqual(order.sub_invoice_count, 2)

    def test_04_cron_catches_up_all_due_cycles(self):
        order = self._sub(start=date(2020, 1, 1))
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertGreater(order.sub_invoice_count, 12)
        self.assertGreater(order.sub_next_invoice_date, fields.Date.context_today(order))

    def test_05_exception_stops_billing(self):
        order = self._sub(start=date(2020, 1, 1))
        order.action_mark_payment_failed()
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(order.sub_invoice_count, 0)
        order.action_clear_exception()
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertTrue(order.sub_invoice_count)

    def test_06_prorata_first_invoice_aligned(self):
        self.plan.align_period_start = True
        order = self._sub(start=date(2034, 1, 16), lines=[(self.saas, 31)])
        inv = order._sub_create_invoice()
        self.assertEqual(order.sub_next_invoice_date, date(2034, 2, 1))
        self.assertLess(inv.amount_total, 31 * 100000)
        self.assertGreater(inv.amount_total, 0)

    def test_07_close_requires_invoice_and_reason(self):
        order = self._sub()
        reason = self.env.ref('clickerp_subscriptions.reason_expensive')
        with self.assertRaises(UserError):
            order.action_sub_close(reason)        # belum ditagih
        order._sub_create_invoice()
        with self.assertRaises(UserError):
            order.action_sub_close(None)
        order.action_sub_close(reason)
        self.assertEqual(order.sub_state, 'churn')
        self.assertFalse(order.sub_next_invoice_date)
        churn = order.sub_log_ids.filtered(lambda l: l.event == 'churn')
        self.assertEqual(churn.mrr_change, -200000)
        self.assertEqual(churn.arr_change, -2400000)

    def test_08_scheduled_close_runs_by_cron(self):
        order = self._sub(start=date(2020, 1, 1))
        order._sub_create_invoice()
        reason = self.env.ref('clickerp_subscriptions.reason_unused')
        order.action_sub_close(reason, fields.Date.add(fields.Date.context_today(order), days=10))
        self.assertEqual(order.sub_state, 'progress', 'penutupan masih terjadwal')
        order.sub_close_date = date(2020, 6, 1)
        self.env['sale.order']._cron_auto_close_and_scheduled()
        self.assertEqual(order.sub_state, 'churn')

    def test_09_reopen(self):
        order = self._sub()
        order._sub_create_invoice()
        order.action_sub_close(self.env.ref('clickerp_subscriptions.reason_unused'))
        order.action_sub_reopen()
        self.assertEqual(order.sub_state, 'progress')
        self.assertEqual(order.sub_log_ids.sorted('id')[-1].event, 'reopen')

    def test_10_pause_stops_billing(self):
        order = self._sub(start=date(2020, 1, 1))
        order.action_sub_pause()
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(order.sub_invoice_count, 0)
        self.env['clickerp.subscription.resume.wizard'].browse(order.action_sub_resume()['res_id']).action_resume()   # jadwalnya terlewat: ditanya dulu
        self.assertEqual(order.sub_state, 'progress')

    def test_11_renewal_closes_origin_without_churn(self):
        order = self._sub(start=date(2034, 1, 1))
        order._sub_create_invoice()
        action = order.action_sub_renew()
        renewal = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual((renewal.sub_kind, renewal.sub_origin_id), ('renewal', order))
        renewal.action_confirm()
        self.assertEqual(renewal.sub_state, 'progress')
        self.assertEqual(order.sub_state, 'closed')
        self.assertFalse(order.sub_log_ids.filtered(lambda l: l.event == 'churn'), 'perpanjangan bukan churn')
        self.assertEqual(renewal.sub_start_date, date(2034, 2, 1), 'mulai saat periode lama berakhir')
        with self.assertRaises(UserError):
            order.action_sub_reopen()

    def test_12_renew_requires_invoiced(self):
        order = self._sub()
        with self.assertRaises(UserError):
            order.action_sub_renew()

    def test_13_upsell_prorates_and_merges(self):
        order = self._sub(start=date(2034, 1, 1))
        order._sub_create_invoice()
        with self.assertRaises(UserError):
            self._sub().action_sub_upsell()       # belum ditagih
        up = self.env['sale.order'].browse(order.action_sub_upsell()['res_id'])
        self.env['sale.order.line'].create({'order_id': up.id, 'product_id': self.addon.id, 'product_uom_qty': 2, 'price_unit': 50000, 'tax_ids': [(5,)]})
        before = order.sub_mrr
        up.action_confirm()
        self.assertEqual(up.sub_state, 'merged')
        self.assertEqual(order.sub_mrr, before + 100000)
        expansion = order.sub_log_ids.filtered(lambda l: l.event == 'expansion')
        self.assertEqual(expansion.mrr_change, 100000)

    def test_14_auto_close_unpaid(self):
        self.plan.auto_close_days = 5
        order = self._sub(start=date(2020, 1, 1))
        inv = order._sub_create_invoice()
        inv.invoice_date_due = date(2020, 1, 2)
        self.env['sale.order']._cron_auto_close_and_scheduled()
        self.assertEqual(order.sub_state, 'churn')
        self.assertEqual(order.sub_close_reason_id, self.env.ref('clickerp_subscriptions.reason_unpaid'))

    def test_15_plan_prices_override_lines(self):
        self.env['clickerp.subscription.plan.price'].create({'plan_id': self.plan.id, 'product_id': self.saas.id, 'price': 80000})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'plan_id': self.plan.id,
                                               'order_line': [(0, 0, {'product_id': self.saas.id, 'product_uom_qty': 1, 'tax_ids': [(5,)]})]})
        self.assertEqual(order.order_line.price_unit, 80000)

    def test_16_cancel_unbilled(self):
        order = self._sub()
        order.action_sub_cancel_unbilled()
        self.assertEqual(order.state, 'cancel')
        billed = self._sub()
        billed._sub_create_invoice()
        with self.assertRaises(UserError):
            billed.action_sub_cancel_unbilled()

    def test_17_wizard_and_system_reason_hidden(self):
        order = self._sub()
        order._sub_create_invoice()
        wiz = self.env['clickerp.subscription.close.wizard'].with_context(active_id=order.id).create(
            {'reason_id': self.env.ref('clickerp_subscriptions.reason_expensive').id, 'at_end_of_period': False})
        wiz.action_close()
        self.assertEqual(order.sub_state, 'churn')

    def test_18_non_subscription_orders_untouched(self):
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': self.setup.id, 'product_uom_qty': 1})]})
        order.action_confirm()
        self.assertFalse(order.is_subscription)
        self.assertEqual(order.sub_state, 'draft')
        self.assertEqual(order.sub_mrr, 0)

    # penagihan malam: bentrok transaksi bersifat sesaat; galat data harus dilihat manusia
    def _run_with(self, exc):
        order = self._sub(start=fields.Date.today())
        Order = type(self.env['sale.order'])
        original = Order._sub_create_invoice

        def boom(rec):
            if rec == order:
                raise exc
            return original(rec)
        with patch.object(Order, '_sub_create_invoice', boom):
            self.env['sale.order']._cron_invoice_subscriptions()
        return order

    def test_transient_conflict_is_retried_not_flagged(self):
        cron = self.env.ref('clickerp_subscriptions.cron_invoice')
        Trigger = self.env['ir.cron.trigger']
        for exc in (errors.SerializationFailure('bentrok'), errors.LockNotAvailable('terkunci'), errors.DeadlockDetected('buntu')):
            before = Trigger.search_count([('cron_id', '=', cron.id)])
            order = self._run_with(exc)
            self.assertFalse(order.sub_exception, type(exc).__name__)
            self.assertEqual(order.sub_next_invoice_date, fields.Date.today())
            self.assertGreater(Trigger.search_count([('cron_id', '=', cron.id)]), before, 'penagihan dijadwalkan ulang')
            self.env['sale.order']._cron_invoice_subscriptions()
            self.assertEqual(len(order.sub_invoice_ids), 1)

    def test_data_error_is_still_flagged(self):
        self.assertTrue(self._run_with(UserError('tanpa baris')).sub_exception)

    # tagihan gagal: penanggung jawabnya mendapat aktivitas sampai masalahnya beres
    def _todo(self, order):
        return order.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_subscriptions.activity_exception'))

    def _user(self, name, group):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': name, 'login': name.lower().replace(' ', '_'), 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref(group).id])]})

    def test_failed_billing_tells_salesperson_and_one_manager(self):
        seller = self._user('Langganan Sales', 'clickerp_subscriptions.group_subscription_user')
        leader = self._user('Langganan Manajer', 'clickerp_subscriptions.group_subscription_manager')
        team = self.env['crm.team'].create({'name': 'Tim Langganan', 'user_id': leader.id})
        order = self._sub(start=fields.Date.today())
        order.write({'user_id': seller.id, 'team_id': team.id})
        with patch.object(type(order), '_sub_create_invoice', side_effect=UserError('tanpa baris')):
            self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(self._todo(order).user_id, seller | leader)
        self.assertIn('tanpa baris', self._todo(order)[0].note)
        self.assertEqual(set(self._todo(order).mapped('date_deadline')), {order.company_id._clickerp_local_day()}, 'tidak langsung terlambat')
        order.action_mark_payment_failed()
        self.assertEqual(len(self._todo(order)), 2, 'tidak menumpuk')
        order.with_user(leader).action_clear_exception()
        self.assertFalse(self._todo(order))

    def test_failed_billing_without_salesperson_still_reaches_someone(self):
        order = self._sub(start=fields.Date.today())
        order.write({'user_id': False, 'team_id': False})
        order.action_mark_payment_failed()
        self.assertTrue(self._todo(order).user_id.has_group('clickerp_subscriptions.group_subscription_manager'))

    def test_closing_subscription_clears_activity(self):
        order = self._sub(start=fields.Date.today())
        order._sub_create_invoice()
        order.action_mark_payment_failed()
        self.assertTrue(self._todo(order))
        order.action_sub_close(self.env.ref('clickerp_subscriptions.reason_other'))
        self.assertFalse(self._todo(order))


@tagged('post_install', '-at_install', 'clickerp_subscriptions', 'zf_gate')
class TestPlanKeepsManualPrice(TransactionCase):
    """Harga yang diketik pengguna tidak ditimpa harga plan (ZF-039)."""

    def setUp(self):
        super().setUp()
        self.plan = self.env.ref('clickerp_subscriptions.plan_monthly')
        self.product = self.env['product.product'].create({'name': 'Langganan Uji Harga', 'type': 'service', 'list_price': 100000,
                                                          'clickerp_recurring': True, 'invoice_policy': 'order'})
        self.env['clickerp.subscription.plan.price'].create({'plan_id': self.plan.id, 'product_id': self.product.id, 'price': 80000})
        self.customer = self.env['res.partner'].create({'name': 'Pelanggan Harga Manual'})

    def _order(self, price):
        line = {'product_id': self.product.id, 'product_uom_qty': 1}
        if price is not None:
            line['price_unit'] = price
        return self.env['sale.order'].create({'partner_id': self.customer.id, 'plan_id': self.plan.id, 'order_line': [(0, 0, line)]})

    def test_manual_price_is_kept(self):
        self.assertEqual(self._order(95000).order_line.price_unit, 95000)

    def test_default_price_gets_plan_price(self):
        self.assertEqual(self._order(None).order_line.price_unit, 80000)
        self.assertEqual(self._order(100000).order_line.price_unit, 80000)
