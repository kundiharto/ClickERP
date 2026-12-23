from datetime import timedelta

from psycopg2 import errors

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import PerformanceCase, at


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestLifecycle(PerformanceCase):

    def approver(self, parent, user, start, end):
        record = self.document()
        self.step(record, 'active', start, user, process='approval', parent=[parent.res_model, parent.res_id])
        return self.step(record, 'done', end, user, process='approval') if end else self.Instance.search([('res_id', '=', record.id), ('res_model', '=', 'res.partner')])

    def wait(self, instance, source, opened, moment):
        type(self).counter += 1
        event = self.env['clickerp.domain.event']._emit('work.source.wait', self.env[instance.res_model].browse(instance.res_id),
                                                        {'at': moment.isoformat(), 'open': opened, 'kind': 'approval', 'source': source}, key=f'uji:wait:{self.counter}')
        event._process()
        self.assertEqual(event.state, 'done', event.last_error)

    def test_01_sequential_approval(self):
        """K3: staf 2 jam, manajer 2 jam, dari rangkaian 4 jam."""
        record = self.document()
        self.step(record, 'active', at(1, 8))
        staff = self.step(record, 'approval', at(1, 9))
        manager = self.approver(staff, self.boss, at(1, 9), at(1, 11))
        self.step(record, 'active', at(1, 11))
        staff = self.step(record, 'done', at(1, 12))
        self.assertEqual((staff.active_seconds, manager.active_seconds), (7200, 7200))
        self.assertEqual((staff.elapsed_seconds, staff.approval_seconds, staff.external_seconds), (14400, 7200, 0))
        self.assertEqual((manager.parent_id, manager.approver_id), (staff, self.boss))

    def test_02_parallel_approval(self):
        """Dua penyetuju berjalan bersamaan: jam masing-masing sendiri, induk menunggu gabungannya sekali."""
        record = self.document()
        staff = self.step(record, 'active', at(1, 8))
        first, second = self.approver(staff, self.boss, at(1, 9), at(1, 10)), self.approver(staff, self.director, at(1, 9), at(1, 11))
        for source, opened, moment in (('a:1', True, at(1, 9)), ('a:2', True, at(1, 9)), ('a:1', False, at(1, 10))):
            self.wait(staff, source, opened, moment)
        self.assertEqual(staff.phase, 'approval', 'Masih ada satu penyetuju')
        self.wait(staff, 'a:2', False, at(1, 11))
        self.assertEqual(staff.phase, 'active')
        staff = self.step(record, 'done', at(1, 12))
        self.assertEqual((first.active_seconds, second.active_seconds), (3600, 7200))
        self.assertEqual((staff.active_seconds, staff.approval_seconds), (7200, 7200))

    def test_03_overlapping_reasons(self):
        """K2: menunggu pelanggan dan persetujuan bersamaan dikurangkan sekali, tetapi tetap dilaporkan terpisah."""
        record = self.document()
        staff = self.step(record, 'active', at(1, 8))
        self.step(record, 'external', at(1, 9))
        self.wait(staff, 'a:1', True, at(1, 10))
        self.step(record, 'active', at(1, 11))
        self.wait(staff, 'a:1', False, at(1, 14))
        staff = self.step(record, 'done', at(1, 15))
        self.assertEqual((staff.external_seconds, staff.approval_seconds, staff.waiting_seconds), (7200, 3 * 3600, 4 * 3600))
        self.assertEqual(staff.active_seconds, 2 * 3600)

    def test_04_pause_outside_hours(self):
        record = self.document()
        self.step(record, 'active', at(1, 16))
        self.step(record, 'external', at(1, 18))
        self.step(record, 'active', at(2, 7))
        done = self.step(record, 'done', at(2, 9))
        self.assertEqual((done.active_seconds, done.external_seconds), (7200, 0))

    def test_05_reopen_inside_and_outside_window(self):
        record = self.document()
        self.step(record, 'active', at(1, 8))
        self.step(record, 'done', at(1, 9))
        same = self.step(record, 'active', at(2, 8))
        self.assertEqual((same.cycle, same.reopen_count, same.phase), (1, 1, 'active'))
        done = self.step(record, 'done', at(2, 9))
        self.assertEqual(done.active_seconds, 7200, 'Jeda selama sudah selesai tidak dihitung')
        new = self.step(record, 'active', at(15, 8))
        self.assertEqual((new.cycle, new.reopen_count), (2, 0))
        self.assertEqual(done.phase, 'done')
        self.assertEqual(new.correlation_id, done.correlation_id)

    def test_06_reopen_policy_ignore(self):
        policy = self.env['clickerp.sla.policy'].search([('process_id', '=', self.process.id), ('department_id', '=', False)], limit=1)
        internal(policy.current_version_id).write({'reopen_late_action': 'ignore'})
        done = self.finished(1)
        record = self.env['res.partner'].browse(done.res_id)
        self.assertEqual(self.step(record, 'active', at(15, 8)), done)
        self.assertEqual(done.phase, 'done')

    def test_07_reassignment_splits_credit(self):
        record = self.document()
        self.step(record, 'active', at(1, 8))
        instance = self.step(record, 'active', at(1, 11), self.mate)
        self.step(record, 'done', at(1, 12), self.mate)
        holds = {i.user_id: i.active_seconds for i in instance.interval_ids}
        self.assertEqual(holds, {self.staff: 3 * 3600, self.mate: 3600}, 'Kredit tidak jatuh seluruhnya ke orang terakhir')
        event = instance.event_ids.filtered(lambda e: e.kind == 'reassign')
        self.assertEqual((event.data['before'], event.data['after']), (self.staff.id, self.mate.id))
        period = self.period()
        self.aggregate(period)
        effort = instance.effort_seconds
        self.assertEqual((self.card(period).output_seconds, self.card(period, self.mate_employee).output_seconds), (round(effort * .75), round(effort * .25)))

    def test_08_delegation_keeps_owner(self):
        instance = self.step(self.document(), 'active', at(1, 8))
        self.lifecycle.delegate(internal(instance), self.mate.id, at(1, 10), 'uji:delegasi', self.boss.id, 'Cuti')
        self.assertEqual((instance.owner_id, instance.credited_user_id, instance.delegated), (self.staff, self.mate, True))

    def test_09_wizard_needs_authority_and_reason(self):
        instance = self.step(self.document(), 'active', at(1, 8))
        vals = {'instance_id': instance.id, 'mode': 'delegate', 'user_id': self.mate.id, 'reason': 'Beban penuh'}
        with self.assertRaises(AccessError):
            self.env['clickerp.work.reassign'].with_user(self.staff).create(vals).action_apply()
        self.env['clickerp.work.reassign'].with_user(self.boss).create(vals).action_apply()
        self.assertEqual(instance.credited_user_id, self.mate)

    def test_10_duplicate_event(self):
        record = self.document()
        payload = {'at': at(1, 8).isoformat(), 'before': None, 'after': {'process': 'quotation', 'stage': 'draft', 'phase': 'active', 'owner': self.staff.id, 'company': self.company.id, 'name': 'X'}}
        Event = self.env['clickerp.domain.event']
        for _i in range(3):
            Event._emit('work.source.changed', record, payload, key='uji:sama')._process()
        self.assertEqual(self.Instance.search_count([('res_model', '=', 'res.partner'), ('res_id', '=', record.id)]), 1)
        for _i in range(2):
            self.step(record, 'done', at(1, 9), key='uji:selesai')
        instance = self.Instance.search([('res_model', '=', 'res.partner'), ('res_id', '=', record.id)])
        self.assertEqual(instance.event_ids.filtered(lambda e: e.kind == 'complete').mapped('idempotency_key'), ['uji:selesai:complete'])

    def test_11_rollback_leaves_nothing(self):
        record, Event = self.document(), self.env['clickerp.domain.event']
        with self.assertRaises(ZeroDivisionError), self.env.cr.savepoint():
            Event._emit('work.source.changed', record, {'at': at(1, 8).isoformat(), 'before': None, 'after': {'process': 'quotation', 'phase': 'active', 'stage': 'x', 'owner': self.staff.id, 'company': self.company.id}},
                        key='uji:batal')._process()
            1 / 0
        self.assertFalse(Event.sudo().search([('idempotency_key', '=', 'uji:batal')]))
        self.assertFalse(self.Instance.search([('res_model', '=', 'res.partner'), ('res_id', '=', record.id)]))

    def test_12_ledger_is_append_only(self):
        event = self.finished().event_ids[:1]
        with self.assertRaises(UserError):
            event.sudo().unlink()
        for query in ('DELETE FROM clickerp_sla_event WHERE id = %s', "UPDATE clickerp_sla_event SET detail = 'x' WHERE id = %s"):
            with self.assertRaises(errors.CheckViolation), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                self.env.cr.execute(query, [event.id])

    def test_13_warning_and_escalation_once(self):
        instance = self.step(self.document(), 'active', at(1, 8))
        with self.clock(at(2, 14, 30)):     # 13,5 dari 16 jam
            self.lifecycle._cron_monitor()
            self.lifecycle._cron_monitor()
        self.assertTrue(instance.warned_at)
        self.assertFalse(instance.escalated_at)
        self.assertEqual(instance.activity_ids.user_id, self.staff)
        with self.clock(at(3, 9)):
            self.lifecycle._cron_monitor()
            self.lifecycle._cron_monitor()
        self.assertTrue(instance.breached)
        self.assertEqual(instance.event_ids.filtered(lambda e: e.kind == 'escalate').data['to'], self.boss.id)
        self.assertEqual(len(instance.activity_ids), 2)
        self.assertEqual(instance.credited_user_id, self.staff, 'Tidak pernah dialihkan diam-diam')
        self.step(self.env['res.partner'].browse(instance.res_id), 'done', at(3, 10))
        self.assertFalse(instance.activity_ids)

    def test_14_stalled_pause(self):
        record = self.document()
        self.step(record, 'active', at(1, 8))
        instance = self.step(record, 'external', at(1, 9))
        with self.clock(at(5, 16)):
            self.lifecycle._cron_monitor()
        self.assertFalse(instance.stalled_at)
        with self.clock(at(8, 12)):
            self.lifecycle._cron_monitor()
            self.lifecycle._cron_monitor()
        self.assertTrue(instance.stalled_at)
        self.assertEqual(len(instance.event_ids.filtered(lambda e: e.kind == 'stalled')), 1)
        self.assertEqual(instance.phase, 'external', 'Bawaan: hanya diberi tahu')

    def test_15_stalled_pause_can_resume(self):
        policy = self.env['clickerp.sla.policy'].search([('process_id', '=', self.process.id), ('department_id', '=', False)], limit=1)
        internal(policy.current_version_id).write({'stalled_action': 'resume'})
        record = self.document()
        self.step(record, 'active', at(1, 8))
        instance = self.step(record, 'external', at(1, 9))
        with self.clock(at(8, 12)):
            self.lifecycle._cron_monitor()
        self.assertEqual((instance.phase, instance.external_seconds), ('active', 40 * 3600))
        self.assertEqual(instance.active_seconds, 4 * 3600, 'Kelebihan jedanya kembali menjadi waktu aktif')

    def test_16_instance_is_read_only(self):
        instance = self.finished()
        for user in (self.staff, self.boss, self.director):
            with self.assertRaises(AccessError):
                instance.with_user(user).write({'active_seconds': 1})
        with self.assertRaises((UserError, AccessError)):
            instance.with_user(self.director).unlink()

    def test_17_recalculate_is_stable(self):
        instance = self.finished(hours=3)
        before = instance.read()[0]
        self.lifecycle.recalculate(instance, instance.done_at + timedelta(days=9))
        self.assertEqual({k: v for k, v in instance.read()[0].items() if not k.startswith(('calculated', 'write'))}, {k: v for k, v in before.items() if not k.startswith(('calculated', 'write'))})
