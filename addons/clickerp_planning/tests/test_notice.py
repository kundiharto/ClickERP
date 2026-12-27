from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_planning import PlanningCommon, S


@tagged('post_install', '-at_install', 'clickerp_planning')
class TestPlanningNotice(PlanningCommon):
    """Shift yang berubah setelah terbit hanya dikabarkan ke orang yang terdampak; bentrok cuti terlihat sebelum terbit."""

    def _published(self, emp, **kw):
        slot = self._slot(emp, **kw)
        slot.action_publish()
        return slot

    def _mails(self, subject='berubah'):
        return self.env['mail.mail'].sudo().search([('subject', 'ilike', subject)])

    def _leave(self, employee, day):
        kind = self.env['hr.work.entry.type'].create({'name': 'Cuti Uji', 'code': 'UJICUTI', 'requires_allocation': False})
        leave = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create({
            'name': 'Cuti', 'employee_id': employee.id, 'work_entry_type_id': kind.id, 'request_date_from': day, 'request_date_to': day})
        self.env.cr.execute("UPDATE hr_leave SET state = 'validate' WHERE id = %s", (leave.id,))
        leave.invalidate_recordset(['state'])
        return leave

    def test_change_is_told_only_to_the_person(self):
        mine, other = self._published(self.e1), self._published(self.e2)
        self.assertFalse((mine | other).filtered('needs_notice'), 'baru terbit bukan perubahan')
        before = self._mails()
        mine.with_user(self.mgr).write({'end_datetime': mine.end_datetime + timedelta(hours=1)})
        self.assertEqual((mine.needs_notice, other.needs_notice, mine.notice_text), (True, False, 'Karyawan Satu'))
        grid = self.env[S].with_user(self.mgr).planning_grid(fields.Datetime.to_string(self.future), 7)
        self.assertGreaterEqual(grid['untold'], 1)
        self.assertEqual({s['id']: s['untold'] for r in grid['rows'] for s in r['slots'] if s['id'] in (mine.id, other.id)}, {mine.id: 'Karyawan Satu', other.id: False})
        mine.with_user(self.mgr).action_send_changes()
        sent = self._mails() - before
        self.assertEqual(sent.mapped('email_to'), ['e1@example.com'])
        self.assertIn('sebelumnya', sent.body_html)
        self.assertFalse(mine.needs_notice)
        with self.assertRaises(UserError):
            mine.with_user(self.mgr).action_send_changes()

    def test_change_undone_needs_no_notice(self):
        slot = self._published(self.e1)
        end = slot.end_datetime
        slot.end_datetime = end + timedelta(hours=1)
        slot.end_datetime = end
        self.assertFalse(slot.needs_notice)

    def test_replaced_person_and_successor_are_both_told(self):
        slot = self._published(self.e1)
        before = self._mails()
        slot.resource_id = self.e2.resource_id
        slot.action_send_changes()
        sent = self._mails() - before
        self.assertEqual(sorted(sent.mapped('email_to')), ['e1@example.com', 'e2@example.com'])
        self.assertIn('tidak lagi bertugas', sent.filtered(lambda m: m.email_to == 'e1@example.com').body_html)
        self.assertIn('shift baru', sent.filtered(lambda m: m.email_to == 'e2@example.com').body_html)

    def test_draft_detour_still_counts_as_change(self):
        slot = self._published(self.e1)
        slot.action_unpublish()
        slot.start_datetime += timedelta(hours=1)
        self.assertFalse(slot.needs_notice, 'draf belum perlu dikabarkan')
        slot.action_publish()
        self.assertTrue(slot.needs_notice)

    def test_person_without_email_stays_marked(self):
        slot = self._published(self.e4)
        slot.end_datetime += timedelta(hours=1)
        with self.assertRaisesRegex(UserError, 'Tanpa Email'):
            slot.action_send_changes()
        self.assertTrue(slot.needs_notice)
        other = self._published(self.e1)
        other.end_datetime += timedelta(hours=1)
        result = (slot | other).action_send_changes()
        self.assertIn('Tanpa Email', result['params']['message'])
        self.assertEqual((slot.needs_notice, other.needs_notice), (True, False))

    def test_own_or_past_changes_need_no_notice(self):
        opened = self._published(None)
        opened.with_user(self.u1).action_take_open()
        self.assertEqual((opened.employee_id, opened.needs_notice), (self.e1, False))
        past = self._published(self.e2, start=fields.Datetime.now() - timedelta(days=3))
        past.end_datetime -= timedelta(hours=1)
        self.assertFalse(past.needs_notice)

    def test_conflict_with_leave_is_named_before_publishing(self):
        if 'hr.leave' not in self.env:
            self.skipTest('hr_holidays tidak terpasang')
        day = fields.Date.to_date(self.future)
        self._leave(self.e1, day)       # cutinya lebih dulu; cuti yang disetujui belakangan sudah membuka shiftnya sendiri
        clash, fine = self._slot(self.e1), self._slot(self.e2)
        self.assertTrue(clash.leave_conflict)
        wizard = self.env['clickerp.planning.send.wizard'].with_user(self.mgr).create({'date_from': day, 'date_to': day})
        self.assertIn('Karyawan Satu', wizard.conflict_text)
        self.assertNotIn('Karyawan Dua', wizard.conflict_text)
        wizard.open_conflicts = False
        wizard.action_publish()
        self.assertEqual(clash.employee_id, self.e1, 'pilihannya dihormati')
        wizard.open_conflicts = True
        result = wizard.action_publish()
        self.assertEqual((clash.is_open, clash.state, fine.employee_id), (True, 'published', self.e2))
        self.assertIn('shift terbuka', result['params']['message'])

    def test_recurrence_reports_skipped_dates(self):
        self._slot(self.e1, start=self.future + timedelta(days=7))
        slot = self.env[S].create({
            'resource_id': self.e1.resource_id.id, 'role_id': self.role.id, 'start_datetime': self.future, 'end_datetime': self.future + timedelta(hours=8),
            'repeat': True, 'repeat_unit': 'week', 'repeat_until': fields.Date.to_date(self.future) + timedelta(days=15)})
        self.assertIn('1 tanggal dilewati', slot.repeat_note)
        self.assertIn(str((self.future + timedelta(days=7)).day), slot.repeat_note)
        clean = self.env[S].create({
            'resource_id': self.e2.resource_id.id, 'start_datetime': self.future, 'end_datetime': self.future + timedelta(hours=8),
            'repeat': True, 'repeat_unit': 'week', 'repeat_until': fields.Date.to_date(self.future) + timedelta(days=15)})
        self.assertFalse(clean.repeat_note)

    def test_views_open_for_manager(self):
        for model, views in ((S, ['form', 'list', 'search']), ('clickerp.planning.send.wizard', ['form'])):
            self.env[model].with_user(self.mgr).get_views([(False, v) for v in views])
