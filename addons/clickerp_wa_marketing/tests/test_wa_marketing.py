from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import new_test_user, tagged

from odoo.addons.clickerp_wa_hub.tests.common import WaCase

KAMIS = datetime(2027, 1, 14, 3, 0, 0)   # 10.00 WIB, hari kerja


class MarketingWaCase(WaCase):
    @classmethod
    def setup_wa(cls):
        super().setup_wa()
        env = cls.env
        cls.owner = new_test_user(env, 'wa_ma_owner', 'clickerp_marketing_automation.group_marketing_automation_user,account.group_account_invoice,sales_team.group_sale_manager',
                                  name='Mira Pemasaran', tz='Asia/Jakarta')
        cls.inbox_ma = cls._inbox('Kampanye', 'cs_shared', allow_marketing=True, allow_transactional=True, allow_negotiation=True,
                                  binding_ids=[(6, 0, [cls.bind_sale.id, cls.bind_invoice.id, env.ref('clickerp_wa_hub.binding_partner').id])])
        cls._map(cls.owner)
        cls.permission = cls._allow(cls.owner, cls.inbox_ma, is_default_for_user=True, can_send_bulk=True)
        env['clickerp.wa.model.binding'].search([]).write({'dispatch_mode': 'auto_enabled'})
        cls.t_before = env.ref('clickerp_wa_hub.template_invoice_before')
        cls.t_promo = env.ref('clickerp_wa_marketing.template_promo')

    def setUp(self):
        super().setUp()
        self.clock = KAMIS
        self.startPatcher(patch.object(fields.Datetime, 'now', staticmethod(lambda *a: self.clock)))
        self.startPatcher(patch.object(fields.Date, 'today', staticmethod(lambda *a: self.clock.date())))
        self.startPatcher(patch.object(fields.Date, 'context_today', staticmethod(lambda *a, **k: (self.clock + timedelta(hours=7)).date())))

    def _campaign(self, model='account.move', template=None, live=True, **vals):
        campaign = self.env['marketing.campaign'].with_user(self.owner).create({
            'name': 'Uji WhatsApp', 'model_id': self.env['ir.model']._get(model).id, 'user_id': self.owner.id, 'trigger_type': 'manual', 'unique_field_id': False,
            'domain': "[('payment_state', 'in', ('not_paid', 'partial'))]" if model == 'account.move' else '[]', **vals})
        self.step = self.env['marketing.activity'].with_user(self.owner).create({
            'campaign_id': campaign.id, 'name': 'WA', 'activity_type': 'send_whatsapp', 'wa_template_id': (template or self.t_before).id})
        if live:
            campaign.action_wa_go_live()
        campaign.action_start()
        return campaign

    def _run_steps(self, campaign, records):
        campaign.sudo()._enroll_records(records)
        self.env['marketing.trace']._cron_execute()
        self.env.invalidate_all()

    def _trace(self, campaign, step=None):
        return campaign.sudo().trace_ids.filtered(lambda t: t.activity_id == (step or self.step))

    def _partners(self, count):
        return self.env['res.partner'].create([{'name': f'Pelanggan {i}', 'phone': f'0813000000{i:02d}', 'customer_rank': 1} for i in range(count)])

    def _ready_promo(self):
        self.t_promo.body = 'Halo {{nama}}, diskon 10% minggu ini. Balas STOP bila tidak ingin promosi.'


@tagged('post_install', '-at_install')
class TestWaCampaignSend(MarketingWaCase):
    # ------------------------------------------------------------------ bawaan aman
    def test_default_is_dry_run(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign(live=False)
        self.assertEqual(campaign.wa_state, 'dry_run')
        self._run_steps(campaign, invoice)
        self._work()
        self.assertEqual(self._logs(invoice).state, 'dry_run')
        self.assertFalse(self.omni.sends)
        self.assertEqual(self.step.stat_sent, 0)
        self.assertIn('Uji coba', self._trace(campaign).state_msg)

    def test_nothing_starts_on_install(self):
        self.assertFalse(self.env['marketing.campaign'].search([('activity_ids.activity_type', '=', 'send_whatsapp'), ('create_uid', '=', self.env.ref('base.user_root').id)]))
        self.assertEqual(self.env['marketing.campaign'].new({}).wa_state, 'dry_run')

    def test_binding_mode_limits_automation(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self.bind_invoice.dispatch_mode = 'manual_only'
        self._run_steps(campaign, invoice)
        self.assertEqual(self._logs(invoice).state, 'dry_run')

    def test_state_is_guarded(self):
        campaign = self._campaign(live=False)
        for vals in ({'wa_state': 'live'}, {'wa_approved_by_id': self.owner.id}):
            with self.assertRaises(AccessError):
                campaign.write(vals)
            with self.assertRaises(AccessError):
                campaign.with_context(clickerp_wa_internal=True).write(vals)
        self.assertEqual(campaign.copy().wa_state, 'dry_run')

    def test_rehearsal_does_not_block_real_send(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign(live=False)
        self._run_steps(campaign, invoice)
        campaign.action_stop()
        campaign.action_wa_go_live()
        campaign.action_start()
        self._run_steps(campaign, invoice)
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    # ------------------------------------------------------------------ kirim sungguhan
    def test_live_send_and_no_duplicate(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        for _i in range(3):
            self.env['marketing.trace']._cron_execute()
            self._work()
        log = self._logs(invoice)
        self.assertEqual((len(log), len(self.omni.sends), log.sent_by_user_id, log.sent_via_inbox_id), (1, 1, self.owner, self.inbox_ma))
        self.assertEqual(log.marketing_campaign_id, campaign)
        self.assertIn(invoice.name, log.rendered_body_snapshot)
        # peserta di-reset setelah pesan keluar: tidak terkirim dua kali
        campaign.sudo().participant_ids.action_reset()
        self.clock += timedelta(days=1)
        self.env['marketing.trace']._cron_execute()
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    def test_paid_while_queued_is_cancelled(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        child = self.env['marketing.activity'].create({'campaign_id': campaign.id, 'name': 'Catat', 'activity_type': 'log_note', 'parent_id': self.step.id})
        self._run_steps(campaign, invoice)
        self.assertEqual(self._logs(invoice).state, 'queued')
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=invoice.ids).create({})._create_payments()
        self.assertNotIn(invoice.payment_state, ('not_paid', 'partial'))
        self._work()
        self.assertFalse(self.omni.sends)
        self.assertEqual((self._logs(invoice).state, self._logs(invoice).error_code), ('cancelled', 'condition_changed'))
        self.assertEqual(self._trace(campaign).state, 'rejected')
        self.assertFalse(self._trace(campaign, child).filtered(lambda t: t.state == 'scheduled'))

    def test_stop_blocks_and_unsubscribes(self):
        self._ready_promo()
        partner = self._partners(1)
        self.env['clickerp.wa.contact.preference']._get('+6281300000000', create=True).sudo().write({'marketing_opt_out': True})
        campaign = self._campaign('res.partner', self.t_promo, live=False)
        self._run_steps(campaign, partner)
        self.assertEqual(self._trace(campaign).state, 'rejected')
        self.assertEqual(campaign.sudo().participant_ids.state, 'unsubscribed')
        self.assertFalse(self._logs(partner))

    def test_stop_after_queue(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        self.env['clickerp.wa.contact.preference']._get('+6281234567890', create=True).sudo().write({'transactional_opt_out': True})
        self._work()
        self.assertFalse(self.omni.sends)
        self.assertEqual(self._logs(invoice).state, 'cancelled')

    def test_wrong_document_state_is_refused(self):
        invoice = self._invoice(self.sales_a, due_in=-7)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        self.assertEqual(self._trace(campaign).state, 'rejected')
        self.assertFalse(self._logs(invoice))

    # ------------------------------------------------------------------ izin
    def test_bulk_permission_required(self):
        self.permission.can_send_bulk = False
        campaign = self._campaign(live=False)
        campaign.action_stop()
        with self.assertRaisesRegex(UserError, 'Boleh Kirim Massal'):
            campaign.action_wa_go_live()

    def test_bulk_permission_revoked_before_send(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        self.permission.can_send_bulk = False
        self._work()
        self.assertFalse(self.omni.sends)
        self.assertEqual(self._logs(invoice).error_code, 'bulk_permission')

    def test_only_owner_goes_live(self):
        campaign = self._campaign(live=False)
        campaign.action_stop()
        with self.assertRaisesRegex(UserError, 'penanggung jawab'):
            campaign.with_user(self.env.ref('base.user_admin')).action_wa_go_live()

    def test_owner_change_returns_to_dry_run(self):
        campaign = self._campaign()
        campaign.user_id = self.sales_a
        self.assertEqual(campaign.wa_state, 'dry_run')

    # ------------------------------------------------------------------ persetujuan promosi
    def test_promo_needs_approval(self):
        self._ready_promo()
        partner = self._partners(1)
        campaign = self._campaign('res.partner', self.t_promo)
        self.assertEqual(campaign.wa_state, 'waiting')
        self._run_steps(campaign, partner)
        self.assertFalse(self._logs(partner))
        with self.assertRaises(AccessError):
            campaign.action_wa_approve()
        campaign.with_user(self.wa_admin).action_wa_approve()
        self.assertEqual((campaign.wa_state, campaign.wa_approved_by_id), ('live', self.wa_admin))
        self.clock += timedelta(hours=2)
        self.env['marketing.trace']._cron_execute()
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    def test_owner_cannot_approve_own_promo(self):
        self._ready_promo()
        self.owner.group_ids += self.env.ref('clickerp_wa_hub.group_wa_manager')
        campaign = self._campaign('res.partner', self.t_promo)
        with self.assertRaisesRegex(UserError, 'lain'):
            campaign.action_wa_approve()

    def test_changed_promo_asks_again(self):
        self._ready_promo()
        partners = self._partners(2)
        campaign = self._campaign('res.partner', self.t_promo)
        campaign.with_user(self.wa_admin).action_wa_approve()
        self._run_steps(campaign, partners[0])
        self.t_promo.body = 'Isi lain untuk {{nama}}. Balas STOP bila tidak ingin promosi.'
        self._work()
        self.assertFalse(self.omni.sends)
        self.assertEqual(self._logs(partners[0]).error_code, 'bulk_approval')
        self._run_steps(campaign, partners[1])
        self.assertEqual(campaign.wa_state, 'waiting')
        self.assertFalse(self._logs(partners[1]))

    def test_unfilled_promo_template_is_refused(self):
        partner = self._partners(1)
        campaign = self._campaign('res.partner', self.t_promo, live=False)
        self._run_steps(campaign, partner)
        self.assertIn('[isi]', self._trace(campaign).state_msg)

    def test_approver_screen(self):
        self._ready_promo()
        campaign = self._campaign('res.partner', self.t_promo)
        view = self.env.ref('clickerp_wa_marketing.view_campaign_form_wa_approval')
        rec = campaign.with_user(self.wa_admin)
        spec = {name: {} for name in rec.get_view(view.id)['models']['marketing.campaign'] if name != 'activity_ids'}
        row = rec.web_read({**spec, 'activity_ids': {'fields': {'name': {}, 'wa_template_id': {'fields': {'display_name': {}}}, 'wa_body': {}, 'wa_category': {}}}})[0]
        self.assertGreater(row['wa_audience'], 0)
        self.assertIn('diblokir', row['wa_notice'])


@tagged('post_install', '-at_install')
class TestWaCampaignLimits(MarketingWaCase):
    # ------------------------------------------------------------------ batas, jeda, saklar henti
    def test_gap_and_daily_limit(self):
        self.inbox_ma.write({'auto_daily_limit': 2, 'auto_promo_limit': 1, 'auto_gap_seconds': 90})
        self._ready_promo()
        partners = self._partners(3)
        campaign = self._campaign('res.partner', self.t_promo)
        campaign.with_user(self.wa_admin).action_wa_approve()
        self.inbox_ma.auto_promo_limit = 2
        self._run_steps(campaign, partners)
        logs = self.env['clickerp.wa.dispatch.log'].search([('marketing_campaign_id', '=', campaign.id)], order='slot_at')
        self.assertEqual(len(logs), 2)
        self.assertEqual(logs[1].slot_at - logs[0].slot_at, timedelta(seconds=90))
        held = campaign.sudo().trace_ids.filtered(lambda t: t.state == 'scheduled')
        self.assertEqual(held.schedule_date, datetime(2027, 1, 15, 1, 0))   # besok 08.00 WIB
        self._work()
        self.assertEqual(len(self.omni.sends), 1)
        self.clock += timedelta(seconds=91)
        self._work()
        self.assertEqual(len(self.omni.sends), 2)
        self.clock = datetime(2027, 1, 15, 1, 1)
        self.env['marketing.trace']._cron_execute()
        self._work()
        self.assertEqual(len(self.omni.sends), 3)

    def test_backlog_does_not_burst(self):
        """Antrean yang tertahan lama tetap keluar satu per satu."""
        self._ready_promo()
        partners = self._partners(3)
        campaign = self._campaign('res.partner', self.t_promo)
        campaign.with_user(self.wa_admin).action_wa_approve()
        self._run_steps(campaign, partners)
        self.clock += timedelta(hours=1)
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    def test_weekend_waits_for_monday(self):
        self.clock = datetime(2027, 1, 16, 14, 0)   # Sabtu 21.00 WIB
        self.inbox_ma.write({'business_saturday': False, 'business_sunday': False})
        self._ready_promo()
        partner = self._partners(1)
        campaign = self._campaign('res.partner', self.t_promo)
        campaign.with_user(self.wa_admin).action_wa_approve()
        self._run_steps(campaign, partner)
        self.assertFalse(self._logs(partner))
        self.assertEqual(self._trace(campaign).schedule_date, datetime(2027, 1, 18, 1, 0))

    def test_one_automatic_message_per_day(self):
        first, second = self._invoice(self.sales_a), self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, first | second)
        self.assertEqual(len(self._logs(first) | self._logs(second)), 1)
        self.assertIn('hari ini', campaign.sudo().trace_ids.filtered(lambda t: t.state == 'scheduled').state_msg)

    def test_unofficial_caps(self):
        with self.assertRaises(ValidationError):
            self.inbox_ma.auto_daily_limit = 500
        with self.assertRaises(ValidationError):
            self.inbox_ma.auto_gap_seconds = 1
        self.inbox_ma.write({'channel_type': 'official_api', 'auto_daily_limit': 500})

    def test_kill_switch_holds_and_resumes(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        Control = self.env['clickerp.wa.auto.control']
        with self.assertRaises(AccessError):
            Control.with_user(self.owner).action_open()
        control = Control.with_user(self.wa_admin).browse(Control.with_user(self.wa_admin).action_open()['res_id'])
        control.action_pause()
        self._work()
        self.assertFalse(self.omni.sends)
        self.assertEqual(self._logs(invoice).state, 'queued')
        control.action_resume()
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    def test_stop_campaign_cancels_then_restart_sends_once(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        self._run_steps(campaign, invoice)
        campaign.action_stop()
        self.assertEqual(self._logs(invoice).state, 'cancelled')
        campaign.action_start()
        self.env['marketing.trace']._cron_execute()
        self._work()
        self.assertEqual(len(self.omni.sends), 1)

    def test_repeated_failures_stop_campaign(self):
        partners = self._partners(5)
        self.inbox_ma.auto_gap_seconds = 20
        template = self.env.ref('clickerp_wa_hub.template_invoice_before').copy({'binding_id': self.env.ref('clickerp_wa_hub.binding_partner').id, 'condition_facts': False,
                                                                                'required_vars': False, 'smart_link_scope': 'none', 'attach_pdf_report': False, 'body': 'Halo {{nama}}',
                                                                                'body_formal': False, 'body_brief': False})
        campaign = self._campaign('res.partner', template)
        self._run_steps(campaign, partners)
        for log in self.env['clickerp.wa.dispatch.log'].search([('marketing_campaign_id', '=', campaign.id)]):
            log._apply_status('failed', error='send_failed', message='Gagal')
        self.assertEqual(campaign.state, 'stopped')

    # ------------------------------------------------------------------ kejadian sebagai syarat dan statistik
    def test_events_drive_conditions_and_stats(self):
        invoice = self._invoice(self.sales_a)
        campaign = self._campaign()
        Act = self.env['marketing.activity']
        wait = Act.create({'campaign_id': campaign.id, 'name': 'Dibalas?', 'activity_type': 'wait_condition', 'parent_id': self.step.id, 'condition_mode': 'interaction',
                           'interaction': 'reply', 'timeout_number': 3})
        yes = Act.create({'campaign_id': campaign.id, 'name': 'Ya', 'activity_type': 'log_note', 'parent_id': wait.id, 'branch': 'yes'})
        self._run_steps(campaign, invoice)
        self._work()
        self.env['marketing.trace']._cron_execute()
        self.assertEqual(self._trace(campaign, wait).state, 'scheduled')
        log = self._logs(invoice)
        log._apply_item({'message_id': log.omnicrm_message_id, 'status': 'read', 'sent_at': '2027-01-14T03:01:00Z', 'read_at': '2027-01-14T03:02:00Z',
                         'replied_at': '2027-01-14T03:03:00Z', 'reply_summary': 'Siap'})
        self.clock += timedelta(hours=2)
        self.env['marketing.trace']._cron_execute()
        self.assertEqual(self._trace(campaign, wait).state, 'processed')
        self.assertTrue(self._trace(campaign, yes))
        self.env.invalidate_all()
        self.assertEqual((self.step.stat_sent, self.step.stat_opened, self.step.stat_replied, self.step.stat_bounced), (1, 1, 1, 0))
        self.assertEqual(campaign.get_workflow()['roots'][0]['replied'], 1)

    # ------------------------------------------------------------------ piutang dan templat
    def test_followup_not_billed_twice(self):
        if 'followup_reminder_type' not in self.env['res.partner']._fields:
            self.skipTest('Tindak Lanjut Piutang tidak terpasang')
        invoice = self._invoice(self.sales_a, due_in=-7)
        campaign = self._campaign(template=self.env.ref('clickerp_wa_hub.template_invoice_overdue'))
        self.env.company.clickerp_followup_enabled = True
        self._run_steps(campaign, invoice)
        self.assertIn('Tindak Lanjut Piutang', self._trace(campaign).state_msg)
        self.partner.followup_reminder_type = 'manual'
        other = self._invoice(self.sales_a, due_in=-7)
        self._run_steps(campaign, other)
        self.assertEqual(self._logs(other).state, 'queued')

    def test_invoice_reminder_timeline(self):
        """H-3, H+0, H+7 dari templat bawaan, dan berhenti begitu lunas."""
        campaign = self.env['marketing.campaign'].with_user(self.owner).create({'name': 'Pengingat', 'user_id': self.owner.id})
        self.env['marketing.campaign.templates'].with_user(self.owner).apply(campaign, 'wa_invoice_reminder')
        self.assertEqual((campaign.date_offset_days, campaign.wa_state, campaign.state), (-3, 'dry_run', 'draft'))
        campaign.action_wa_go_live()
        campaign.action_start()
        invoice = self._invoice(self.sales_a, due_in=4)
        sent = []
        for _hour in range(24 * 14):
            self.clock += timedelta(hours=1)
            self.env['marketing.campaign']._cron_sync_participants()
            self.env['marketing.trace']._cron_execute()
            before = len(self.omni.sends)
            self._work()
            if len(self.omni.sends) > before:
                sent.append(((self.clock + timedelta(hours=7)).date() - invoice.invoice_date_due).days)
        self.assertEqual(len(sent), 3, sent)
        self.assertEqual(sent[0], -3)
        self.assertGreaterEqual(sent[2], 7)

    def test_all_templates_apply(self):
        Templates = self.env['marketing.campaign.templates']
        keys = [k for k in Templates.get_available() if k.startswith('wa_')]
        self.assertEqual(len(keys), 3)
        for key in keys:
            campaign = self.env['marketing.campaign'].create({'name': key})
            Templates.apply(campaign, key)
            self.assertTrue(campaign.has_whatsapp)
            self.assertTrue(all(s.wa_template_id for s in campaign._wa_steps()))

    def test_manual_choice_not_polluted(self):
        """Template kampanye tidak terpilih sendiri di layar kirim manual."""
        self._allow(self.sales_a, self.inbox_ma)
        for record in (self.order_a, self.partner):
            self.assertNotIn(self._composer(record, self.sales_a).template_id, self.t_promo | self.env.ref('clickerp_wa_marketing.template_quotation_followup'))

    def test_guides(self):
        guide = self.env['clickerp.guide.service']
        campaign = self._campaign(live=False)
        campaign.action_stop()
        self.assertNotIn('Kampanye belum berjalan', [g['title'] for g in guide.for_record('marketing.campaign', self.env['marketing.campaign.templates'].apply(campaign.copy(), 'wa_promo').id)])
        self.assertIn('WhatsApp masih Uji Coba', [g['title'] for g in guide.for_record('marketing.campaign', campaign.id)])
        campaign.action_wa_go_live()
        self.assertNotIn('WhatsApp masih Uji Coba', [g['title'] for g in guide.for_record('marketing.campaign', campaign.id)])
