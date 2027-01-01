from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import StageCase


@tagged('post_install', '-at_install', 'clickerp_payment_stage')
class TestReminder(StageCase):

    def ready(self, **vals):
        self.have(self.cable, 2)
        order = self.staged(**vals)
        self.sync()
        return order

    # ------------------------------------------------------------------ pelanggan
    def test_01_a_person_sends_the_message(self):
        order = self.ready()
        todo = order.activity_ids.filtered(lambda a: 'barangnya siap' in (a.summary or ''))
        self.assertEqual((len(todo), todo.user_id, order.pay_stage_tell, order.stage_told_at), (1, self.sales, True, False))
        action = order.with_user(self.sales).action_tell_goods_ready()
        composer = self.env['mail.compose.message'].with_user(self.sales).with_context(action['context']).create({})
        self.assertIn('200.000', composer.body.replace('\xa0', ' ').replace(',', '.'), 'DP yang belum dibayar ikut diminta')
        self.assertIn(self.partner, composer.partner_ids)
        composer.action_send_mail()
        self.env.invalidate_all()
        self.assertTrue(order.stage_told_at)
        self.assertFalse(order.pay_stage_tell or order.activity_ids.filtered(lambda a: 'barangnya siap' in (a.summary or '')))

    def test_02_sent_by_itself(self):
        self.control.stage_customer = 'auto'
        order = self.ready()
        mail = self.env['mail.mail'].sudo().search([('model', '=', 'sale.order'), ('res_id', '=', order.id)])
        self.assertEqual(len(mail), 1)
        self.assertIn('sudah siap', mail.subject)
        self.assertTrue(order.stage_told_at)
        self.sync()
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('model', '=', 'sale.order'), ('res_id', '=', order.id)]), 1, 'sekali saja')

    def test_06_broken_template_falls_back_to_a_person(self):
        self.control.stage_customer = 'auto'
        self.env.ref('clickerp_payment_stage.mail_goods_ready').body_html = '<p t-out="object.tidak_ada_isian"/>'
        with mute_logger('odoo.addons.clickerp_payment_stage.models.sale_order', 'odoo.addons.mail.models.mail_render_mixin'):
            order = self.ready()
        self.assertEqual(self.states(order)[1], 'to_bill')
        self.assertTrue(order.activity_ids.filtered(lambda a: 'barangnya siap' in (a.summary or '')))

    def test_03_off(self):
        self.control.stage_customer = 'off'
        order = self.ready()
        self.assertFalse(order.activity_ids.filtered(lambda a: 'barangnya siap' in (a.summary or '')) or order.stage_told_at)

    def test_04_whatsapp(self):
        order = self.ready()
        order.partner_id.phone = '081234567890'
        data = self.env['clickerp.wa.adapter'].with_user(self.sales)._read(order.with_user(self.sales))
        self.assertEqual((data['facts']['stage'], data['facts']['goods']), ('order', 'ready'))
        self.assertIn('200.000', data['variables']['sisa'].replace(',', '.'))
        composer = self.env['clickerp.wa.composer'].with_user(self.sales).browse(self.env['clickerp.wa.composer'].with_user(self.sales).action_open('sale.order', order.id)['res_id'])
        self.assertEqual(composer.template_id, self.env.ref('clickerp_payment_stage.wa_goods_ready'))

    def test_05_task_once(self):
        order = self.ready()
        for _i in range(3):
            self.sync()
            self.env['sale.order']._cron_sync_stages()
        self.assertEqual(len(self.tasks(order)), 2, 'satu tugas untuk tiap tahap')

    # ------------------------------------------------------------------ hari indent sejak uang muka
    def test_10_lead_counts_from_the_deposit(self):
        self.control.lead_from = 'dp'
        self.cable.sale_delay = 30
        order = self.staged(commitment_date=False)
        order.commitment_date = False
        move, line = order.order_line.move_ids, order.order_line
        line.customer_lead = 30
        self.env.cr.execute("UPDATE sale_order SET date_order = date_order - interval '10 days' WHERE id = %s", [order.id])
        self.env.invalidate_all()
        promise, planned = line._expected_date(), move.date
        self.pay(self.bill_stage(order))
        self.env.invalidate_all()
        self.assertTrue(order.lead_start_at)
        self.assertEqual((line._expected_date() - promise, move.date - planned), (timedelta(days=10), timedelta(days=10)))
        self.assertIn('mundur 10 hari', ' '.join(order.message_ids.mapped('body')))
        self.env['sale.order']._cron_sync_stages()
        self.env.invalidate_all()
        self.assertEqual(move.date - planned, timedelta(days=10), 'bergeser sekali saja')

    def test_11_customer_date_is_kept(self):
        self.control.lead_from = 'dp'
        order = self.staged()
        moves = order.order_line.move_ids.mapped('date')
        self.env.cr.execute("UPDATE sale_order SET date_order = date_order - interval '10 days' WHERE id = %s", [order.id])
        self.env.invalidate_all()
        self.pay(self.bill_stage(order))
        self.assertEqual(order.order_line.move_ids.mapped('date'), moves)

    def test_12_told_on_the_quotation(self):
        self.control.lead_from = 'dp'
        order = self.staged(confirm=False)
        order.partner_id.lang = 'id_ID'
        self.assertIn(('Waktu Tunggu', ['Hari indent dihitung sejak uang muka diterima.']), order._quotation_data()['remarks'])
        order.partner_id.lang = 'en_US'
        self.assertIn(('Lead Time', ['Indent days are counted from the receipt of the down payment.']), order._quotation_data()['remarks'])
        order.write({'payment_term_id': False, 'prepayment_percent': 0})
        self.assertNotIn('Lead Time', [name for name, _lines in order._quotation_data()['remarks']])

    # ------------------------------------------------------------------ pengingat Pembelian
    def test_20_buyer_is_reminded_before_the_promise(self):
        order = self.sell({self.cable: 2}, days=10)
        purchase = self.buy({self.cable: 2}, days=8, origin=order.name)
        self.sync()
        remind = lambda: (self.env['sale.order']._cron_lead_reminder(), self.tasks(order, 'lead_due'))[1]
        self.assertFalse(remind(), 'masih jauh')
        order.commitment_date = self.moment(3)
        task = remind()
        self.assertEqual((len(task), task.user_ids, fields.Date.to_date(task.date_deadline)), (1, purchase.user_id, self.day(3)))
        self.assertIn('Kabel Uji', task.description)
        task.state = '1_done'
        self.assertEqual(len(remind()), 1, 'tidak diulang untuk tanggal yang sama')
        order.commitment_date = self.moment(2)
        self.assertEqual(len(remind()), 2, 'janji baru diingatkan lagi')

    def test_22_waiting_for_the_deposit_is_not_late(self):
        self.control.write({'lead_from': 'dp', 'lead_remind_days': 60})
        self.cable.sale_delay = 30
        order = self.staged(commitment_date=False)
        order.commitment_date = False
        order.order_line.customer_lead = 30
        self.sync()
        self.env['sale.order']._cron_lead_reminder()
        self.assertFalse(self.tasks(order, 'lead_due'), 'hari indentnya belum mulai')
        self.pay(self.bill_stage(order))
        self.env['sale.order']._cron_lead_reminder()
        self.assertEqual(len(self.tasks(order, 'lead_due')), 1)

    def test_21_ready_goods_and_zero_days_are_quiet(self):
        self.have(self.cable, 2)
        order = self.sell({self.cable: 2}, days=1)
        self.sync()
        self.env['sale.order']._cron_lead_reminder()
        self.assertFalse(self.tasks(order, 'lead_due'))
        self.control.lead_remind_days = 0
        other = self.sell({self.cable: 9}, days=1)
        self.sync()
        self.env['sale.order']._cron_lead_reminder()
        self.assertFalse(self.tasks(other, 'lead_due'))
