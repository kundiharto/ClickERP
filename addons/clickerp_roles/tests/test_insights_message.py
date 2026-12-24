"""Dari rekomendasi sampai pesannya benar-benar terkirim. OmniCRM tiruan, tanpa jaringan, tanpa pesan sungguhan."""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.addons.clickerp_wa_hub.lib.guard import internal
from odoo.addons.clickerp_wa_hub.tests.common import ENV, FakeOmni
from odoo.tests import tagged
from odoo.tools import mute_logger

from .test_insights_adapter import TAGS, AdapterCase

DAY = timedelta(days=1)


class MessageCase(AdapterCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.startClassPatcher(patch.dict('os.environ', ENV))
        cls.startClassPatcher(patch('odoo.addons.clickerp_wa_hub.models.client.requests.request', lambda *a, **k: cls.omni.request(*a, **k)))
        cls.inbox = cls.env['clickerp.wa.inbox'].create({'name': 'WA Sales Insight', 'omni_inbox_id': 'inbox-insight', 'inbox_type': 'sales_user', 'is_active': True, 'phone_e164': '+6281100000000', 'owner_user_id': cls.sales.id})
        cls.inbox.binding_ids = [(4, cls.env.ref('clickerp_wa_hub.binding_invoice').id)]
        cls.env['clickerp.wa.user.mapping'].create({'user_id': cls.sales.id, 'omni_user_id': 'omni-insight', 'omni_name': cls.sales.name, 'sync_status': 'verified', 'is_active': True})
        cls.env['clickerp.wa.inbox.permission'].create({'user_id': cls.sales.id, 'inbox_id': cls.inbox.id, 'is_default_for_user': True})
        cls.env['clickerp.wa.model.binding'].search([]).write({'dispatch_mode': 'manual_only'})
        cls.env['clickerp.wa.template'].search([]).write({'respect_business_hours': False})
        cls.partner.write({'phone': '081234567890', 'email': 'pelanggan@example.com', 'customer_rank': 1, 'user_id': cls.sales.id})
        cls.sales.group_ids = [(4, cls.env.ref('account.group_account_user').id)]

    def setUp(self):
        super().setUp()
        type(self).omni = FakeOmni()
        self.Run = self.env['clickerp.insight.action.run'].with_user(self.sales)
        self.today = fields.Date.context_today(self.env['res.users'])

    def quote(self, silent=6, left=30, **vals):
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [(0, 0, {'product_id': self.product.id})], **vals})
        order.validity_date = self.today + left * DAY if left is not None else False
        order.action_quotation_sent()
        self.env.flush_all()        # versi terkirim memang terkunci di program, jadi tanggalnya dimundurkan langsung
        self.env.cr.execute('UPDATE clickerp_quotation_version SET sent_at = %s WHERE order_id = %s', [fields.Datetime.now() - silent * DAY, order.id])
        self.env.invalidate_all()
        return order

    def invoice(self, late=10):
        move = self.env['account.move'].sudo().create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_user_id': self.sales.id, 'invoice_date': self.today - 40 * DAY, 'invoice_date_due': self.today - late * DAY,
                                                       'invoice_payment_term_id': False, 'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': 100000, 'tax_ids': [(5, 0, 0)]})]})
        move.action_post()
        return move.with_user(self.sales)

    def row(self, code, record, **kw):
        self.Engine._evaluate(self.rule(code), record.sudo())
        return self.rows(code, record, **kw).filtered(lambda r: r.user_id == self.sales)

    def screen(self, row, channel='whatsapp', key=None):
        """Tekan tombolnya, lalu kembalikan layar kirimnya seperti dibuka klien."""
        result = self.Run.execute(row.id, 'message', {'channel': channel}, key)
        self.assertTrue(result['open'], result)
        opened = result['open']
        Model = self.env[opened['res_model']].with_user(self.sales).with_context(**opened['context'])
        return Model.browse(opened['res_id']) if opened.get('res_id') else Model.create({})

    def deliver(self, error=None, read=True):
        """Jalankan antrean email dengan pengirim tiruan. Tidak ada server email yang dihubungi."""
        Server = self.env.registry['ir.mail_server']
        with patch.object(Server, '_disable_send', lambda *a: False), patch.object(Server, '_connect__', lambda *a, **k: None), patch.object(Server, 'send_email', side_effect=error, return_value='<uji@example.com>'):
            self.env['mail.mail'].sudo().search([('state', '=', 'outgoing')]).send()
        self.env.invalidate_all()
        if read:
            self.Run._cron_pull()

    def logs(self, record):
        return self.env['clickerp.wa.dispatch.log'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)])


@tagged(*TAGS)
class TestWhatsApp(MessageCase):

    def test_sent_only_after_omnicrm_says_so(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.assertIn('6 hari', row.body)
        wizard = self.screen(row)
        run = row.run_ids
        self.assertEqual((wizard.insight_run_id, wizard.intent, run.state), (run, 'followup', 'confirm'))
        self.assertEqual(wizard.template_id, self.env.ref('clickerp_wa_hub.template_quotation_followup'))
        self.assertFalse(self.logs(order))
        wizard.action_send()
        log = self.logs(order)
        self.assertEqual((log.insight_run_id, run.state, row.state), (run, 'queued', 'seen'))
        actions = {x['key']: x for x in self.env['clickerp.insight.workspace'].with_user(self.sales).get_detail(row.id)['actions']}
        self.assertTrue(actions['message:whatsapp']['blocked'])
        self.assertEqual((actions['message:email']['best'], actions['message:email']['blocked']), (False, ''), 'masih bisa, tetapi tidak menyuruh menghubungi dua kali')
        self.assertIn('Sudah dihubungi', actions['message:email']['effect'])
        item = next(i for i in self.env['clickerp.insight'].with_user(self.sales).get_feed()['items'] if i['id'] == row.id)
        self.assertEqual((item['primary'], item['waiting']), (False, 'Pesan WhatsApp: antre'), 'lampu menampilkan kemajuannya, bukan tombolnya')
        self.env['clickerp.wa.outbox.event']._cron_process()
        self.assertEqual((log.state, run.state, row.state), ('accepted', 'running', 'seen'), 'diterima OmniCRM belum berarti terkirim')
        self.assertFalse(row.acted_at)
        log._apply_status('sent')
        self.assertEqual((run.state, row.state, bool(row.acted_at)), ('done', 'resolved', True))
        self.assertEqual(len(self.omni.sends), 1)
        log._apply_status('read')
        self.assertEqual(run.state, 'done')

    def test_failure_and_retry(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row).action_send()
        log, run = self.logs(order), row.run_ids
        log._apply_status('failed', error='recipient_not_found', message='Nomor ini tidak punya WhatsApp.')
        self.assertEqual((run.state, run.result, row.state, row.active), ('failed', 'Nomor ini tidak punya WhatsApp.', 'new', True))
        log._apply_status('sent')
        self.assertEqual((run.state, row.state), ('done', 'resolved'), 'dicoba lagi oleh antreannya dan akhirnya terkirim')

    def test_sent_then_reported_failed(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row).action_send()
        log = self.logs(order)
        log._apply_status('sent')
        self.assertEqual(row.state, 'resolved')
        log._apply_status('failed', message='Ditolak WhatsApp')
        self.assertEqual((row.run_ids.state, row.state, row.active), ('failed', 'new', True), 'pelanggan ternyata belum dihubungi')

    def test_cancelled_before_leaving(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row).action_send()
        self.logs(order).with_user(self.sales).action_cancel()
        self.assertEqual((row.run_ids.state, row.state), ('cancelled', 'new'))

    def test_broken_insight_never_stops_the_queue(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row).action_send()
        with patch.object(self.env.registry['clickerp.insight.action.run'], '_progress', side_effect=ValueError('rusak')), mute_logger('odoo.addons.clickerp_roles.models.insight_message'):
            self.env['clickerp.wa.outbox.event']._cron_process()
        self.assertEqual((self.logs(order).state, row.run_ids.state, len(self.omni.sends)), ('accepted', 'queued', 1))
        self.Run._cron_pull()
        self.assertEqual(row.run_ids.state, 'running')

    def test_no_news_is_not_success(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row).action_send()
        self.env['clickerp.wa.outbox.event']._cron_process()
        self.env.cr.execute("UPDATE clickerp_wa_dispatch_log SET create_date = now() - interval '8 days' WHERE id = %s", [self.logs(order).id])
        self.env.invalidate_all()
        self.Run._cron_pull()
        self.assertEqual((row.run_ids.state, row.state), ('failed', 'new'))
        self.assertIn('kepastian', row.run_ids.result)
        self.logs(order)._apply_status('sent')
        self.assertEqual(row.run_ids.state, 'done', 'kabar yang terlambat tetap diterima')

    def test_second_channel_failing_keeps_the_first(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        with patch.object(self.env.registry['clickerp.insight.engine'], '_recheck', lambda *a, **k: None):
            self.screen(row).action_send()
            self.env['clickerp.wa.outbox.event']._cron_process()
            self.logs(order)._apply_status('sent')
            self.assertEqual(row.state, 'actioned')
            self.screen(row, 'email').action_send_mail()
            with mute_logger('odoo.addons.mail.models.mail_mail'):
                self.deliver(OSError('server mati'))
        self.assertEqual((sorted(row.run_ids.mapped('state')), row.state, bool(row.acted_at)), (['done', 'failed'], 'actioned', True))

    def test_trial_mode_is_not_success(self):
        self.env.ref('clickerp_wa_hub.binding_sale').dispatch_mode = 'dry_run'
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.assertIn('uji coba', self.Run._message_channels(order)[0].note.lower())
        self.assertEqual(self.screen(row).action_send()['params']['next']['type'], 'ir.actions.act_window_close', 'panel rekomendasinya tetap terbuka')
        self.assertEqual((self.logs(order).state, row.run_ids.state, row.state), ('dry_run', 'prepared', 'seen'))
        self.assertIn('tidak dikirim', row.run_ids.result)
        self.assertFalse(row.acted_at or self.omni.sends)

    def test_paid_while_the_screen_is_open(self):
        move = self.invoice()
        row = self.row('invoice_overdue', move)
        wizard = self.screen(row)
        self.env['account.payment.register'].sudo().with_context(active_model='account.move', active_ids=move.ids).create({})._create_payments()
        self.assertIn(move.payment_state, ('paid', 'in_payment'))
        result = wizard.action_send()
        self.assertEqual((result['params']['type'], result['params']['next']['type']), ('danger', 'ir.actions.act_window_close'))
        self.assertFalse(self.logs(move))
        self.assertEqual((row.state, row.run_ids.state), ('resolved', 'expired'))

    def test_two_screens_send_once(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        first, second = self.screen(row, key='tab-1'), self.screen(row, key='tab-2')
        self.assertNotEqual(first, second)
        first.action_send()
        self.assertEqual(second.action_send()['params']['type'], 'danger')
        self.assertEqual((len(self.logs(order)), len(row.run_ids)), (1, 1))
        self.assertNotEqual(first.action_send()['params']['type'], 'danger', 'klik ganda pada layar yang sama bukan galat')
        self.assertEqual(len(self.logs(order)), 1)

    def test_borrowed_run_is_ignored(self):
        """Nomor catatan milik orang lain atau dokumen lain tidak bisa ditempelkan ke pesan."""
        order, other = self.quote(), self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row)
        Composer = self.env['clickerp.wa.composer'].with_user(self.sales)
        wizard = Composer.browse(Composer.action_open('sale.order', other.id)['res_id'])
        wizard.insight_run_id = row.run_ids.id
        wizard.action_send()
        self.assertFalse(self.logs(other).insight_run_id)
        self.assertEqual(row.run_ids.state, 'confirm')

    def test_message_outside_insights_is_untouched(self):
        order = self.quote()
        Composer = self.env['clickerp.wa.composer'].with_user(self.sales)
        wizard = Composer.browse(Composer.action_open('sale.order', order.id)['res_id'])
        self.assertFalse(wizard.intent)
        self.assertNotIn(wizard.template_id, self.env.ref('clickerp_wa_hub.template_quotation_followup') | self.env.ref('clickerp_wa_hub.template_quotation_expiring'))
        wizard.action_send()
        self.assertEqual(self.logs(order).state, 'queued')

    def test_blocked_channels_explain_why(self):
        order = self.quote()
        self.partner.write({'phone': False, 'email': False})
        row = self.row('quote_no_reply', order)
        channels = {c.code: c.blocked for c in self.Run._message_channels(order)}
        self.assertIn('Nomor WhatsApp', channels['whatsapp'])
        self.assertIn('Email pelanggan', channels['email'])
        result = self.Run.execute(row.id, 'message')
        self.assertEqual((result['ok'], result['state'], result['open']), (False, 'blocked', False))
        self.assertNotEqual(row.state, 'actioned')
        self.partner.write({'phone': '081234567890', 'email': 'pelanggan@example.com'})
        with patch.dict('os.environ', {'OMNICRM_BASE_URL': ''}):
            channels = {c.code: c.blocked for c in self.Run._message_channels(order)}
            self.assertIn('OmniCRM belum siap', channels['whatsapp'])
            self.assertFalse(channels['email'], 'email tetap bisa dipakai saat OmniCRM mati')
        self.env['clickerp.wa.inbox.permission'].search([('user_id', '=', self.sales.id)]).unlink()
        self.assertTrue(self.Run._message_channels(order)[0].blocked)

    def test_every_message_rule_has_a_channel(self):
        """Tombol pesan tanpa jalur nyata tidak boleh muncul lagi."""
        inquiry = self.inquiry(line_ids=[(0, 0, {'name': 'Mesin uji'})])
        for record in (self.partner, inquiry, self.quote(), self.invoice()):
            with self.subTest(model=record._name):
                channels = self.Run._message_channels(record.with_user(self.sales))
                self.assertTrue([c for c in channels if not c.blocked], [(c.code, c.blocked) for c in channels])


@tagged(*TAGS)
class TestMail(MessageCase):

    def test_quote_mail(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        run = row.run_ids
        self.assertEqual(run.state, 'confirm')
        wizard.action_send_mail()
        self.assertEqual((run.state, row.state), ('queued', 'seen'), 'masih di antrean email, belum terkirim')
        cron, Trigger = self.env.ref('clickerp_roles.ir_cron_insight_results'), self.env['ir.cron.trigger'].sudo()
        self.deliver(read=False)
        self.assertEqual((run.state, row.state), ('queued', 'seen'), 'transaksi pengiriman tidak menyentuh Insights')
        self.assertTrue(Trigger.search_count([('cron_id', '=', cron.id)]), 'hasilnya dibaca sesudahnya')
        self.Run._cron_pull()
        self.assertEqual((run.state, run.mail_message_id.model, run.mail_message_id.res_id), ('done', 'sale.order', order.id), run.result)
        self.assertIn('pelanggan@example.com', run.result)
        self.assertFalse(row.log_ids.filtered(lambda l: 'gagal' in l.text), 'status sementara mesin email tidak ikut tercatat')
        self.assertEqual(row.state, 'resolved')
        run.mail_message_id.notification_ids.filtered(lambda n: n.res_partner_id == self.partner).write({'notification_status': 'bounce', 'failure_type': 'mail_bounce'})
        self.Run._cron_pull()
        self.assertEqual((run.state, row.state, row.active, row.acted_at), ('failed', 'new', True, False), 'email yang memantul bukan keberhasilan')

    def _mixed(self, bounced):
        """Email ke pelanggan dan satu rekan kantor; salah satunya gagal."""
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        wizard.partner_ids = self.partner | self.head.partner_id
        wizard.action_send_mail()
        self.deliver(read=False)
        run = row.run_ids
        run.mail_message_id.notification_ids.filtered(lambda n: n.res_partner_id == bounced).write({'notification_status': 'exception', 'failure_type': 'mail_smtp'})
        self.Run._cron_pull()
        return row, run

    def test_only_a_colleague_received_it(self):
        row, run = self._mixed(self.partner)
        self.assertEqual((run.state, row.state), ('failed', 'new'), run.result)

    def test_colleague_failure_is_not_the_customer(self):
        row, run = self._mixed(self.head.partner_id)
        self.assertEqual((run.state, row.state, run.result), ('done', 'resolved', 'Email dikirim ke pelanggan@example.com'))

    def test_sent_to_a_colleague_only(self):
        row = self.row('quote_no_reply', self.quote())
        wizard = self.screen(row, 'email')
        wizard.partner_ids = self.head.partner_id
        wizard.action_send_mail()
        self.deliver()
        self.assertEqual((row.run_ids.state, row.state), ('failed', 'new'))

    def test_cancelled_in_the_queue(self):
        for drop in ('cancel', 'unlink'):
            with self.subTest(drop=drop):
                row = self.row('quote_no_reply', self.quote())
                self.screen(row, 'email').action_send_mail()
                getattr(row.run_ids.mail_message_id.sudo().mail_ids, drop)()
                self.Run._cron_pull()
                self.assertEqual((row.run_ids.state, row.state), ('failed', 'new'), 'tidak boleh macet di antrean')

    def test_broken_insight_never_stops_the_mail(self):
        rows = [self.row('quote_no_reply', self.quote()) for _i in range(2)]
        for row in rows:
            self.screen(row, 'email').action_send_mail()
        original = type(self.Run)._settle

        def settle(run, light=False):
            if run == rows[0].run_ids:
                raise ValueError('rusak')
            return original(run, light)
        with patch.object(self.env.registry['clickerp.insight.action.run'], '_settle', settle), mute_logger('odoo.addons.clickerp_roles.models.insight_message'):
            self.deliver()
        self.assertEqual(rows[0].run_ids.mail_message_id.notification_ids.filtered(lambda n: n.res_partner_id == self.partner).notification_status, 'sent')
        self.assertEqual([row.run_ids.state for row in rows], ['queued', 'done'])
        self.Run._cron_pull()
        self.assertEqual(rows[0].run_ids.state, 'done', 'yang terlewat dibaca lagi')

    def test_panel_reads_the_result_itself(self):
        row = self.row('quote_no_reply', self.quote())
        self.screen(row, 'email').action_send_mail()
        self.deliver(read=False)
        self.env['clickerp.insight.workspace'].with_user(self.sales).get_detail(row.id)
        self.assertEqual(row.run_ids.state, 'done')

    def test_mail_server_refuses(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        self.screen(row, 'email').action_send_mail()
        with mute_logger('odoo.addons.mail.models.mail_mail'):
            self.deliver(OSError('server mati'))
        run = row.run_ids
        self.assertEqual((run.state, row.state, row.active, bool(row.acted_at)), ('failed', 'new', True, False), run.result)
        run.mail_message_id.sudo().mail_ids.mark_outgoing()
        run.mail_message_id.notification_ids.write({'notification_status': 'ready', 'failure_type': False})
        self.Run._cron_pull()
        self.assertEqual(run.state, 'queued')
        self.deliver()
        self.assertEqual((run.state, row.state), ('done', 'resolved'))

    def test_mail_without_recipient(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        wizard.partner_ids = False
        wizard.action_send_mail()
        self.assertEqual((row.run_ids.state, row.state), ('failed', 'new'))

    def test_mail_after_the_condition_changed(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        order.sudo().action_cancel()
        messages = len(order.message_ids)
        self.assertEqual(wizard.action_send_mail()['params']['type'], 'danger')
        self.assertEqual(len(order.message_ids), messages)

    def test_scheduled_mail(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        wizard.scheduled_date = fields.Datetime.now() + DAY
        wizard.action_schedule_message()
        run = row.run_ids
        self.assertEqual((run.state, row.state), ('queued', 'seen'))
        scheduled = self.env['mail.scheduled.message'].sudo().search([('model', '=', 'sale.order'), ('res_id', '=', order.id)])
        scheduled._post_message()
        self.deliver()
        self.assertEqual((run.state, row.state), ('done', 'resolved'), run.result)

    def test_scheduled_mail_deleted(self):
        order = self.quote()
        row = self.row('quote_no_reply', order)
        wizard = self.screen(row, 'email')
        wizard.scheduled_date = fields.Datetime.now() + DAY
        wizard.action_schedule_message()
        self.env['mail.scheduled.message'].with_user(self.sales).search([('model', '=', 'sale.order'), ('res_id', '=', order.id)]).unlink()
        self.assertEqual((row.run_ids.state, row.state), ('cancelled', 'new'))

    def test_invoice_reminder(self):
        move, other = self.invoice(), self.invoice(3)
        row = self.row('invoice_overdue', move)
        self.assertNotIn('None', row.body)
        wizard = self.screen(row, 'email')
        self.assertEqual((wizard._name, wizard.partner_id), ('clickerp.followup.send', self.partner))
        self.assertIn(move.name, wizard.body)
        wizard.action_send()
        self.deliver()
        self.assertEqual((row.run_ids.state, row.run_ids.mail_message_id.model), ('done', 'res.partner'), row.run_ids.result)
        self.assertEqual(row.state, 'resolved', 'sudah diingatkan hari ini')
        self.assertFalse(self.row('invoice_overdue', other), 'satu email memuat semua faktur pelanggan itu')

    def test_automatic_reminder_counts(self):
        move = self.invoice()
        self.partner._clickerp_execute_level(self.env['clickerp.followup.line'].new({'name': 'Uji', 'send_email': True, 'mail_template_id': self.env.ref('clickerp_account_followup.mail_template_followup').id}), move.sudo())
        self.assertFalse(self.row('invoice_overdue', move))
        other = self.env['res.company'].create({'name': 'Perusahaan Uji Lain'})
        self.assertFalse(self.partner.with_company(other)._followup_reminder(), 'pengingat perusahaan lain tidak ikut dihitung')
        self.env['mail.mail'].sudo().browse(self.partner.followup_mail_ref).state = 'exception'
        self.assertTrue(self.row('invoice_overdue', move), 'pengingat yang gagal terkirim bukan pengingat')

    def test_reminder_uses_the_company_address(self):
        contact = self.env['res.partner'].create({'name': 'Kontak Tanpa Email', 'parent_id': self.partner.id})
        move = self.invoice()
        move.sudo().button_draft()
        move.sudo().partner_id = contact
        move.sudo().action_post()
        self.assertFalse(next(c for c in self.Run._message_channels(move) if c.code == 'email').blocked)


@tagged(*TAGS)
class TestQuoteRules(MessageCase):

    def test_thresholds(self):
        for silent, left, expected in ((4, 30, set()), (5, 30, {'quote_no_reply'}), (6, None, {'quote_no_reply'}), (6, 3, {'quote_expiring'}), (6, 0, {'quote_expiring'}), (6, -1, {'quote_expired'}), (1, None, set())):
            with self.subTest(silent=silent, left=left):
                order = self.quote(silent, left)
                self.assertEqual({code for code in ('quote_no_reply', 'quote_expiring', 'quote_expired') if self.row(code, order)}, expected)

    def test_wording_without_dates(self):
        row = self.row('quote_no_reply', self.quote(6, None))
        self.assertFalse([t for t in (row.title, row.body, row.expected) if 'None' in t or '{' in t or 'False' in t], (row.title, row.body, row.expected))

    def test_revise_expired(self):
        order = self.quote(10, -1)
        row = self.row('quote_expired', order)
        result = self.Run.execute(row.id, 'workflow')
        self.assertEqual((result['ok'], result['open']['res_id'], order.state), (True, order.id, 'draft'), 'yang sudah berakhir langsung direvisi, lalu dokumennya dibuka')
        self.assertEqual((row.run_ids.name, row.run_ids.level, row.state), ('Buat Revisi', '2', 'resolved'))

    def test_revise_asks_while_still_valid(self):
        order = self.quote(6, 2)
        row = self.row('quote_expiring', order)
        result = self.Run.execute(row.id, 'workflow')
        self.assertEqual((result['state'], order.state), ('ask', 'sent'))
        self.assertIn('tidak bisa menyetujui', result['message'])
        self.assertTrue(self.Run.execute(row.id, 'workflow', confirmed=True)['ok'])
        self.assertEqual(order.state, 'draft')

    def test_templates_follow_the_validity(self):
        for left, name in ((30, 'followup'), (2, 'expiring'), (-1, 'expired')):
            with self.subTest(left=left):
                order = self.quote(6, left)
                opened = self.Run._message_channels(order)[0].open(order)
                wizard = self.env['clickerp.wa.composer'].with_user(self.sales).browse(opened['res_id'])
                self.assertEqual(wizard.template_id, self.env.ref(f'clickerp_wa_hub.template_quotation_{name}'))
                self.assertNotIn('{{nomor}}', wizard.body)

    def test_reply_is_not_silence(self):
        order = self.quote()
        self.assertTrue(self.row('quote_no_reply', order))
        opened = self.Run._message_channels(order)[0].open(order)
        self.env['clickerp.wa.composer'].with_user(self.sales).browse(opened['res_id']).action_send()
        log = self.logs(order)
        internal(log).write({'state': 'read', 'sent_at': fields.Datetime.now() - 9 * DAY, 'replied_at': fields.Datetime.now() - 8 * DAY})
        self.Engine._recheck(self.env['clickerp.insight'].sudo().search([('code', '=', 'quote_no_reply'), ('res_id', '=', order.id)]))
        self.assertFalse(self.row('quote_no_reply', order), 'pelanggan sudah membalas; giliran kita yang menjawab')

    def test_quote_sent_before_revisions_existed(self):
        order = self.quote()
        self.env.cr.execute('UPDATE clickerp_quotation_version SET sent_at = NULL WHERE order_id = %s', [order.id])
        self.env.cr.execute('UPDATE sale_order SET date_order = %s WHERE id = %s', [fields.Datetime.now() - 12 * DAY, order.id])
        self.env.invalidate_all()
        self.assertIn('12 hari', self.row('quote_no_reply', order).body)
