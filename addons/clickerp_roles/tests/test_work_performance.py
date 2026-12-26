"""Dokumen sungguhan dari modul lain menghasilkan pengukuran yang benar (tanpa kunci AI dan tanpa jaringan)."""
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

import requests

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_wa_hub.lib.guard import internal as wa_internal
from odoo.addons.clickerp_wa_hub.tests.common import ENV, Response
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


def at(day, hour, minute=0):
    return datetime(2027, 2, day, hour, minute)     # 1 Februari 2027 = Senin


class WorkCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.company = cls.env.company
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'Uji Kinerja', 'company_id': cls.company.id, 'work_tz': 'UTC',
            'attendance_ids': [(5, 0, 0), *[(0, 0, {'dayofweek': d, 'hour_from': a, 'hour_to': b}) for d in '01234' for a, b in ((8, 12), (13, 17))]]})
        cls.env['clickerp.work.calendar.assignment'].create({'calendar_id': cls.calendar.id, 'company_id': cls.company.id})
        cls.staff, cls.boss, cls.second = (cls.make_user(n, r) for n, r in (('Staf Hook', 'role_admin'), ('Manajer Hook', 'role_sales_manager'), ('Kedua Hook', 'role_sales_manager')))
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Hook'})
        cls.Instance = cls.env['clickerp.sla.instance'].sudo()

    @classmethod
    def make_user(cls, name, role):
        login = name.lower().replace(' ', '.') + '@example.com'
        user = cls.env['res.users'].create({'name': name, 'login': login, 'email': login, 'tz': 'UTC', 'group_ids': [(6, 0, cls.env.ref(f'clickerp_roles.{role}').ids)]})
        cls.env['hr.employee'].create({'name': name, 'user_id': user.id, 'company_id': cls.company.id})
        return user

    @contextmanager
    def clock(self, moment):
        with patch.object(type(self.env['clickerp.work.hours']), '_now', lambda s: moment):
            yield

    def sla(self, record, count=1):
        # Penilaian Insights memang menunggu cron; semua peristiwa lain harus sudah selesai.
        self.assertFalse(self.env['clickerp.domain.event'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id), ('state', '!=', 'done'), ('code', '!=', 'insight.evaluate')]).mapped('last_error'))
        found = self.Instance.search([('res_model', '=', record._name), ('res_id', '=', record.id)])
        self.assertEqual(len(found), count, record._name)
        return found

    def order(self, moment=None, **vals):
        with self.clock(moment or at(1, 8)):
            return self.env['sale.order'].with_user(self.staff).create({'partner_id': self.partner.id, 'user_id': self.staff.id, **vals})

    def approval(self, users, record=None, sequential=False, **vals):
        category = self.env['clickerp.approval.category'].create({
            'name': 'Uji Hook', 'company_id': self.company.id, 'approval_minimum': len(users), 'sequential': sequential, 'allow_delegation': True,
            'approver_ids': [(0, 0, {'user_id': u.id, 'required': True, 'sequence': i}) for i, u in enumerate(users)]})
        # Tautan ke dokumen hanya boleh dibuat sistem; selebihnya permintaan ini milik staf
        return self.env['clickerp.approval.request'].with_user(self.staff).sudo().create({
            'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.staff.id,
            'res_model': record._name if record else False, 'res_id': record.id if record else False}).sudo(False)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestWorkHooks(WorkCase):

    # ------------------------------------------------------------------ dokumen
    def test_01_quotation_with_sequential_approval(self):
        """K3 dengan dokumen sungguhan: staf 7.200 detik, tiap manajer jamnya sendiri."""
        order = self.order()
        request = self.approval([self.boss, self.second], order, sequential=True)
        with self.clock(at(1, 9)):
            request.action_confirm()
        first, second = request.sudo().approver_ids
        with self.clock(at(1, 11)):
            request.with_user(self.boss).action_approve()
        with self.clock(at(1, 13)):
            request.with_user(self.second).action_approve()
        self.assertEqual(request.state, 'approved')
        with self.clock(at(1, 14)):
            order.action_quotation_sent()
        work = self.sla(order)
        self.assertEqual((work.owner_id, work.phase, work.elapsed_seconds, work.approval_seconds, work.active_seconds), (self.staff, 'done', 5 * 3600, 3 * 3600, 7200))
        one, two = self.sla(first), self.sla(second)
        self.assertEqual((one.active_seconds, two.active_seconds), (7200, 3600), 'Penyetuju kedua baru dihitung sejak gilirannya')
        self.assertEqual((one.approver_id, one.parent_id, one.correlation_id), (self.boss, work, work.correlation_id))

    def test_02_delegated_approval(self):
        request = self.approval([self.boss])
        with self.clock(at(1, 8)):
            request.action_confirm()
        with self.clock(at(1, 9)):
            self.env['clickerp.approval.delegate'].with_user(self.boss).create({'request_id': request.id, 'user_id': self.second.id, 'reason': 'Dinas luar'}).action_delegate()
        with self.clock(at(1, 11)):
            request.with_user(self.second).action_approve()
        work = self.sla(request.sudo().approver_ids)
        self.assertEqual((work.owner_id, work.credited_user_id, work.delegated, work.active_seconds), (self.boss, self.second, True, 3 * 3600))
        self.assertEqual({i.user_id: i.active_seconds for i in work.interval_ids if i.kind == 'hold'}, {self.boss: 3600, self.second: 7200})

    def test_03_withdrawn_approval(self):
        request = self.approval([self.boss])
        with self.clock(at(1, 8)):
            request.action_confirm()
        with self.clock(at(1, 9)):
            request.action_cancel()
        self.assertEqual(self.sla(request.sudo().approver_ids).phase, 'cancelled')

    def test_04_inquiry(self):
        with self.clock(at(1, 8)):
            inquiry = self.env['pi.inquiry'].create({'partner_id': self.partner.id, 'owner_id': self.staff.id})
        work = self.sla(inquiry)
        self.assertFalse(work.first_response_at)
        for state, hour, phase in (('analyzing', 9, 'active'), ('sourcing', 10, 'handoff'), ('quoted', 12, 'external'), ('won', 16, 'done')):
            with self.clock(at(1, hour)):
                inquiry._set_state(state)
            self.assertEqual(work.phase, phase)
        self.assertEqual((work.response_seconds, work.active_seconds, work.external_seconds), (3600, 7200, 3 * 3600))

    def test_05_purchase_and_bill(self):
        with self.clock(at(1, 8)):
            order = self.env['purchase.order'].create({'partner_id': self.partner.id, 'user_id': self.staff.id})
        with self.clock(at(1, 9)):
            order.write({'state': 'sent'})
        with self.clock(at(1, 11)):
            order.write({'state': 'purchase'})
        self.assertEqual((self.sla(order).active_seconds, self.sla(order).external_seconds), (3600, 7200))
        for kind, code in (('in_invoice', 'vendor_bill'), ('out_invoice', 'invoice')):
            with self.clock(at(1, 8)):
                move = self.env['account.move'].with_user(self.staff).create({'move_type': kind, 'partner_id': self.partner.id, 'invoice_date': '2027-02-01',
                                                                              'invoice_line_ids': [(0, 0, {'name': 'Jasa', 'quantity': 1, 'price_unit': 1000, 'tax_ids': [(5, 0, 0)]})]})
            with self.clock(at(1, 10)):
                move.action_post()
            work = self.sla(move)
            self.assertEqual((work.process_id.code, work.owner_id, work.phase, work.active_seconds), (code, self.staff, 'done', 7200))
            with self.clock(at(1, 15)):
                move.button_draft()
            self.assertEqual((work.phase, work.reopen_count), ('active', 1))
        entry = self.env['account.move'].create({'move_type': 'entry'})
        self.sla(entry, 0)

    def test_06_ticket(self):
        with self.clock(at(1, 8)):
            ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Mesin uji mati', 'partner_id': self.partner.id, 'user_id': self.staff.id})
        with self.clock(at(1, 9)):
            ticket.first_response_date = at(1, 9)
        with self.clock(at(1, 11)):
            ticket.action_close()
        work = self.sla(ticket)
        self.assertEqual((work.phase, work.response_seconds, work.active_seconds), ('done', 3600, 3 * 3600))

    def test_07_creative_rework(self):
        with self.clock(at(1, 8)):
            request = self.env['pi.creative.request'].sudo().create({'title': 'Poster uji', 'assignee_id': self.staff.id, 'due_date': '2027-02-03'})
        work = self.sla(request)
        self.assertEqual(work.target_seconds, 24 * 3600, 'Mengikuti tenggat dokumen')
        for vals, hour in (({'state': 'in_production'}, 9), ({'state': 'review'}, 10), ({'state': 'revision', 'revision_count': 1}, 12), ({'state': 'review'}, 14), ({'state': 'approved'}, 15)):
            with self.clock(at(1, hour)):
                internal(request).write(vals)
        self.assertEqual((work.phase, work.rework_count, work.rejection_count), ('done', 1, 1))
        self.assertEqual((work.active_seconds, work.approval_seconds), (3 * 3600, 3 * 3600))

    def test_08_activity(self):
        with self.clock(at(1, 8)):
            mine = self.partner.activity_schedule('mail.mail_activity_data_call', user_id=self.staff.id, summary='Telepon', date_deadline=at(2, 0).date())
            order = self.order()
            covered = order.activity_schedule('mail.mail_activity_data_todo', user_id=self.staff.id)
        work = self.sla(mine)
        self.assertEqual((work.owner_id, work.process_id.code), (self.staff, 'activity'))
        self.sla(covered, 0)
        with self.clock(at(1, 10)):
            mine.with_user(self.staff).action_done()
        self.assertEqual((work.phase, work.validation, work.active_seconds), ('done', 'na', 7200))

    def test_09_leave_hides_reason(self):
        user = self.make_user('Pemohon Hook', 'role_accountant')
        user.group_ids |= self.env.ref('hr_holidays.group_hr_holidays_employee')
        employee = user.employee_id
        employee.leave_manager_id = self.boss
        kind = self.env['hr.work.entry.type'].with_user(user).search([('time_off_selectable', '=', True), ('requires_allocation', '=', False)], limit=1).sudo()
        self.assertTrue(kind)
        kind.leave_validation_type = 'manager'
        with self.clock(at(1, 8)):
            leave = self.env['hr.leave'].with_user(user).create({'employee_id': employee.id, 'work_entry_type_id': kind.id, 'request_date_from': '2027-02-15', 'request_date_to': '2027-02-15'})
        work = self.sla(leave)
        self.assertEqual((work.owner_id, work.process_id.code), (self.boss, 'leave'))
        self.assertNotIn(kind.name, work.res_name)
        with self.clock(at(1, 10)):
            leave.with_user(self.boss).action_approve()
        self.assertEqual((work.phase, work.active_seconds, work.owner_id), ('done', 7200, self.boss))

    def test_10_whatsapp_evidence(self):
        with self.clock(at(1, 8)):
            inquiry = self.env['pi.inquiry'].create({'partner_id': self.partner.id, 'owner_id': self.staff.id})
        inbox = self.env['clickerp.wa.inbox'].sudo().search([], limit=1) or self.env['clickerp.wa.inbox'].sudo().create({'name': 'Uji', 'omni_inbox_id': 'uji'})
        log = self.env['clickerp.wa.dispatch.log'].sudo()
        with patch.object(type(log), '_target', lambda s: inquiry):
            message = wa_internal(log).create({'idempotency_key': 'uji-hook', 'res_model': 'pi.inquiry', 'res_id': inquiry.id, 'res_name': 'Uji', 'message_category': 'negotiation', 'sent_by_user_id': self.staff.id,
                                            'sent_via_inbox_id': inbox.id, 'recipient_phone_e164': '+628000000001', 'state': 'queued'})
            with self.clock(at(1, 9)):
                message._apply_status('sent', at(1, 9))
                message._apply_status('delivered', at(1, 9, 5))
            work = self.sla(inquiry)
            self.assertEqual(work.response_seconds, 3600)
            with self.clock(at(1, 10)):
                inquiry._set_state('quoted')
            with self.clock(at(1, 12)):
                message._note_reply(at(1, 12), 'Baik')
        self.assertEqual((work.phase, work.external_seconds), ('active', 7200))
        self.assertEqual(len(work.event_ids.filtered(lambda e: e.kind == 'evidence')), 2)
        self.assertNotIn('Baik', str(work.event_ids.mapped('detail')))

    def test_11_never_breaks_the_document(self):
        """Pengukuran yang gagal tidak menghentikan transaksi bisnis, lalu dicoba lagi."""
        with patch.object(type(self.env['clickerp.sla.lifecycle']), '_apply', side_effect=UserError('Uji gagal')):
            order = self.order()
        self.assertTrue(order.exists())
        events = self.env['clickerp.domain.event'].sudo().search([('res_model', '=', 'sale.order'), ('res_id', '=', order.id), ('code', '=', 'work.source.changed')])
        self.assertEqual(events.state, 'failed')
        with self.clock(at(1, 10)):
            order.action_quotation_sent()
        self.assertEqual(self.sla(order).active_seconds, 7200, 'Peristiwa yang tertunda diterapkan lebih dulu')

    def test_12_untracked_process(self):
        self.env['clickerp.work.process'].search([('code', '=', 'quotation')]).active = False
        self.sla(self.order(), 0)

    def test_13_rollback(self):
        with self.assertRaises(ZeroDivisionError), self.env.cr.savepoint():
            order = self.order()
            1 / 0
        self.assertFalse(self.Instance.search([('res_model', '=', 'sale.order'), ('res_id', '=', order.id)]))

    def test_14_deleted_document(self):
        order = self.order()
        work = self.sla(order)
        order.unlink()
        self.assertEqual(work.phase, 'cancelled')

    def test_15_profile_by_role(self):
        Profile = self.env['clickerp.kpi.profile']
        for role, code in (('role_service', 'cs'), ('role_supply', 'purchasing'), ('role_sales', 'sales'), ('role_accountant', 'finance'), ('role_sales_manager', 'manager'), ('role_production', 'umum')):
            user = self.make_user(f'Profil {role}', role)
            self.assertEqual(Profile._profile_for(user.employee_id, at(1, 8).date()).code, code)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestOmniMetrics(TransactionCase):
    """K8: penghubung sungguhan, jaringan diganti jawaban buatan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.startClassPatcher(patch.dict('os.environ', ENV))
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.user = cls.env['res.users'].create({'name': 'Agen Uji', 'login': 'agen.uji@example.com', 'group_ids': [(6, 0, cls.env.ref('clickerp_roles.role_service').ids)]})
        cls.env['hr.employee'].create({'name': 'Agen Uji', 'user_id': cls.user.id})
        cls.env['clickerp.wa.user.mapping'].sudo().create({'user_id': cls.user.id, 'omni_user_id': 'agen-uji', 'sync_status': 'verified', 'is_active': True})
        cls.Sync, cls.Metric = cls.env['clickerp.omni.sync'].sudo(), cls.env['clickerp.omni.agent.metric'].sudo()
        cls.today = date.today()

    def row(self, **vals):
        return {'date': self.today.isoformat(), 'agent_id': 'agen-uji', 'conversations_handled': 10, 'conversations_resolved': 8, 'first_response_seconds': 90, **vals}

    def sync(self, *rows, status=200, content=None, generated=None, error=None):
        body = content if content is not None else {'data': list(rows), 'meta': {'generated_at': (generated or datetime.now(UTC)).isoformat()}}
        with patch('odoo.addons.clickerp_wa_hub.models.client.requests.request', side_effect=error, return_value=Response(status, body)) as call:
            result = self.Sync._sync()
        self.assertEqual(call.call_args.args[0], 'GET', 'Hanya membaca')
        return result

    def metrics(self):
        return self.Metric.search([('omni_user_id', 'in', ('agen-uji', 'tanpa-pasangan'))])

    def test_01_success_and_duplicates(self):
        self.assertEqual(self.sync(self.row(), self.row()).result, 'ok')
        self.sync(self.row(conversations_handled=20))
        metric = self.metrics()
        self.assertEqual((len(metric), metric.handled, metric.resolved, metric.user_id), (1, 20, 8, self.user), 'Tidak dijumlahkan dua kali')
        self.assertEqual(self.Sync._status()['state'], 'ok')

    def test_02_failures_are_not_zero(self):
        for kw, result in (({'error': requests.Timeout()}, 'failed'), ({'status': 500, 'content': {}}, 'failed'), ({'content': {'data': 'rusak'}}, 'failed'), ({'status': 404, 'content': {}}, 'unavailable')):
            with self.subTest(**kw):
                self.assertEqual(self.sync(**kw).result, result)
        self.assertFalse(self.metrics())
        period = self.env['clickerp.kpi.period'].new({'date_from': self.today - timedelta(days=1), 'date_to': self.today})
        self.assertNotIn(self.user.id, self.Metric._rates(self.env.company, period))
        self.assertIn('belum menyediakan', self.Sync._status()['label'])

    def test_03_partial_and_unmapped(self):
        done = self.sync(self.row(), self.row(agent_id='tanpa-pasangan'), self.row(conversations_resolved=99), self.row(date='2001-01-01'), self.row(conversations_handled='10'), 'rusak')
        self.assertEqual((done.result, done.received, done.stored, done.rejected, done.unmapped), ('partial', 6, 2, 4, 'tanpa-pasangan'))
        self.assertFalse(self.metrics().filtered(lambda m: m.omni_user_id == 'tanpa-pasangan').user_id)

    def test_03b_missing_response_is_not_zero(self):
        self.sync(self.row(first_response_seconds=None), self.row(agent_id='agen-lain'))
        metrics = self.Metric.search([('date', '=', self.today)])
        self.assertFalse(metrics.filtered(lambda m: m.omni_user_id == 'agen-uji').first_response_known)
        self.assertTrue(metrics.filtered(lambda m: m.omni_user_id == 'agen-lain').first_response_known)

    def test_04_stale(self):
        self.assertEqual(self.sync(self.row(), generated=datetime.now(UTC) - timedelta(days=3)).result, 'stale')

    def test_05_not_configured(self):
        with patch.dict('os.environ', {'OMNICRM_API_KEY': ''}), patch('odoo.addons.clickerp_wa_hub.models.client.requests.request') as call:
            self.assertEqual(self.Sync._sync().result, 'unavailable')
        call.assert_not_called()

    def test_06_failure_does_not_stop_scorecards(self):
        period = self.env['clickerp.kpi.period'].create({'name': 'Uji Omni', 'date_from': '2031-02-01', 'date_to': '2031-02-28', 'company_id': self.env.company.id})
        self.sync(error=requests.ConnectionError())
        self.env['clickerp.work.scorecard']._aggregate(period)
        self.assertTrue(period.aggregated_at)
