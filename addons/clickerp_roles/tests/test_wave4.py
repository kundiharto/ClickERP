import json
from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
from odoo.addons.clickerp_ai.models.ai_tools import METHOD_WHITELIST, run_tool
from odoo.addons.clickerp_insights.models.insight_rules import RULES

NEW_RULES = {'helpdesk_sla_failed', 'helpdesk_unassigned', 'approvals_waiting_me', 'sign_expiring', 'planning_open_shifts',
             'appointments_pending', 'fsm_overdue', 'payslips_unpaid', 'bank_unreconciled_old', 'barcode_unknown_scans'}


def scripted(payload):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return ScriptedProvider([{'content': [{'type': 'text', 'text': text}], 'stop_reason': 'end_turn'}])


def rule_fn(code):
    return next(r['fn'] for r in RULES if r['code'] == code)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestInsightRules(TransactionCase):

    def test_01_rules_registered_next_to_core_and_mrp(self):
        codes = {r['code'] for r in RULES}
        self.assertTrue(NEW_RULES <= codes, NEW_RULES - codes)
        self.assertIn('invoices_overdue', codes)
        self.assertIn('mrp_orders_late', codes)

    def test_02_helpdesk_rules(self):
        team = self.env.ref('clickerp_helpdesk.team_support')
        partner = self.env['res.partner'].create({'name': 'Pelanggan Insight', 'email': 'ins@example.com'})
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Lama', 'team_id': team.id, 'partner_id': partner.id})
        self.env.cr.execute("UPDATE clickerp_helpdesk_ticket SET create_date = now() - interval '3 days' WHERE id = %s", [ticket.id])
        ticket.invalidate_recordset()
        result = rule_fn('helpdesk_unassigned')(self.env)
        self.assertTrue(result and result['count'] >= 1)
        self.assertEqual(result['res_model'], 'clickerp.helpdesk.ticket')
        sla = self.env['clickerp.helpdesk.sla'].create({'name': 'Uji', 'team_id': team.id, 'stage_id': self.env.ref('clickerp_helpdesk.stage_solved').id, 'time_hours': 1})
        ticket.team_id.use_sla = True
        ticket._sla_sync()
        ticket.sla_ids.deadline = fields.Datetime.subtract(fields.Datetime.now(), hours=2)
        self.env['clickerp.helpdesk.ticket']._cron_sla()
        failed = rule_fn('helpdesk_sla_failed')(self.env)
        self.assertTrue(failed and failed['severity'] == 'critical')
        self.assertTrue(sla)

    def test_03_approval_sign_planning_appointment_fsm_rules(self):
        approver = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Approver Insight', 'login': 'ins_app', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        cat = self.env['clickerp.approval.category'].create({'name': 'Uji Insight', 'approver_ids': [(0, 0, {'user_id': approver.id, 'required': True})]})
        req = self.env['clickerp.approval.request'].create({'category_id': cat.id, 'name': 'Minta'})
        req.action_confirm()
        found = rule_fn('approvals_waiting_me')(self.env(user=approver))
        self.assertTrue(found and found['count'] == 1)
        self.assertIsNone(rule_fn('approvals_waiting_me')(self.env))   # bukan approver → tak ada rekomendasi

        slot_start = fields.Datetime.now() + timedelta(days=2)
        slot = self.env['clickerp.planning.slot'].create({'start_datetime': slot_start, 'end_datetime': slot_start + timedelta(hours=8)})
        slot.action_publish()
        self.assertTrue(rule_fn('planning_open_shifts')(self.env)['count'] >= 1)

        appt = self.env['clickerp.appointment.type'].create({'name': 'Insight', 'user_ids': [(6, 0, approver.ids)]})
        self.env['clickerp.appointment.booking'].create({
            'type_id': appt.id, 'name': 'Tamu', 'email': 't@example.com', 'start': fields.Datetime.now() + timedelta(days=1),
            'stop': fields.Datetime.now() + timedelta(days=1, hours=1), 'state': 'pending'})
        self.assertTrue(rule_fn('appointments_pending')(self.env)['count'] >= 1)

        task = self.env['project.task'].create({'name': 'Terlambat', 'project_id': self.env.ref('clickerp_field_service.project_fsm').id})
        task.fsm_end = fields.Datetime.now() - timedelta(hours=1)
        self.assertTrue(rule_fn('fsm_overdue')(self.env)['count'] >= 1)

    def test_04_remaining_rules_run_cleanly(self):
        for code in ('sign_expiring', 'payslips_unpaid', 'bank_unreconciled_old'):
            result = rule_fn(code)(self.env)
            self.assertTrue(result is None or (result['count'] >= 1 and result['res_model']), code)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestAiAndBridges(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.team = cls.env.ref('clickerp_helpdesk.team_support')
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Bridge', 'email': 'bridge@example.com'})
        cls.ticket = cls.env['clickerp.helpdesk.ticket'].create({
            'name': 'Printer tidak bisa mencetak faktur', 'team_id': cls.team.id, 'partner_id': cls.partner.id,
            'description': '<p>Printer menolak mencetak, lampu merah menyala.</p>'})

    def test_01_whitelist_extended(self):
        for model, method in (('clickerp.helpdesk.ticket', 'action_close'), ('clickerp.planning.slot', 'action_publish'),
                              ('clickerp.sign.request', 'action_send'), ('clickerp.appointment.booking', 'action_confirm'),
                              ('project.task', 'action_fsm_validate'), ('clickerp.approval.request', 'action_confirm')):
            self.assertIn(method, METHOD_WHITELIST[model])
        self.assertNotIn('action_approve', METHOD_WHITELIST['clickerp.approval.request'], 'AI tidak boleh menyetujui permintaan')
        conversation = self.env['clickerp.ai.conversation'].create({'user_id': self.env.uid})
        text, is_error = run_tool(self.env, conversation, 'propose_action', {
            'model': 'clickerp.helpdesk.ticket', 'method': 'action_close', 'ids': [self.ticket.id], 'reason': 'Selesai'}, 'tu_1')
        self.assertFalse(is_error, text)
        self.assertFalse(self.ticket.closed, 'usulan belum dijalankan sebelum disetujui pengguna')

    def test_02_classify_applies_only_known_values(self):
        tag = self.env['clickerp.helpdesk.tag'].create({'name': 'Perangkat Keras'})
        ttype = self.env.ref('clickerp_helpdesk.type_incident')
        provider = scripted({'tags': ['perangkat keras', 'Tag Ngawur'], 'type': 'Gangguan', 'priority': '2', 'reason': 'printer'})
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            vals = self.ticket.action_ai_classify()
        self.assertEqual(self.ticket.tag_ids, tag)
        self.assertEqual(self.ticket.ticket_type_id, ttype)
        self.assertEqual(self.ticket.priority, '2')
        self.assertIn('priority', vals)
        sent = provider.calls[0]['messages'][0]['content'][0]['text']
        self.assertNotIn('bridge@example.com', sent)
        self.assertIn('purpose' if False else 'helpdesk.classify', {l.tool for l in self.env['clickerp.ai.log'].sudo().search([('kind', '=', 'llm_call')])})
        bad = scripted({'tags': [], 'type': 'tidak ada', 'priority': '9'})
        before = self.ticket.priority
        with patch.object(AiConversation, '_get_provider', return_value=bad):
            self.ticket.action_ai_classify()
        self.assertEqual(self.ticket.priority, before)

    def test_03_draft_reply_is_internal_note_with_knowledge(self):
        self.env['clickerp.knowledge.article'].create({
            'name': 'Panduan printer mencetak', 'body': '<p>Matikan lalu hidupkan printer, periksa kertas.</p>', 'internal_permission': 'write'})
        suggestions = self.ticket._knowledge_suggestions()
        self.assertTrue(any('printer' in s['name'].lower() for s in suggestions))
        provider = scripted('Halo, silakan matikan dan hidupkan printer.')
        provider.script[0]['content'][0]['text'] = 'Halo, silakan matikan dan hidupkan printer.'
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            text = self.ticket.action_ai_draft_reply()
        self.assertIn('printer', text)
        self.assertIn('Panduan printer mencetak', provider.calls[0]['messages'][0]['content'][0]['text'])
        note = self.env['mail.message'].search([('model', '=', self.ticket._name), ('res_id', '=', self.ticket.id), ('body', 'ilike', 'Draf balasan AI')])
        self.assertTrue(note)
        self.assertEqual(note.subtype_id, self.env.ref('mail.mt_note'), 'draf adalah catatan internal, bukan pesan ke pelanggan')
        articles = self.ticket.action_suggest_articles()
        self.assertTrue(articles)

    def test_04_marketing_events_from_other_modules(self):
        partner_model = self.env['ir.model']._get('res.partner')
        campaign = self.env['marketing.campaign'].create({
            'name': 'Survei setelah tiket', 'model_id': partner_model.id, 'trigger_type': 'event', 'event_type': 'ticket_closed'})
        self.env['marketing.activity'].create({'campaign_id': campaign.id, 'name': 'Catat', 'activity_type': 'log_note', 'note_body': 'x'})
        campaign.action_start()
        self.ticket.stage_id = self.env.ref('clickerp_helpdesk.stage_solved')
        self.assertEqual(campaign.participant_ids.res_id, self.partner.id)
        # janji temu terkonfirmasi
        c2 = self.env['marketing.campaign'].create({'name': 'Terima kasih janji temu', 'model_id': partner_model.id,
                                                    'trigger_type': 'event', 'event_type': 'booking_confirmed'})
        self.env['marketing.activity'].create({'campaign_id': c2.id, 'name': 'Catat', 'activity_type': 'log_note', 'note_body': 'x'})
        c2.action_start()
        host = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Host Bridge', 'login': 'host_bridge', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        today = fields.Date.context_today(self.env['res.users'])
        monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        appt = self.env['clickerp.appointment.type'].create({
            'name': 'Bridge', 'published': True, 'duration': 1, 'slot_interval': 1, 'tz': 'Asia/Jakarta', 'user_ids': [(6, 0, host.ids)],
            'max_schedule_days': 60, 'slot_ids': [(0, 0, {'weekday': '0', 'start_hour': 9, 'end_hour': 12})]})
        slot = appt.get_slots(monday, monday)[0]
        appt.book(slot['start'], 'Tamu Bridge', 'tamubridge@example.com')
        self.assertEqual(c2.total_count, 1)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestBarcodeInsight(TransactionCase):

    def test_barcode_unknown_scans_rule(self):
        fn = next(r['fn'] for r in RULES if r['code'] == 'barcode_unknown_scans')
        self.assertIsNone(fn(self.env))
        Log = self.env['clickerp.barcode.scan.log']
        for i in range(5):
            Log.create({'barcode': 'GAIB-%d' % i, 'status': 'unknown', 'kind': 'unknown'})
        res = fn(self.env)
        self.assertEqual(res['count'], 5)
        self.assertEqual(res['res_model'], 'clickerp.barcode.scan.log')
