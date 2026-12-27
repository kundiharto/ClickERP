from datetime import datetime, time, timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_insights_operation import OperationCase

CODE = 'order_delayed'


@tagged('post_install', '-at_install', 'clickerp_roles', 'order_delay')
class TestOrderDelay(OperationCase):
    """Barang pesanan yang baru lengkap sesudah jadwal kirimnya dikabarkan ke sales pemilik pesanan."""

    def day(self, days):
        return self.env.company._clickerp_local_day() + timedelta(days=days)

    def moment(self, days):
        return datetime.combine(self.day(days), time(5))

    def confirmed(self, promise=10, arrival=5, qty=2):
        """Pesanan indent yang barangnya datang dari order pembelian."""
        purchase = self.env['purchase.order'].with_user(self.supply).create({'partner_id': self.vendor.id, 'user_id': self.supply.id, 'order_line': [
            (0, 0, {'product_id': self.goods.id, 'product_qty': qty, 'price_unit': 54321, 'date_planned': self.moment(arrival)})]})
        purchase.sudo().button_confirm()
        order = self.order(qty=qty, commitment_date=self.moment(promise))
        self.sync()
        return order, purchase

    def sync(self):
        self.env.flush_all()
        self.env.invalidate_all()
        self.env['sale.order']._cron_sync_ready_date()

    def postpone(self, purchase, days):
        purchase.order_line.with_user(self.supply).write({'date_planned': self.moment(days)})
        self.sync()

    def test_on_time_order_stays_quiet(self):
        order, _purchase = self.confirmed()
        self.assertEqual((order.ready_state, order.ready_date, order.ready_late_days), ('waiting', self.day(5), 0))
        self.assertFalse(self.evaluate(CODE, order))

    def test_late_arrival_reaches_the_salesperson_once(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        self.assertEqual((order.ready_date, order.ready_promise, order.ready_late_days), (self.day(25), self.day(10), 15))
        self.assertEqual(self.who(CODE, order), self.sales | self.head, 'sales dan manajernya')
        row, boss = self.mine(CODE, order, self.sales), self.mine(CODE, order, self.head)
        self.assertEqual((row.action_id.code, boss.action_id.code), ('message', 'open'))
        text = ' '.join(filter(None, [row.title, row.body, row.impact, row.guidance]))
        for shown in (self.day(10), self.day(25)):
            self.assertIn(str(shown.year), text)
            self.assertIn(self.Engine._display(type('F', (), {'type': 'date'})(), fields.Date.to_string(shown), order), text)
        self.sync()
        self.evaluate(CODE, order)
        self.assertEqual(self.rows(CODE, order, live=False), row | boss, 'tanggal yang sama tidak menambah saran')

    def test_team_leader_hears_it_without_an_employee_structure(self):
        leader = self.person('Pemimpin Tim Insight', 'role_sales_manager')
        order, purchase = self.confirmed()
        self.sales.employee_id.write({'parent_id': False, 'department_id': False})
        order.sudo().team_id = self.env['crm.team'].sudo().create({'name': 'Tim Uji', 'user_id': leader.id})
        self.postpone(purchase, 25)
        self.assertLessEqual(self.sales | leader, self.evaluate(CODE, order).user_id)

    def test_vendor_and_buying_price_stay_hidden(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        row = self.mine(CODE, order, self.sales)
        channel = {c.code: c for c in self.Run.with_user(self.sales)._message_channels(order.with_user(self.sales))}['email']
        everything = ' '.join(map(str, [row.title, row.body, row.impact, row.evidence, order.ready_label, channel.open(order.with_user(self.sales))]))
        for hidden in ('PT Pemasok Insight', '54321', '54.321', purchase.name):
            self.assertNotIn(hidden, everything)

    def test_ignored_until_the_date_moves_again(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        self.mine(CODE, order, self.sales).with_user(self.sales).ignore('Sudah ditelepon')
        self.sync()
        self.assertEqual(self.who(CODE, order), self.head, 'yang mengabaikan hanya sales-nya')
        self.postpone(purchase, 40)
        self.assertEqual(self.who(CODE, order), self.sales | self.head)

    def test_message_to_the_customer_settles_it(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        self.assertTrue(self.evaluate(CODE, order))
        self.env.cr.execute("UPDATE sale_order SET ready_changed_at = ready_changed_at - interval '1 hour' WHERE id = %s", [order.id])
        self.env.invalidate_all()
        message = order.sudo().message_post(body='Kabar jadwal', message_type='comment', subtype_xmlid='mail.mt_comment')
        self.env['mail.notification'].sudo().create({'mail_message_id': message.id, 'res_partner_id': self.partner.id, 'notification_type': 'email', 'notification_status': 'sent'})
        self.assertFalse(self.evaluate(CODE, order))
        self.postpone(purchase, 40)
        self.assertEqual(self.who(CODE, order), self.sales | self.head, 'mundur lagi sesudah dikabari')

    def test_new_delivery_date_settles_it(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        self.assertTrue(self.evaluate(CODE, order))
        order.with_user(self.sales).commitment_date = self.moment(26)
        self.sync()
        self.assertEqual(order.ready_late_days, 0)
        self.assertFalse(self.evaluate(CODE, order))

    def test_arrival_date_change_wakes_the_check(self):
        order, purchase = self.confirmed()
        cron = self.env.ref('clickerp_roles.ir_cron_ready_date')
        Trigger = self.env['ir.cron.trigger'].sudo()
        before = Trigger.search_count([('cron_id', '=', cron.id)])
        purchase.order_line.with_user(self.supply).write({'date_planned': self.moment(25)})
        self.assertGreater(Trigger.search_count([('cron_id', '=', cron.id)]), before)
        self.sync()
        self.assertTrue(self.queue(order), 'aturannya langsung diantrekan, tidak menunggu jadwal')

    def test_confirming_the_purchase_wakes_the_check(self):
        cron, Trigger = self.env.ref('clickerp_roles.ir_cron_ready_date'), self.env['ir.cron.trigger'].sudo()
        purchase = self.purchase()
        before = Trigger.search_count([('cron_id', '=', cron.id)])
        purchase.sudo().button_confirm()
        self.assertGreater(Trigger.search_count([('cron_id', '=', cron.id)]), before)

    def test_overdue_arrival_has_no_new_date_to_promise(self):
        """Tanggal datangnya sudah lewat dan barangnya belum tiba: pelanggan tidak dikabari dengan tanggal yang sudah basi."""
        order, purchase = self.confirmed(promise=-6, arrival=-2)
        self.assertEqual((order.ready_state, order.ready_date, order.ready_late_days, order.ready_late_date), ('waiting', self.day(-2), 0, False))
        self.assertIn('belum datang', order.ready_label)
        self.assertFalse(self.evaluate(CODE, order))
        self.postpone(purchase, 7)
        self.assertEqual((order.ready_late_date, order.ready_late_days), (self.day(7), 13))
        self.assertTrue(self.evaluate(CODE, order))

    def test_goods_in_stock_and_goods_nobody_ordered(self):
        short = self.order()
        self.sync()
        self.assertEqual((short.ready_state, short.ready_date, short.ready_label), ('short', False, 'Belum dipesan'))
        self.stock(5)
        self.sync()
        self.assertEqual((short.ready_state, short.ready_label), ('ready', 'Siap'))
        self.assertFalse(self.evaluate(CODE, short))

    def test_delivered_order_has_no_forecast(self):
        self.stock(5)
        order = self.order()
        self.sync()
        order.picking_ids.move_ids.write({'quantity': 2, 'picked': True})
        order.picking_ids.sudo().button_validate()
        self.sync()
        self.assertEqual((order.ready_state, order.ready_date, order.ready_label), (False, False, ''))

    def test_email_draft_names_both_dates(self):
        order, purchase = self.confirmed()
        self.postpone(purchase, 25)
        channel = {c.code: c for c in self.Run.with_user(self.sales)._message_channels(order.with_user(self.sales))}['email']
        self.assertFalse(channel.blocked)
        body = channel.open(order.with_user(self.sales))['context']['default_body']
        for value in (order.name, *(self.long(day) for day in (self.day(10), self.day(25)))):
            self.assertIn(value, body)

    def long(self, day):
        from odoo.tools import format_date
        return format_date(self.env, day, lang_code='id_ID', date_format='d MMMM y')

    def test_whatsapp_draft_uses_the_delay_template(self):
        order, purchase = self.confirmed()
        template = self.env.ref('clickerp_roles.template_order_delay')
        self.partner.phone = '081234567890'
        self.env['clickerp.wa.model.binding'].search([]).write({'dispatch_mode': 'manual_only'})

        def suggested():
            wizard = self.env['clickerp.wa.composer'].create({'res_model': 'sale.order', 'res_id': order.id, 'intent': 'delay' if order._is_delayed() else False})
            wizard._autofill()
            return wizard
        self.assertNotEqual(suggested().template_id, template)
        self.postpone(purchase, 25)
        wizard = suggested()
        self.assertEqual(wizard.template_id, template)
        self.assertIn(self.long(self.day(10)), wizard.body)
        self.assertIn(self.long(self.day(25)), wizard.body)
        self.assertNotIn('{{', wizard.body)

    def test_column_and_filter_in_the_order_list(self):
        action = self.env.ref('sale.action_orders')
        opened = action.view_ids.filtered(lambda v: v.view_mode == 'list').view_id or action.view_id
        for view in opened | self.env.ref('sale.view_order_tree'):
            self.assertIn('ready_label', self.env['sale.order'].with_user(self.sales).get_views([(view.id, 'list')])['views']['list']['arch'], view.xml_id)
        search = self.env['sale.order'].with_user(self.sales).get_views([(self.env.ref('sale.sale_order_view_search_inherit_sale').id, 'search')])['views']['search']['arch']
        self.assertIn('ready_late_days', search)
        self.assertIn('ready_date', search, 'yang lewat dan belum datang ikut tersaring')

    def test_forecast_is_written_only_by_the_system(self):
        order, _purchase = self.confirmed()
        with self.assertRaises(AccessError):
            order.with_user(self.sales).write({'ready_late_days': 0, 'ready_date': False})
