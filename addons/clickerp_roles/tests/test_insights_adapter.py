"""Insights dengan dokumen sungguhan: kamus data, peristiwa, peran, dan gerbang persetujuan. Tanpa kunci AI dan tanpa jaringan."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_insights.models.insight_rules import RULES as SUMMARY_RULES
from odoo.addons.clickerp_roles.models.insight_bridge import QUEUE
from odoo.addons.clickerp_roles.models.insight_setup import CODE_RULES, DONE, RULES, PAUSED
from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_wa_hub.lib.guard import internal as wa_internal
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

TAGS = ('post_install', '-at_install', 'clickerp_roles', 'insight_adapter')


class AdapterCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.company = cls.env.company
        cls.department = cls.env['hr.department'].create({'name': 'Penjualan Uji', 'company_id': cls.company.id})
        cls.head = cls.person('Kepala Insight', 'role_sales_manager')
        cls.sales = cls.person('Sales Insight', 'role_sales', parent=cls.head)
        cls.supply_head = cls.person('Kepala Pembelian Insight', 'role_supply', 'purchase.group_purchase_manager')
        cls.supply = cls.person('Pembelian Insight', 'role_supply', parent=cls.supply_head)
        cls.director = cls.person('Direktur Insight', 'role_director', 'clickerp_pi_core.group_pi_pricing_approver', 'purchase.group_purchase_user')
        cls.department.manager_id = cls.head.employee_id
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Insight'})
        cls.vendor = cls.env['res.partner'].create({'name': 'PT Pemasok Insight', 'is_company': True})
        cls.product = cls.env['product.product'].create({'name': 'Alat Insight', 'type': 'consu', 'list_price': 100000})
        cls.Engine = cls.env['clickerp.insight.engine'].sudo()
        cls.Event = cls.env['clickerp.domain.event'].sudo()

    @classmethod
    def person(cls, name, role, *groups, parent=None):
        login = name.lower().replace(' ', '.') + '@example.com'
        user = cls.env['res.users'].create({'name': name, 'login': login, 'email': login, 'tz': 'UTC', 'group_ids': [(6, 0, [cls.env.ref(f'clickerp_roles.{role}').id, *(cls.env.ref(g).id for g in groups)])]})
        cls.env['hr.employee'].create({'name': name, 'user_id': user.id, 'company_id': cls.company.id, 'department_id': cls.department.id, 'parent_id': parent.employee_id.id if parent else False})
        return user

    def rule(self, code):
        return self.env['clickerp.insight.rule'].sudo().search([('code', '=', code)])

    def rows(self, code, record=None, live=True):
        return self.env['clickerp.insight'].sudo().with_context(active_test=live).search([('code', '=', code), ('res_id', '!=', False), *([('res_model', '=', record._name), ('res_id', '=', record.id)] if record else [])])

    def queue(self, record):
        return self.Event.search([('code', '=', QUEUE), ('res_model', '=', record._name), ('res_id', '=', record.id)])

    def inquiry(self, **vals):
        return self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'partner_id': self.partner.id, 'owner_id': self.sales.id, **vals})

    def purchase(self, **vals):
        return self.env['purchase.order'].with_user(self.supply).create({'partner_id': self.vendor.id, 'user_id': self.supply.id, 'order_line': [(0, 0, {'product_id': self.product.id, 'product_qty': 2, 'price_unit': 50000})], **vals})

    def late_purchase(self):
        order = self.purchase()
        order.button_confirm()
        order.sudo().date_planned = fields.Datetime.now() - timedelta(days=3)
        return order

    def aged(self, record, days):
        """Tahap sekarang seolah dimulai sekian hari lalu."""
        self.env.flush_all()
        self.env.cr.execute('DELETE FROM clickerp_insight_transition WHERE res_model = %s AND res_id = %s', [record._name, record.id])
        self.env.invalidate_all()
        Process = self.env['clickerp.insight.process']
        Process._note_move(record.sudo(), False, Process._stage_of(registry.process_of(record._name), record.sudo()), fields.Datetime.now() - timedelta(days=days))


@tagged(*TAGS)
class TestCatalog(AdapterCase):

    def test_registry_matches_the_models(self):
        """Pendaftaran yang tidak lagi cocok dengan modelnya ketahuan di sini, bukan di layar pengguna."""
        Rule = self.env['clickerp.insight.rule']
        for model, subject in registry.SUBJECTS.items():
            with self.subTest(model=model):
                Model = self.env[model].sudo()
                records = Model.search(self.Engine._base(subject), limit=5) | Model.search([], limit=5)
                self.assertIn(subject.domain, dict(registry.DOMAINS))
                for record in records:
                    for find in subject.people.values():
                        self.assertEqual(find(record)._name, 'res.users')
                facts = registry.facts_of(model)
                self.assertTrue(not subject.amount or subject.amount in facts)
                values = self.Engine._facts(records, list(facts))
                for record in records:
                    self.Engine._evidence(record, list(facts), values[record.id])
                    self.env['clickerp.insight.context'].sudo().resolve(model, record.id)
                for fact in facts.values():
                    if fact.path:
                        holder = Model
                        *hops, last = fact.path.split('.')
                        for hop in hops:
                            holder = holder[hop]
                        self.assertIn(last, holder._fields, fact.path)
                    if fact.type == 'selection':
                        self.assertTrue(Rule._options(fact), fact.code)
        for (model, method), _flow in registry.WORKFLOWS.items():
            self.assertTrue(callable(getattr(self.env[model], method, None)), f'{model}.{method}')

    def test_processes_follow_document_states(self):
        """Tahap proses adalah status dokumen itu sendiri, bukan status kedua."""
        self.assertEqual(len({p.model for p in registry.PROCESSES.values()}), len(registry.PROCESSES))
        for process in registry.PROCESSES.values():
            with self.subTest(process=process.code):
                self.assertIn(process.model, registry.SUBJECTS)
                if isinstance(process.stage, str):
                    self.assertEqual(set(process.stages), {k for k, _l in self.env[process.model]._fields[process.stage]._description_selection(self.env)})
                for key, stage in process.stages.items():
                    self.assertLessEqual(set(stage.next), set(process.stages), key)
                    self.assertTrue(stage.end or stage.step or key == 'idea', f'{key} tidak punya langkah berikutnya')

    def test_default_rules(self):
        for spec in RULES:
            with self.subTest(rule=spec['code']):
                rule = self.rule(spec['code'])
                self.assertEqual((rule.state, rule.has_changes), ('paused' if spec['code'] in PAUSED else 'active', False))
                self.assertEqual(sorted(rule.test_ids.mapped('expected')), [False, True])
                rule.test_ids._run()
                self.assertTrue(all(rule.test_ids.mapped('passed')))
                self.assertTrue(rule.impact and rule.audience_ids and all(rule.audience_ids.mapped('guidance')))
        self.assertEqual({r['code'] for r in SUMMARY_RULES} - set(CODE_RULES), set(), 'aturan bawaan program butuh nama dan bidang')
        self.assertFalse(self.env['clickerp.insight.rule'].sudo().search([('kind', '=', 'code'), ('code', 'not in', [r['code'] for r in SUMMARY_RULES])]))

    def test_defaults_never_overwrite_users(self):
        rule = self.rule('po_late')
        rule.with_user(self.director).write({'name': 'Barang belum datang', 'cooldown_hours': 5})
        rule.with_user(self.director).action_pause()
        self.env['clickerp.insight.rule']._install_defaults()
        self.assertEqual((rule.name, rule.cooldown_hours, rule.state), ('Barang belum datang', 5, 'paused'))
        self.assertIn('po_late', self.env['ir.config_parameter'].sudo().get_str(DONE))
        self.assertEqual(self.env['clickerp.insight.rule'].sudo().search_count([('code', '=', 'po_late')]), 1)

    def test_assistant_cannot_write_engine_data(self):
        for model in ('clickerp.insight', 'clickerp.insight.rule', 'clickerp.insight.rule.version', 'clickerp.insight.action', 'clickerp.insight.action.run', 'clickerp.insight.log'):
            self.assertIn(model, WRITE_DENIED_MODELS)

    def test_cost_fact_needs_cost_right(self):
        fact = registry.facts_of('pi.price.override')['margin']
        inquiry = self.inquiry()
        for user, allowed in ((self.sales, False), (self.director, True)):
            self.assertEqual(any(user.has_group(g) for g in fact.groups), allowed, user.name)
        record = self.env['pi.price.override'].sudo().search([], limit=1) or inquiry
        self.assertFalse(self.Engine._fact_visible(fact, record, self.sales))


@tagged(*TAGS)
class TestBridge(AdapterCase):

    def test_change_is_queued_once_then_evaluated(self):
        order = self.purchase()
        order.button_confirm()
        order.sudo().date_planned = fields.Datetime.now() - timedelta(days=3)
        moves = self.env['clickerp.insight.transition'].sudo().search([('res_model', '=', 'purchase.order'), ('res_id', '=', order.id)])
        self.assertTrue(moves.filtered('exact'), 'perpindahan tahap dicatat dari peristiwa yang sudah ada')
        self.assertTrue(all(moves.mapped('legal')))
        pending = self.queue(order).filtered(lambda e: e.state == 'pending')
        self.assertEqual(len(pending), len(set(pending.mapped('payload_json'))), 'satu antrean per jenis peristiwa')
        self.assertTrue(pending)
        self.assertFalse(self.rows('po_late', order), 'dokumen tidak menunggu penilaian')
        pending._process()
        pending._process()
        rows = self.rows('po_late', order)
        self.assertEqual(rows.user_id, self.supply | self.supply_head)
        self.assertEqual({r.user_id: r.guidance for r in rows}[self.supply], 'Hubungi pemasok dan perbarui tanggal datangnya')
        self.assertEqual(rows[0].correlation, order._work_correlation())

    def test_engine_failure_never_blocks_documents(self):
        with patch.object(type(self.Engine), '_rules_for', side_effect=RuntimeError('rusak')), mute_logger('odoo.addons.clickerp_pi_core.models.events'):
            order = self.purchase()
            order.button_confirm()
        self.assertEqual(order.state, 'purchase')
        failed = self.Event.search([('res_model', '=', 'purchase.order'), ('res_id', '=', order.id), ('state', '=', 'failed')])
        self.assertTrue(failed)
        failed._process()
        self.assertEqual(set(failed.mapped('state')), {'done'}, 'antrean mencoba lagi sampai berhasil')
        self.assertTrue(self.queue(order))

    def test_queue_retries_and_gives_up(self):
        order = self.purchase()
        event = self.queue(order)[:1] or self.Event._emit(QUEUE, order.sudo(), {'event': 'work.source.changed'})
        with patch.object(type(self.Engine), '_evaluate_document', side_effect=RuntimeError('rusak')), mute_logger('odoo.addons.clickerp_pi_core.models.events'):
            for _attempt in range(5):
                event._process()
        self.assertEqual((event.state, event.attempts), ('dead', 5))

    def test_rollback_leaves_nothing(self):
        before = self.Event.search_count([])
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.purchase()
            raise UserError('dibatalkan')
        self.assertEqual(self.Event.search_count([]), before)

    def test_related_document_is_followed(self):
        """Pencarian produk berubah: inquiry yang menunggunya ikut dinilai."""
        inquiry = self.inquiry(line_ids=[(0, 0, {'name': 'detektor xq yang tidak ada di katalog', 'qty': 1})])
        inquiry.action_analyze()
        inquiry.line_ids.action_request_discovery()
        self.queue(inquiry)._process()
        discovery = self.env['pi.discovery.request'].sudo().search([('origin_ids.res_model', '=', 'pi.inquiry.line'), ('origin_ids.res_id', '=', inquiry.line_ids.id)])
        self.assertTrue(discovery)
        done = self.queue(inquiry)
        discovery.owner_id = self.supply
        self.assertTrue(self.queue(inquiry) - done)


@tagged(*TAGS)
class TestRoles(AdapterCase):

    def test_blocked_inquiry_advice_per_role(self):
        inquiry = self.inquiry(line_ids=[(0, 0, {'name': 'detektor xq yang tidak ada di katalog', 'qty': 1})])
        inquiry.action_analyze()
        inquiry.line_ids.action_request_discovery()
        discovery = self.env['pi.discovery.request'].sudo().search([('origin_ids.res_model', '=', 'pi.inquiry.line'), ('origin_ids.res_id', '=', inquiry.line_ids.id)])
        discovery.owner_id = self.supply
        self.assertEqual(inquiry.state, 'sourcing')
        self.aged(inquiry, 5)
        self.aged(discovery, 5)
        self.Engine._evaluate(self.rule('inquiry_waiting_sourcing'), inquiry.sudo())
        self.Engine._evaluate(self.rule('discovery_blocks_inquiry'), discovery)
        rows = {r.user_id: r for r in self.rows('inquiry_waiting_sourcing', inquiry)}
        self.assertIn('Kabari pelanggan', rows[self.sales].guidance)
        self.assertIn(discovery.name, rows[self.sales].cause)
        self.assertEqual(rows[self.sales].cause_kind, 'inference')
        buyer = {r.user_id: r for r in self.rows('discovery_blocks_inquiry', discovery)}
        self.assertIn('Minta penawaran pemasok', buyer[self.supply].guidance)
        self.assertIn('Bantu cari pemasok', buyer[self.supply_head].guidance)
        self.assertNotIn(self.sales, buyer)
        detail = self.env['clickerp.insight.workspace'].with_user(self.sales).get_detail(rows[self.sales].id)
        self.assertEqual(detail['context']['process']['name'], 'Inquiry sampai Penawaran')
        self.assertTrue(any(a['best'] for a in detail['actions']))
        self.assertTrue(detail['evidence'] and detail['log'] and detail['rule']['text'])
        # Barisnya selesai sendiri begitu pencarian selesai.
        internal(discovery).write({'state': 'cancelled'})
        inquiry.sudo().action_cancel()
        self.Engine._evaluate(self.rule('inquiry_waiting_sourcing'), inquiry.sudo())
        self.assertFalse(self.rows('inquiry_waiting_sourcing', inquiry))

    def test_scopes_follow_the_organisation(self):
        order = self.late_purchase()
        self.Engine._evaluate(self.rule('po_late'), order.sudo())
        row = self.rows('po_late', order).filtered(lambda r: r.user_id == self.supply)
        Workspace = self.env['clickerp.insight.workspace']

        def seen(user, scope):
            offset = 0
            while True:  # basis data yang penuh punya lebih dari satu halaman
                page = Workspace.with_user(user).get_page('inbox', {'scope': scope, 'domain': 'purchase', 'offset': offset})
                if row.id in [i['id'] for i in page['items']]:
                    return True
                offset += page['limit']
                if offset >= page['total']:
                    return False
        self.assertTrue(seen(self.supply_head, 'team'))
        self.assertTrue(seen(self.director, 'organization'))
        for user, scope in ((self.sales, 'team'), (self.head, 'organization'), (self.supply, 'department')):
            with self.subTest(user=user.name, scope=scope), self.assertRaises(AccessError):
                seen(user, scope)
        self.assertIn(self.supply, self.Engine._scopes(self.head)['department'], 'satu departemen')
        if not self.env['purchase.order'].with_user(self.head).browse(order.id).has_access('read'):
            self.assertFalse(seen(self.head, 'department'), 'kepala departemen tidak otomatis boleh membaca semua dokumen anggotanya')

    def test_leave_type_stays_private(self):
        employee, day = self.sales.employee_id, self.env.company._clickerp_local_day() + timedelta(days=2)
        while day.weekday() > 4:
            day -= timedelta(days=1)
        self.sales.group_ids = [(4, self.env.ref('hr_holidays.group_hr_holidays_employee').id)]
        kind = self.env['hr.work.entry.type'].with_user(self.sales).search([('time_off_selectable', '=', True), ('requires_allocation', '=', False)], limit=1).sudo()
        kind.write({'name': 'Cuti Rahasia Medis', 'leave_validation_type': 'manager'})
        employee.sudo().leave_manager_id = self.head
        leave = self.env['hr.leave'].with_user(self.sales).create({'employee_id': employee.id, 'work_entry_type_id': kind.id, 'request_date_from': day, 'request_date_to': day}).sudo()
        self.Engine._evaluate(self.rule('leave_undecided'), leave)
        rows = self.rows('leave_undecided', leave)
        self.assertEqual(rows.user_id, self.head)
        self.assertNotIn('Rahasia', json.dumps([rows.title, rows.body, rows.res_name, rows.prompt, rows.evidence]))

    def test_stand_in_while_on_leave(self):
        with patch.object(type(self.Engine), '_away', lambda s, user: user == self.supply):
            order = self.late_purchase()
            self.Engine._evaluate(self.rule('po_late'), order.sudo())
            self.assertIn('Pengganti', self.rows('po_late', order).filtered(lambda r: r.user_id == self.supply_head).audience)

    def test_overdue_customer_and_cross_sell(self):
        extra = self.env['product.template'].create({'name': 'Baterai Insight', 'type': 'consu'})
        self.product.product_tmpl_id.optional_product_ids = extra
        invoice = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': self.env.company._clickerp_local_day() - timedelta(days=40), 'invoice_date_due': self.env.company._clickerp_local_day() - timedelta(days=10),
                                                   'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': 250000, 'tax_ids': []})]})
        invoice.action_post()
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [(0, 0, {'product_id': self.product.id})]})
        self.Engine._evaluate(self.rule('quote_cross_sell'), order.sudo())
        self.Engine._evaluate(self.rule('quote_overdue_customer'), order.sudo())
        self.assertIn('Baterai Insight', json.dumps(self.rows('quote_cross_sell', order).evidence))
        may_read = invoice.with_user(self.sales).has_access('read')
        self.assertEqual(bool(self.rows('quote_overdue_customer', order)), may_read, 'tunggakan hanya untuk yang boleh membaca fakturnya')

    def test_reply_waiting_and_message_draft(self):
        self.partner.email = 'pelanggan@example.com'
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [(0, 0, {'product_id': self.product.id})]})
        inbox = self.env['clickerp.wa.inbox'].sudo().search([], limit=1) or self.env['clickerp.wa.inbox'].sudo().create({'name': 'Uji', 'omni_inbox_id': 'uji-insight'})
        then = fields.Datetime.now() - timedelta(days=2)
        Log = self.env['clickerp.wa.dispatch.log'].sudo()
        with patch.object(type(Log), '_target', lambda s: order):
            wa_internal(Log).create({'idempotency_key': 'uji-insight', 'res_model': 'sale.order', 'res_id': order.id, 'res_name': 'Uji', 'message_category': 'negotiation', 'sent_by_user_id': self.sales.id, 'sent_via_inbox_id': inbox.id,
                                     'recipient_phone_e164': '+628000000002', 'state': 'delivered', 'sent_at': then - timedelta(hours=1), 'replied_at': then, 'reply_summary': 'Bisa kirim besok?'})
        self.Engine._evaluate(self.rule('customer_replied'), order.sudo())
        row = self.rows('customer_replied', order).filtered(lambda r: r.user_id == self.sales)
        self.assertEqual(row.priority, 'high')
        context = self.env['clickerp.insight.context'].with_user(self.sales).resolve('sale.order', order.id)
        self.assertIn('Bisa kirim besok?', json.dumps(context['sections']['communication']))
        channels = self.env['clickerp.insight.action.run'].with_user(self.sales)._message_channels(order)
        self.assertEqual(channels[-1].code, 'email')
        messages = self.env['mail.mail'].sudo().search_count([])
        result = self.env['clickerp.insight.action.run'].with_user(self.sales).execute(row.id, 'message', {'channel': 'email'})
        self.assertTrue(result['open'], result)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), messages, 'draf hanya dibuka, tidak dikirim')


@tagged(*TAGS)
class TestGateway(AdapterCase):

    def setUp(self):
        super().setUp()
        self.env['clickerp.approval.gate'].sudo().search([('model_id.model', '=', 'purchase.order')]).active = False
        self.order = self.purchase()
        rule = self.env['clickerp.insight.rule'].with_user(self.director).create({
            'name': 'Pesanan siap dikonfirmasi', 'subject': 'purchase.order', 'title': 'Konfirmasi {name}', 'conditions': {'match': 'all', 'groups': [{'match': 'all', 'negate': False, 'items': [{'fact': 'stage', 'op': 'in', 'value': ['draft']}]}]},
            'audience_ids': [(0, 0, {'kind': 'owner', 'guidance': 'Konfirmasi pesanannya', 'workflow': 'button_confirm', 'action_id': self.env.ref('clickerp_insights.action_workflow').id})],
            'test_ids': [(0, 0, {'given': {'stage': 'draft'}, 'expected': True}), (0, 0, {'given': {'stage': 'purchase'}, 'expected': False})]})
        rule.action_activate()
        self.Engine._evaluate(rule, self.order.sudo())
        self.row = self.rows(rule.code, self.order)
        self.Run = self.env['clickerp.insight.action.run'].with_user(self.supply)

    def submit(self):
        result = self.Run.execute(self.row.id, 'workflow')
        run = self.row.run_ids[:1]
        return result, run, self.env['clickerp.approval.request'].sudo().search([('res_model', '=', run._name), ('res_id', '=', run.id)])

    def test_approved_by_manager_runs_as_requester(self):
        result, run, request = self.submit()
        self.assertEqual((result['state'], self.order.state, request.state), ('waiting', 'draft', 'pending'))
        self.assertEqual(request.approver_ids.user_id, self.supply_head)
        self.assertTrue(self.Run.execute(self.row.id, 'workflow')['repeat'])
        request.with_user(self.supply_head).action_approve()
        self.assertEqual((request.state, run.state, self.order.state), ('approved', 'done', 'purchase'))
        self.assertEqual((run.user_id, run.approved_by), (self.supply, self.supply_head))
        self.assertEqual(self.row.state, 'resolved')
        with self.assertRaises(UserError):
            request.with_user(self.supply).action_draft()

    def test_requester_never_approves(self):
        _result, run, request = self.submit()
        self.supply.group_ids = [(4, self.env.ref('base.group_system').id), (4, self.env.ref('clickerp_approvals.group_approval_manager').id)]
        for method in ('action_approve', 'action_force_approve'):
            with self.subTest(method=method), self.assertRaises((UserError, AccessError)):
                getattr(request.with_user(self.supply), method)()
        self.assertEqual((run.state, self.order.state), ('waiting', 'draft'))

    def test_refused_and_cancelled(self):
        _result, run, request = self.submit()
        request.with_user(self.supply_head).action_refuse('Belum lengkap')
        self.assertEqual((run.state, self.order.state, self.row.state), ('refused', 'draft', 'new'))
        _result, run, request = self.submit()
        self.assertEqual(run.state, 'waiting', 'boleh diajukan lagi setelah ditolak')
        request.with_user(self.supply).action_cancel()
        self.assertEqual((run.state, self.order.state), ('cancelled', 'draft'))

    def test_condition_checked_after_approval(self):
        _result, run, request = self.submit()
        self.order.button_cancel()
        request.with_user(self.supply_head).action_approve()
        self.assertEqual((run.state, self.order.state), ('failed', 'cancel'))

    def test_without_approver(self):
        self.supply.employee_id.sudo().parent_id = False
        self.supply.employee_id.sudo().department_id = False
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.submit()
        self.assertEqual(self.order.state, 'draft')
