from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_subscriptions')
class TestBillingGuard(TransactionCase):
    """Pelanggan hanya ditagih untuk masa yang memang dilayani, kecuali petugas memilih sebaliknya dengan sadar."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env.user)
        cls.plan = cls.env['clickerp.subscription.plan'].create({'name': 'Bulanan Uji', 'billing_unit': 'month', 'send_invoice_email': False})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Uji Tagih'})
        Product = cls.env['product.product']
        cls.service = Product.create({'name': 'Jasa Bulanan', 'type': 'service', 'list_price': 100000, 'clickerp_recurring': True, 'invoice_policy': 'order'})
        cls.setup = Product.create({'name': 'Biaya Survei', 'type': 'service', 'list_price': 300000, 'invoice_policy': 'order'})

    def _sub(self, start=None, lines=None, plan=None):
        order = self.env['sale.order'].create({
            'partner_id': self.customer.id, 'plan_id': (plan or self.plan).id, 'sub_start_date': start or self.today,
            'order_line': lines or [self._line(self.service)]})
        order.action_confirm()
        return order

    def _line(self, product, **vals):
        return (0, 0, {'product_id': product.id, 'product_uom_qty': 1, 'price_unit': product.list_price, 'tax_ids': [(5,)], **vals})

    def _wizard(self, action):
        self.assertIsInstance(action, dict, 'harus bertanya dulu')
        self.assertEqual(action['target'], 'new')
        return self.env[action['res_model']].with_context(**action.get('context', {})).browse(action['res_id'])

    def _user(self, login, group):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref(group).id])]})

    # ------------------------------------------------------------------ Tagih Sekarang
    def test_due_period_is_billed_without_question(self):
        order = self._sub()
        self.assertIs(order.action_invoice_now(), True)
        self.assertEqual(len(order.sub_invoice_ids), 1)

    def test_second_click_asks_instead_of_billing(self):
        order = self._sub()
        order.action_invoice_now()
        wizard = self._wizard(order.action_invoice_now())
        self.assertEqual(len(order.sub_invoice_ids), 1, 'klik kedua tidak menerbitkan faktur')
        start = self.today + relativedelta(months=1)
        self.assertEqual((wizard.period_start, wizard.period_end), (start, start + relativedelta(months=1) - timedelta(days=1)))
        self.assertEqual(wizard.amount, 100000)

    def test_confirmed_early_billing_makes_exactly_one_invoice(self):
        order = self._sub()
        order.action_invoice_now()
        wizard = self._wizard(order.action_invoice_now())
        wizard.action_invoice()
        self.assertEqual(len(order.sub_invoice_ids), 2)
        with self.assertRaises(UserError):
            wizard.action_invoice()
        self.assertEqual(len(order.sub_invoice_ids), 2)

    def test_first_period_in_the_future_also_asks_and_shows_setup_fee(self):
        order = self._sub(start=self.today + timedelta(days=30), lines=[self._line(self.service), self._line(self.setup)])
        self.assertEqual(self._wizard(order.action_invoice_now()).amount, 400000)
        self.assertFalse(order.sub_invoice_ids)

    def test_amount_shown_equals_invoice_including_tax_and_discount(self):
        tax = self.env['account.tax'].create({'name': 'Pajak Uji 11', 'amount': 11, 'type_tax_use': 'sale'})
        order = self._sub(start=self.today + timedelta(days=3), lines=[self._line(self.service, discount=10, tax_ids=[(6, 0, tax.ids)], product_uom_qty=3)])
        wizard = self._wizard(order.action_invoice_now())
        wizard.action_invoice()
        self.assertEqual(wizard.amount, order.sub_invoice_ids.amount_total)
        self.assertEqual(wizard.amount, 299700)

    def test_seller_may_confirm_but_plain_salesperson_may_not(self):
        seller = self._user('uji_tagih_petugas', 'clickerp_subscriptions.group_subscription_user')
        plain = self._user('uji_tagih_biasa', 'sales_team.group_sale_salesman_all_leads')
        order = self._sub(start=self.today + timedelta(days=30))
        order.user_id = seller
        wizard = self._wizard(order.with_user(seller).action_invoice_now())
        own = self.env[wizard._name].with_user(plain).create({'order_id': order.id, 'period_start': wizard.period_start, 'period_end': wizard.period_end})
        with self.assertRaises(AccessError):
            own.action_invoice()
        self.assertFalse(order.sub_invoice_ids)
        wizard.with_user(seller).action_invoice()
        self.assertEqual(len(order.sub_invoice_ids), 1)

    def test_batch_with_a_future_period_bills_nothing(self):
        due, future = self._sub(), self._sub(start=self.today + timedelta(days=30))
        with self.assertRaises(UserError):
            (due | future).action_invoice_now()
        self.assertFalse((due | future).sub_invoice_ids)

    # ------------------------------------------------------------------ Lanjutkan
    def _paused(self, months=4, **kw):
        order = self._sub(start=self.today - relativedelta(months=months), **kw)
        order._sub_create_invoice()
        order.action_sub_pause()
        return order

    def test_resume_starts_billing_today_by_default(self):
        order = self._paused()
        wizard = self._wizard(order.action_sub_resume())
        self.assertEqual(order.sub_state, 'paused', 'belum berjalan sebelum dijawab')
        self.assertEqual((wizard.mode, wizard.start_date), ('skip', self.today))
        self.assertEqual((wizard.missed_count, wizard.missed_amount), (4, 400000))
        wizard.action_resume()
        self.assertEqual((order.sub_state, order.sub_next_invoice_date), ('progress', self.today))
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(len(order.sub_invoice_ids), 2, 'satu faktur, bukan semua bulan masa jeda')

    def test_resume_can_still_bill_the_pause(self):
        order = self._paused()
        wizard = self._wizard(order.action_sub_resume())
        wizard.mode = 'all'
        wizard.action_resume()
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(len(order.sub_invoice_ids), 1 + 4)

    def test_resume_on_a_later_date(self):
        order = self._paused()
        wizard = self._wizard(order.action_sub_resume())
        wizard.start_date = self.today - timedelta(days=1)
        with self.assertRaises(UserError):
            wizard.action_resume()
        wizard.start_date = self.today + timedelta(days=5)
        wizard.action_resume()
        self.assertEqual(order.sub_next_invoice_date, self.today + timedelta(days=5))

    def test_short_pause_resumes_without_question(self):
        order = self._sub()
        order._sub_create_invoice()
        order.action_sub_pause()
        due = order.sub_next_invoice_date
        self.assertIs(order.action_sub_resume(), True)
        self.assertEqual((order.sub_state, order.sub_next_invoice_date), ('progress', due), 'periode yang sudah dibayar tetap utuh')

    def test_resume_keeps_calendar_alignment(self):
        plan = self.plan.copy({'name': 'Bulanan Selaras', 'align_period_start': True})
        order = self._paused(plan=plan)
        self._wizard(order.action_sub_resume()).action_resume()
        for _i in range(2):
            order._sub_create_invoice()
            self.assertEqual(order.sub_next_invoice_date.day, 1)
        self.assertEqual(order.sub_invoice_ids.sorted('id')[-1].amount_total, 100000, 'hanya periode pertama setelah jeda yang dihitung sebagian')

    def test_resume_answered_twice_is_refused(self):
        order = self._paused()
        wizard = self._wizard(order.action_sub_resume())
        wizard.action_resume()
        with self.assertRaises(UserError):
            wizard.action_resume()

    # ------------------------------------------------------------------ Perpanjang
    def _renew(self, lines):
        order = self._sub(lines=lines)
        order._sub_create_invoice()
        return self.env['sale.order'].browse(order.action_sub_renew()['res_id'])

    def test_renewal_leaves_one_time_fees_behind(self):
        section = lambda name: (0, 0, {'display_type': 'line_section', 'name': name})
        renewal = self._renew([section('Jasa'), self._line(self.service, price_unit=90000), section('Persiapan'), self._line(self.setup)])
        self.assertEqual(renewal.order_line.mapped('name')[0], 'Jasa')
        self.assertEqual(renewal.order_line.product_id, self.service)
        self.assertNotIn('Persiapan', renewal.order_line.mapped('name'), 'judul yang isinya habis tidak ikut')
        self.assertEqual(renewal.order_line.filtered('product_id').price_unit, 90000)
        self.assertIn('Biaya Survei', ''.join(renewal.message_ids.mapped('body')), 'yang ditinggalkan disebutkan')

    def test_renewal_without_recurring_lines_keeps_everything(self):
        self.assertEqual(self._renew([self._line(self.setup)]).order_line.product_id, self.setup)

    def test_plain_duplicate_still_copies_everything(self):
        order = self._sub(lines=[self._line(self.service), self._line(self.setup)])
        self.assertEqual(order.copy().order_line.product_id, self.service | self.setup)

    # ------------------------------------------------------------------ penutupan terjadwal
    def test_no_invoice_for_the_period_after_scheduled_close(self):
        order = self._sub(start=self.today - relativedelta(months=1))
        order._sub_create_invoice()
        order.write({'sub_close_date': order.sub_next_invoice_date, 'sub_close_reason_id': self.env.ref('clickerp_subscriptions.reason_unused').id})
        self.assertEqual(order.sub_next_invoice_date, self.today)
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(len(order.sub_invoice_ids), 1, 'periode sesudah kontrak berhenti tidak ditagih')
        with self.assertRaises(UserError):
            order.action_invoice_now()
        self.env['sale.order']._cron_auto_close_and_scheduled()
        self.assertEqual(order.sub_state, 'churn')

    def test_arrears_before_scheduled_close_are_still_billed(self):
        order = self._sub(start=self.today - relativedelta(months=2))
        order.write({'sub_close_date': self.today, 'sub_close_reason_id': self.env.ref('clickerp_subscriptions.reason_unused').id})
        self.env['sale.order']._cron_invoice_subscriptions()
        self.assertEqual(len(order.sub_invoice_ids), 2)
