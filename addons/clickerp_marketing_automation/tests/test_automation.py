from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

PAST = timedelta(minutes=5)


class AutomationCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Partner = env['res.partner']
        cls.p1 = Partner.create({'name': 'Peserta Satu', 'email': 'satu@contoh.id'})
        cls.p2 = Partner.create({'name': 'Peserta Dua', 'email': 'dua@contoh.id'})
        cls.p_noemail = Partner.create({'name': 'Tanpa Email'})
        cls.partners = cls.p1 | cls.p2
        cls.campaign = env['marketing.campaign'].create({
            'name': 'Kampanye Uji', 'model_id': env['ir.model']._get('res.partner').id,
            'domain': repr([('id', 'in', cls.partners.ids)]),
        })

    def _activity(self, **vals):
        vals.setdefault('campaign_id', self.campaign.id)
        vals.setdefault('name', vals.get('activity_type', 'x'))
        return self.env['marketing.activity'].create(vals)

    def _run(self, campaign=None, rounds=6):
        """Majukan waktu: jalankan semua jejak terjadwal sampai habis (maks. rounds)."""
        campaign = campaign or self.campaign
        for _ in range(rounds):
            traces = campaign.trace_ids.filtered(lambda t: t.state == 'scheduled' and not t.is_test)
            if not traces:
                break
            traces.write({'schedule_date': fields.Datetime.now() - PAST})
            self.env['marketing.trace']._cron_execute()

    def _trace(self, activity, partner):
        return self.env['marketing.trace'].search([
            ('activity_id', '=', activity.id), ('participant_id.res_id', '=', partner.id)])


@tagged('post_install', '-at_install', 'clickerp_marketing_automation')
class TestCampaignEngine(AutomationCase):

    def test_01_start_requires_activity_and_enrolls(self):
        with self.assertRaises(UserError):
            self.campaign.action_start()
        a = self._activity(activity_type='log_note', note_body='Halo')
        self.campaign.action_start()
        self.assertEqual(self.campaign.state, 'running')
        self.assertEqual(self.campaign.running_count, 2)
        self.assertEqual(self.campaign.total_count, 2)
        self.assertEqual(len(a.trace_ids), 2)
        self.assertEqual(set(a.trace_ids.mapped('state')), {'scheduled'})

    def test_02_run_to_completion(self):
        a = self._activity(activity_type='log_note', note_body='Catatan otomatis')
        self.campaign.action_start()
        self._run()
        self.assertEqual(set(a.trace_ids.mapped('state')), {'processed'})
        self.assertEqual(self.campaign.completed_count, 2)
        self.assertEqual(self.campaign.running_count, 0)
        self.assertTrue(self.p1.message_ids.filtered(lambda m: 'Catatan otomatis' in (m.body or '')))
        self.assertEqual(a.success_count, 2)

    def test_03_email_creates_mailing_and_links_trace(self):
        a = self._activity(activity_type='send_email', subject='Halo dunia', body_html='<p>Isi</p>')
        self.campaign.action_start()
        self._run()
        self.assertTrue(a.mailing_id)
        self.assertEqual(a.mailing_id.marketing_activity_id, a)
        self.assertEqual(a.mailing_id.subject, 'Halo dunia')
        t = self._trace(a, self.p1)
        self.assertEqual(t.state, 'processed')
        self.assertEqual(len(t.mailing_trace_ids), 1)
        self.assertEqual(t.mailing_trace_ids.res_id, self.p1.id)
        self.assertEqual(self.campaign.mailing_count, 2)

    def test_04_wait_delays_children(self):
        a = self._activity(activity_type='log_note', note_body='A')
        w = self._activity(activity_type='wait', parent_id=a.id, interval_number=3, interval_type='days')
        b = self._activity(activity_type='log_note', note_body='B', parent_id=w.id)
        self.campaign.action_start()
        self.env['marketing.trace']._cron_execute()       # A jatuh tempo saat pendaftaran -> jalan
        self.assertEqual(set(a.trace_ids.mapped('state')), {'processed'})
        wait_trace = self._trace(w, self.p1)
        self.assertEqual(wait_trace.state, 'scheduled')
        self.assertGreater(wait_trace.schedule_date, fields.Datetime.now() + timedelta(days=2, hours=20))
        self.assertFalse(self._trace(b, self.p1))
        self.env['marketing.trace']._cron_execute()       # belum 3 hari -> Jeda belum jalan
        self.assertEqual(wait_trace.state, 'scheduled')
        self._run()
        self.assertEqual(self._trace(b, self.p1).state, 'processed')

    def test_05_split_by_interaction_yes_no(self):
        a = self._activity(activity_type='send_email', subject='S', body_html='<p>x</p>')
        s = self._activity(activity_type='split', parent_id=a.id, condition_mode='interaction', interaction='open')
        yes = self._activity(activity_type='log_note', note_body='YA', parent_id=s.id, branch='yes')
        no = self._activity(activity_type='update_record', parent_id=s.id, branch='no',
                            update_field_id=self.env['ir.model.fields']._get('res.partner', 'ref').id, update_value='BELUM-BUKA')
        self.campaign.action_start()
        self._run(rounds=1)
        # peserta 1 membuka email
        self._trace(a, self.p1).mailing_trace_ids.write({'trace_status': 'open'})
        self._run()
        self.assertEqual(self._trace(yes, self.p1).state, 'processed')
        self.assertFalse(self._trace(no, self.p1))
        self.assertEqual(self._trace(no, self.p2).state, 'processed')
        self.assertFalse(self._trace(yes, self.p2))
        self.assertEqual(self.p2.ref, 'BELUM-BUKA')
        self.assertFalse(self.p1.ref)

    def test_06_split_by_filter(self):
        s = self._activity(activity_type='split', condition_mode='filter', activity_domain=repr([('email', 'ilike', 'satu')]))
        yes = self._activity(activity_type='log_note', note_body='cocok', parent_id=s.id, branch='yes')
        no = self._activity(activity_type='log_note', note_body='tidak', parent_id=s.id, branch='no')
        self.campaign.action_start()
        self._run()
        self.assertTrue(self._trace(yes, self.p1))
        self.assertTrue(self._trace(no, self.p2))
        self.assertFalse(self._trace(yes, self.p2))

    def test_07_wait_condition_met_and_timeout(self):
        a = self._activity(activity_type='send_email', subject='K', body_html='<p>x</p>')
        wc = self._activity(activity_type='wait_condition', parent_id=a.id, condition_mode='interaction', interaction='click',
                            timeout_number=2, timeout_type='days')
        yes = self._activity(activity_type='log_note', note_body='klik', parent_id=wc.id, branch='yes')
        self.campaign.action_start()
        self._run(rounds=2)
        t1, t2 = self._trace(wc, self.p1), self._trace(wc, self.p2)
        self.assertEqual({t1.state, t2.state}, {'scheduled'})
        self.assertTrue(t1.deadline)
        # p1 mengklik; p2 tidak, dan batas waktu lewat
        self._trace(a, self.p1).mailing_trace_ids.write({'links_click_datetime': fields.Datetime.now()})
        t2.deadline = fields.Datetime.now() - PAST
        self._run(rounds=3)
        self.assertEqual(self._trace(yes, self.p1).state, 'processed')
        self.assertFalse(self._trace(yes, self.p2))
        self.assertEqual(t2.state, 'processed')          # selesai lewat batas waktu (cabang "tidak" kosong)
        self.assertIn('Batas waktu', t2.state_msg)

    def test_08_activity_filter_rejects(self):
        a = self._activity(activity_type='log_note', note_body='hanya satu', activity_domain=repr([('email', 'ilike', 'satu')]))
        self.campaign.action_start()
        self._run()
        self.assertEqual(self._trace(a, self.p1).state, 'processed')
        rejected = self._trace(a, self.p2)
        self.assertEqual(rejected.state, 'rejected')
        self.assertEqual(a.rejected_count, 1)
        self.assertEqual(self.campaign.completed_count, 2)

    def test_09_actions_subscription_activity_server(self):
        mlist = self.env['mailing.list'].create({'name': 'Daftar Uji MA'})
        sub = self._activity(activity_type='update_subscription', subscription_action='add', list_ids=[(6, 0, mlist.ids)])
        act = self._activity(activity_type='create_activity', parent_id=sub.id, activity_summary='Telepon', activity_deadline_days=2)
        server = self.env['ir.actions.server'].create({
            'name': 'Tandai MA', 'model_id': self.env['ir.model']._get('res.partner').id, 'state': 'code',
            'code': "record.write({'comment': 'dijalankan server action'})"})
        srv = self._activity(activity_type='server_action', parent_id=act.id, server_action_id=server.id)
        self.campaign.action_start()
        self._run()
        contact = self.env['mailing.contact'].search([('email', '=', 'satu@contoh.id')])
        self.assertEqual(contact.subscription_ids.list_id, mlist)
        self.assertTrue(self.p1.activity_ids.filtered(lambda a: a.summary == 'Telepon'))
        self.assertIn('dijalankan', self.p1.comment or '')
        self.assertEqual(self._trace(srv, self.p1).state, 'processed')
        # hapus langganan
        rem = self._activity(activity_type='update_subscription', subscription_action='remove', list_ids=[(6, 0, mlist.ids)])
        campaign2 = self.env['marketing.campaign'].create({
            'name': 'Hapus', 'model_id': self.campaign.model_id.id, 'domain': self.campaign.domain})
        rem.campaign_id = campaign2
        rem.parent_id = False
        campaign2.action_start()
        self._run(campaign2)
        self.assertFalse(contact.subscription_ids.filtered(lambda s: s.list_id == mlist))

    def test_10_stop_cancels_and_restart_restores(self):
        a = self._activity(activity_type='log_note', note_body='x')
        self.campaign.action_start()
        self.campaign.action_stop()
        self.assertEqual(self.campaign.state, 'stopped')
        self.assertEqual(set(a.trace_ids.mapped('state')), {'canceled'})
        self.env['marketing.trace']._cron_execute()
        self.assertEqual(set(a.trace_ids.mapped('state')), {'canceled'})
        self.campaign.action_start()
        self.assertEqual(set(a.trace_ids.mapped('state')), {'scheduled'})

    def test_11_unicity_and_reenroll(self):
        dup = self.env['res.partner'].create({'name': 'Duplikat', 'email': 'satu@contoh.id'})
        self.campaign.domain = repr([('id', 'in', (self.partners | dup).ids)])
        self.campaign.unique_field_id = self.env['ir.model.fields']._get('res.partner', 'email')
        self._activity(activity_type='log_note', note_body='x')
        self.campaign.action_start()
        names = set(self.campaign.participant_ids.mapped('name'))
        self.assertEqual(len(self.campaign.participant_ids), 2)       # salah satu email kembar dilewati
        self.assertIn('Peserta Dua', names)
        # daftar ulang setelah selesai
        self._run()
        self.campaign.unique_field_id = False
        before = len(self.campaign.participant_ids.filtered(lambda p: p.res_id == self.p2.id))
        self.campaign._enroll_records(self.p2)
        self.assertEqual(len(self.campaign.participant_ids.filtered(lambda p: p.res_id == self.p2.id)), before)  # re_enroll mati
        self.campaign.re_enroll = True
        self.campaign._enroll_records(self.p2)
        self.assertEqual(len(self.campaign.participant_ids.filtered(lambda p: p.res_id == self.p2.id)), before + 1)

    def test_12_filter_trigger_picks_up_new_records(self):
        self._activity(activity_type='log_note', note_body='x')
        self.campaign.action_start()
        self.assertEqual(self.campaign.total_count, 2)
        late = self.env['res.partner'].create({'name': 'Datang Belakangan', 'email': 'late@contoh.id'})
        self.campaign.domain = repr([('id', 'in', (self.partners | late).ids)])
        self.env['marketing.campaign']._cron_sync_participants()
        self.assertEqual(self.campaign.total_count, 3)
        self.env['marketing.campaign']._cron_sync_participants()    # tidak menggandakan
        self.assertEqual(self.campaign.total_count, 3)

    def test_13_date_and_anniversary_triggers(self):
        self._activity(activity_type='log_note', note_body='x')
        self.campaign.write({'trigger_type': 'date', 'domain': '[]',
                             'date_field_id': self.env['ir.model.fields']._get('res.partner', 'create_date').id})
        self.campaign.action_start()
        self.assertEqual(self.campaign.total_count, 0)       # data lama tidak membanjiri
        self.campaign.last_sync_date = fields.Datetime.now() - timedelta(hours=1)
        fresh = self.env['res.partner'].create({'name': 'Baru Daftar'})
        self.campaign._sync_participants()
        self.assertIn(fresh.id, self.campaign.participant_ids.mapped('res_id'))
        # hari jadi: create_date tepat setahun lalu
        annual = self.env['marketing.campaign'].create({
            'name': 'Hari Jadi', 'model_id': self.campaign.model_id.id, 'trigger_type': 'anniversary',
            'domain': repr([('id', '=', self.p1.id)]),
            'date_field_id': self.env['ir.model.fields']._get('res.partner', 'create_date').id})
        self._activity(campaign_id=annual.id, activity_type='log_note', note_body='selamat')
        last_year = fields.Datetime.now().replace(year=fields.Datetime.now().year - 1)
        self.env.cr.execute("UPDATE res_partner SET create_date = %s WHERE id = %s", (last_year, self.p1.id))
        self.env.invalidate_all()
        annual.action_start()
        self.assertEqual(annual.total_count, 1)

    def test_14_test_participant_manual_run(self):
        a = self._activity(activity_type='log_note', note_body='A')
        b = self._activity(activity_type='log_note', note_body='B', parent_id=a.id)
        self.campaign.action_start()
        wiz = self.env['marketing.campaign.test.wizard'].create({'campaign_id': self.campaign.id, 'res_id': self.p_noemail.id})
        wiz.action_launch()
        test_p = self.campaign.participant_ids.filtered('is_test')
        self.assertEqual(len(test_p), 1)
        self.assertEqual(self.campaign.test_count, 1)
        self.assertEqual(self.campaign.total_count, 2)        # uji tidak dihitung
        self.env['marketing.trace']._cron_execute()           # cron tidak menyentuh uji
        self.assertEqual(self._trace(a, self.p_noemail).state, 'scheduled')
        self._trace(a, self.p_noemail).action_execute()
        self.assertEqual(self._trace(a, self.p_noemail).state, 'processed')
        self._trace(b, self.p_noemail).action_execute()
        self.assertEqual(test_p.state, 'test')

    def test_15_participant_reset(self):
        a = self._activity(activity_type='log_note', note_body='A')
        self.campaign.action_start()
        self._run()
        p = self.campaign.participant_ids[:1]
        self.assertEqual(p.state, 'completed')
        p.action_reset()
        self.assertEqual(p.state, 'running')
        self.assertEqual(len(p.trace_ids), 1)
        self.assertEqual(p.trace_ids.state, 'scheduled')

    def test_16_error_in_one_participant_does_not_stop_others(self):
        server = self.env['ir.actions.server'].create({
            'name': 'Gagal', 'model_id': self.env['ir.model']._get('res.partner').id, 'state': 'code',
            'code': "if record.email.startswith('satu'):\n    raise ValueError('rusak')\nrecord.write({'comment': 'ok'})"})
        a = self._activity(activity_type='server_action', server_action_id=server.id)
        self.campaign.action_start()
        self._run()
        self.assertEqual(self._trace(a, self.p1).state, 'error')
        self.assertEqual(self._trace(a, self.p2).state, 'processed')

    def test_17_sms_activity_uses_sms_mailing(self):
        a = self._activity(activity_type='send_sms', sms_body='Halo via SMS')
        self.campaign.action_start()
        calls = []
        with patch('odoo.addons.mass_mailing.models.mailing.MailingMailing._action_send_mail',
                   lambda s, res_ids=None: calls.append((s.mailing_type, res_ids)) or True):
            self._run()
        self.assertEqual(a.mailing_id.mailing_type, 'sms')
        self.assertEqual(a.mailing_id.body_plaintext, 'Halo via SMS')
        self.assertEqual(sorted(c[1][0] for c in calls), sorted(self.partners.ids))

    def test_18_validation(self):
        with self.assertRaises(ValidationError):
            self.env['marketing.campaign'].create({'name': 'X', 'model_id': self.campaign.model_id.id, 'trigger_type': 'date'})
        a = self._activity(activity_type='log_note')
        with self.assertRaises(ValidationError):
            self._activity(activity_type='log_note', parent_id=a.id, branch='yes')    # cabang hanya di bawah split
        with self.assertRaises(ValidationError):
            a.parent_id = a


@tagged('post_install', '-at_install', 'clickerp_marketing_automation')
class TestTemplatesAndWorkflow(AutomationCase):

    def test_20_workflow_tree(self):
        a = self._activity(activity_type='send_email', subject='S', body_html='<p>x</p>')
        w = self._activity(activity_type='wait', parent_id=a.id)
        s = self._activity(activity_type='split', parent_id=w.id, condition_mode='interaction', interaction='open')
        self._activity(activity_type='log_note', parent_id=s.id, branch='yes')
        data = self.campaign.get_workflow()
        self.assertEqual(len(data['roots']), 1)
        root = data['roots'][0]
        self.assertEqual(root['children'][0]['children'][0]['children'][0]['branch'], 'yes')
        self.assertEqual(root['type_label'], 'Kirim Email')

    def test_21_all_templates_apply_and_run(self):
        templates = self.env['marketing.campaign.templates']
        available = templates.get_available()
        self.assertIn('welcome', available)
        self.assertIn('double_optin', available)
        for key in available:
            campaign = self.env['marketing.campaign'].create({'name': 'T ' + key})
            templates.apply(campaign, key)
            self.assertTrue(campaign.activity_ids, key)
            self.assertTrue(all(a.parent_id.campaign_id == campaign for a in campaign.activity_ids if a.parent_id), key)
        optin = self.env['marketing.campaign'].search([('name', '=', 'T double_optin')])
        self.assertEqual(optin.model_name, 'mailing.contact')
        self.assertTrue(self.env['mailing.list'].search([('name', '=', 'Kontak Terkonfirmasi')]))
        wiz = self.env['marketing.campaign.template.wizard'].create({'campaign_id': self.campaign.id, 'template': 'welcome'})
        wiz.action_apply()
        self.assertEqual(len(self.campaign.activity_ids), 5)
        self.campaign.action_start()
        with self.assertRaises(UserError):
            self.env['marketing.campaign.template.wizard'].create({'campaign_id': self.campaign.id, 'template': 'welcome'}).action_apply()

    def test_22_manual_enroll_wizard(self):
        self._activity(activity_type='log_note')
        self.campaign.write({'trigger_type': 'manual'})
        self.campaign.action_start()
        self.assertEqual(self.campaign.total_count, 0)
        wiz = self.env['marketing.campaign.enroll.wizard'].create({
            'campaign_id': self.campaign.id, 'domain': repr([('id', 'in', self.partners.ids)])})
        self.assertEqual(wiz.count, 2)
        wiz.action_enroll()
        self.assertEqual(self.campaign.total_count, 2)

    def test_23_campaign_counts_and_views(self):
        self._activity(activity_type='send_email', subject='S', body_html='<p>x</p>')
        self.campaign.action_start()
        self._run()
        for method in ('action_view_participants', 'action_view_traces', 'action_view_mailings', 'action_view_clicks', 'action_view_tests'):
            self.assertTrue(getattr(self.campaign, method)()['res_model'])
        self.assertEqual(self.campaign.action_open_workflow()['tag'], 'clickerp_marketing_workflow')
        views = self.env['marketing.campaign'].get_views([(False, 'form'), (False, 'list'), (False, 'kanban'), (False, 'search')])
        self.assertTrue(views['views'])


@tagged('post_install', '-at_install', 'clickerp_marketing_automation')
class TestWebhook(HttpCase):

    def test_30_webhook_enrolls_records(self):
        partner = self.env['res.partner'].create({'name': 'Via Webhook', 'email': 'hook@contoh.id'})
        campaign = self.env['marketing.campaign'].create({
            'name': 'Webhook', 'model_id': self.env['ir.model']._get('res.partner').id, 'trigger_type': 'webhook'})
        self.env['marketing.activity'].create({'campaign_id': campaign.id, 'name': 'Catat', 'activity_type': 'log_note'})
        campaign.action_start()
        self.env.cr.flush()
        self.env.cr.commit = lambda: None
        url = f'/marketing_automation/webhook/{campaign.webhook_token}'
        res = self.url_open(url, data=b'{"id": %d}' % partner.id, headers={'Content-Type': 'application/json'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['enrolled'], 1)
        self.assertEqual(self.url_open(url, data=b'{}', headers={'Content-Type': 'application/json'}).status_code, 400)
        self.assertEqual(self.url_open('/marketing_automation/webhook/salah', data=b'{}', headers={'Content-Type': 'application/json'}).status_code, 404)


@tagged('post_install', '-at_install', 'clickerp_marketing_automation')
class TestAdvancedFeatures(AutomationCase):

    def _event_campaign(self, event_type, **kw):
        campaign = self.env['marketing.campaign'].create({
            'name': 'Peristiwa ' + event_type, 'model_id': self.campaign.model_id.id,
            'trigger_type': 'event', 'event_type': event_type, **kw})
        self._activity(campaign_id=campaign.id, activity_type='log_note', note_body='x')
        campaign.action_start()
        return campaign

    def test_40_event_validation(self):
        with self.assertRaises(ValidationError):
            self.env['marketing.campaign'].create({
                'name': 'X', 'model_id': self.env['ir.model']._get('res.users').id, 'trigger_type': 'event', 'event_type': 'purchase'})
        with self.assertRaises(ValidationError):
            self.env['marketing.campaign'].create({'name': 'Y', 'model_id': self.campaign.model_id.id, 'trigger_type': 'event'})

    def test_41_event_subscribe(self):
        mlist = self.env['mailing.list'].create({'name': 'Daftar Peristiwa'})
        other = self.env['mailing.list'].create({'name': 'Daftar Lain'})
        campaign = self._event_campaign('subscribe', event_list_ids=[(6, 0, mlist.ids)])
        contact = self.env['mailing.contact'].create({'name': 'Peserta Satu', 'email': 'satu@contoh.id'})
        self.env['mailing.subscription'].create({'contact_id': contact.id, 'list_id': other.id})
        self.assertEqual(campaign.total_count, 0)               # daftar lain tidak memicu
        self.env['mailing.subscription'].create({'contact_id': contact.id, 'list_id': mlist.id})
        self.assertEqual(campaign.participant_ids.res_id, self.p1.id)
        self.env['mailing.subscription'].create({'contact_id': contact.id, 'list_id': mlist.id, 'opt_out': True}) \
            if False else None

    def test_42_event_purchase_and_cart(self):
        product = self.env['product.product'].create({'name': 'Produk Peristiwa', 'type': 'consu'})
        other = self.env['product.product'].create({'name': 'Produk Lain', 'type': 'consu'})
        purchase = self._event_campaign('purchase', event_product_ids=[(6, 0, product.ids)])
        cart = self._event_campaign('cart', event_product_ids=[(6, 0, product.ids)])
        order = self.env['sale.order'].create({'partner_id': self.p2.id, 'order_line': [(0, 0, {'product_id': other.id, 'product_uom_qty': 1})]})
        self.assertEqual(cart.total_count, 0)
        order.write({'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 1})]})
        self.assertEqual(cart.participant_ids.res_id, self.p2.id)
        order.action_confirm()
        self.assertEqual(purchase.participant_ids.res_id, self.p2.id)
        order2 = self.env['sale.order'].create({'partner_id': self.p1.id, 'order_line': [(0, 0, {'product_id': other.id, 'product_uom_qty': 1})]})
        order2.action_confirm()
        self.assertEqual(purchase.total_count, 1)

    def test_43_event_respects_campaign_domain_and_state(self):
        campaign = self._event_campaign('purchase', domain=repr([('id', '=', self.p1.id)]))
        product = self.env['product.product'].create({'name': 'P', 'type': 'consu'})
        self.env['sale.order'].create({'partner_id': self.p2.id, 'order_line': [(0, 0, {'product_id': product.id})]}).action_confirm()
        self.assertEqual(campaign.total_count, 0)
        campaign.action_stop()
        self.env['sale.order'].create({'partner_id': self.p1.id, 'order_line': [(0, 0, {'product_id': product.id})]}).action_confirm()
        self.assertEqual(campaign.total_count, 0)

    def test_44_coupon_activity(self):
        program = self.env['marketing.campaign.templates']._coupon_program('Program Uji MA')
        self.assertEqual(program.program_type, 'coupons')
        a = self._activity(activity_type='coupon', loyalty_program_id=program.id, subject='Kode {coupon_code}',
                           body_html='<p>Pakai <b>{coupon_code}</b></p>')
        no_program = self._activity(activity_type='coupon', name='tanpa program')
        self.campaign.action_start()
        self._run()
        t = self._trace(a, self.p1)
        self.assertEqual(t.state, 'processed')
        card = self.env['loyalty.card'].search([('program_id', '=', program.id), ('partner_id', '=', self.p1.id)])
        self.assertEqual(len(card), 1)
        mail = self.env['mail.mail'].search([('email_to', '=', 'satu@contoh.id'), ('subject', 'like', card.code)])
        self.assertTrue(mail)
        self.assertIn(card.code, mail.body_html)
        self.assertEqual(self._trace(no_program, self.p1).state, 'rejected')

    def test_45_use_calendar_pushes_to_working_hours(self):
        calendar = self.env['resource.calendar'].create({
            'name': 'Kalender Uji MA',
            'attendance_ids': [(0, 0, {'dayofweek': str(d), 'hour_from': 9, 'hour_to': 17, 'day_period': 'morning'}) for d in range(5)]})
        self.env.company.tz = 'Asia/Jakarta'
        self.campaign.write({'use_calendar': True, 'calendar_id': calendar.id})
        saturday = fields.Datetime.to_datetime('2031-03-08 03:00:00')       # Sabtu 03:00
        self.assertEqual(saturday.weekday(), 5)
        nxt = self.campaign._next_work_time(saturday)
        self.assertEqual(nxt.weekday(), 0)                                    # Senin
        self.assertEqual(nxt.hour, 2)                                    # 09.00 WIB
        weekday = fields.Datetime.to_datetime('2031-03-05 03:30:00')         # Rabu jam kerja
        self.assertEqual(self.campaign._next_work_time(weekday), weekday)
        self.campaign.use_calendar = False
        self.assertEqual(self.campaign._next_work_time(saturday), saturday)
        # saat memakai kalender, jejak dijadwalkan di jam kerja
        self.campaign.use_calendar = True
        a = self._activity(activity_type='log_note', note_body='x')
        self.campaign.action_start()
        t = a.trace_ids[:1]
        self.assertTrue(t)
        hour = t.schedule_date.hour
        self.assertTrue(2 <= hour <= 10 and t.schedule_date.weekday() < 5)

    def test_46_design_email_syncs_with_mailing(self):
        a = self._activity(activity_type='send_email', subject='Awal', body_html='<p>Awal</p>')
        action = a.action_design_email()
        mailing = self.env['mailing.mailing'].browse(action['res_id'])
        self.assertEqual(mailing, a.mailing_id)
        self.assertEqual(action['res_model'], 'mailing.mailing')
        mailing.write({'subject': 'Diubah di editor', 'body_html': '<p>Desain baru</p>'})
        self.assertEqual(a.subject, 'Diubah di editor')
        self.assertIn('Desain baru', a.body_html)
        a.write({'subject': 'Diubah di aktivitas'})
        self.assertEqual(mailing.subject, 'Diubah di aktivitas')
        with self.assertRaises(UserError):
            self._activity(activity_type='log_note').action_design_email()

    def test_47_new_ecommerce_templates(self):
        templates = self.env['marketing.campaign.templates']
        self.assertTrue({'birthday_discount', 'purchase_followup', 'repeat_customers'} <= set(templates.get_available()))
        c1 = self.env['marketing.campaign'].create({'name': 'Ultah'})
        templates.apply(c1, 'birthday_discount')
        self.assertEqual(c1.activity_ids.activity_type, 'coupon')
        self.assertTrue(c1.activity_ids.loyalty_program_id)
        self.assertEqual(c1.trigger_type, 'anniversary')
        c2 = self.env['marketing.campaign'].create({'name': 'Follow-up'})
        templates.apply(c2, 'purchase_followup')
        self.assertEqual((c2.trigger_type, c2.event_type), ('event', 'purchase'))
        c3 = self.env['marketing.campaign'].create({'name': 'Berulang'})
        templates.apply(c3, 'repeat_customers')
        self.assertEqual(len(c3.activity_ids), 4)
        self.assertEqual(c3.activity_ids.filtered(lambda a: a.activity_type == 'split').activity_domain, "[('sale_order_count', '>', 1)]")

    def test_48_ai_campaign_generation(self):
        from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
        spec = {
            'name': 'Kampanye AI', 'model': 'res.partner', 'trigger': 'manual',
            'activities': [
                {'key': 'a', 'type': 'send_email', 'name': 'Perkenalan', 'subject': 'Halo', 'body': '<p>Hai</p>'},
                {'key': 'b', 'parent': 'a', 'type': 'wait', 'name': 'Tunggu', 'interval_number': 2, 'interval_type': 'days'},
                {'key': 'c', 'parent': 'b', 'type': 'split', 'name': 'Buka?', 'interaction': 'open', 'source': 'a'},
                {'key': 'd', 'parent': 'c', 'branch': 'yes', 'type': 'log_note', 'name': 'Catat', 'note_body': 'terbuka'},
            ]}
        import json
        provider = ScriptedProvider([{'content': [{'type': 'text', 'text': 'Berikut rancangannya:\n```json\n' + json.dumps(spec) + '\n```'}]}])
        campaign = self.env['marketing.campaign'].create({'name': 'Draf AI'})
        wiz = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': campaign.id, 'prompt': 'Buat alur sambutan'})
        with patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: provider):
            wiz.action_generate()
        self.assertEqual(len(campaign.activity_ids), 4)
        self.assertEqual(campaign.trigger_type, 'manual')
        split = campaign.activity_ids.filtered(lambda a: a.activity_type == 'split')
        self.assertEqual(split.source_activity_id.activity_type, 'send_email')
        self.assertEqual(split.child_ids.branch, 'yes')
        self.assertIn('Buat alur sambutan', provider.calls[0]['messages'][0]['content'][0]['text'])

    def test_49_ai_rejects_unsafe_or_invalid_specs(self):
        from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
        tpl = self.env['marketing.campaign.templates']
        base = {'model': 'res.partner', 'trigger': 'manual'}
        bad_specs = [
            {**base, 'activities': [{'key': 'a', 'type': 'server_action', 'name': 'x'}]},                  # tipe tak diizinkan
            {**base, 'model': 'tidak.ada', 'activities': [{'key': 'a', 'type': 'log_note'}]},
            {**base, 'activities': [{'key': 'a', 'type': 'log_note', 'branch': 'yes'}]},                  # cabang tanpa split
            {**base, 'activities': [{'key': 'a', 'parent': 'z', 'type': 'log_note'}]},                    # induk belum ada
            {**base, 'activities': [{'key': 'a', 'type': 'log_note'}, {'key': 'a', 'type': 'log_note'}]}, # key ganda
            {**base, 'activities': []},
            {**base, 'trigger': 'event', 'activities': [{'key': 'a', 'type': 'log_note'}]},               # event tanpa jenis
        ]
        for spec in bad_specs:
            with self.assertRaises(ValueError, msg=str(spec)):
                tpl.validate_ai_spec(spec)
        # nilai berlebihan dipotong, bukan diteruskan
        clean = tpl.validate_ai_spec({**base, 'activities': [{'key': 'a', 'type': 'wait', 'interval_number': 99999, 'interval_type': 'ngawur'}]})
        self.assertEqual(clean['activities'][0]['interval_number'], 365)
        self.assertEqual(clean['activities'][0]['interval_type'], 'days')
        # tanpa JSON / tanpa penyedia: pesan jelas
        campaign = self.env['marketing.campaign'].create({'name': 'Gagal AI'})
        wiz = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': campaign.id, 'prompt': 'apa saja'})
        with patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: None):
            with self.assertRaises(UserError):
                wiz.action_generate()
        provider = ScriptedProvider([{'content': [{'type': 'text', 'text': 'maaf tidak bisa'}]}])
        with patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: provider):
            with self.assertRaises(UserError):
                wiz.action_generate()
        self.assertFalse(campaign.activity_ids)

    def test_50_ai_wizard_blocked_while_running(self):
        self._activity(activity_type='log_note')
        self.campaign.action_start()
        wiz = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': self.campaign.id, 'prompt': 'x'})
        with self.assertRaises(UserError):
            wiz.action_generate()


@tagged('post_install', '-at_install', 'clickerp_marketing_automation', 'zf_gate')
class TestTemplateDoesNotWipe(AutomationCase):
    """Templat tidak menghapus aktivitas buatan pengguna tanpa persetujuan (ZF-036)."""

    def test_template_requires_explicit_replace(self):
        mine = self._activity(activity_type='log_note')
        wiz = self.env['marketing.campaign.template.wizard'].create({'campaign_id': self.campaign.id, 'template': 'welcome'})
        with self.assertRaises(UserError):
            wiz.action_apply()
        self.assertTrue(mine.exists())
        wiz.replace_existing = True
        wiz.action_apply()
        self.assertFalse(mine.exists())
