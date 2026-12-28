import json

import psycopg2

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import MoneyCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestEvent(MoneyCommon):

    def _tamper(self, query, *args):
        """Yang bisa dilakukan pemilik database: mematikan pemicunya dulu."""
        self.env.flush_all()
        self.env.cr.execute('ALTER TABLE clickerp_money_event DISABLE TRIGGER USER')
        self.env.cr.execute(query, args)
        self.env.cr.execute('ALTER TABLE clickerp_money_event ENABLE TRIGGER USER')
        self.env.invalidate_all()

    def test_every_decision_is_recorded_in_order(self):
        case = self._case(self._in(500000, 'TANPA NAMA'))
        case.action_investigate()
        self._owner(case, self.andal)
        events = self.Event.search([('res_model', '=', case._name), ('res_id', '=', case.id)], order='sequence')
        self.assertEqual(events.mapped('action'), ['case_opened', 'investigating', 'owner_confirmed'])
        self.assertEqual(events.user_id, self.staff)
        self.assertEqual(json.loads(events[-1].payload)['details']['note'], 'FT-001')
        self.assertEqual(events[1].previous_hash, events[0].hash)
        self.assertEqual(self.Event._verify(self.company), '')

    def test_nobody_edits_or_deletes(self):
        event = self._case(self._in(1000, 'A')) and self.Event.search([], limit=1)
        for record in (event, event.sudo(), event.with_user(self.manager)):
            for call in (lambda r=record: r.write({'summary': 'x'}), record.unlink):
                with self.assertRaises((UserError, AccessError)):
                    call()
        with self.assertRaises(AccessError):
            self.Event.with_user(self.manager).create({'company_id': self.company.id, 'sequence': 1, 'happened_at': '2033-01-01', 'user_id': self.manager.id, 'action': 'setup', 'payload': '{}', 'hash': 'x'})

    def test_database_refuses_direct_changes(self):
        self._case(self._in(1000, 'A'))
        self.env.flush_all()
        for query in ("UPDATE clickerp_money_event SET summary = 'x'", 'DELETE FROM clickerp_money_event', 'TRUNCATE clickerp_money_event'):
            with mute_logger('odoo.db', 'odoo.sql_db'), self.assertRaises(psycopg2.errors.CheckViolation), self.cr.savepoint():
                self.cr.execute(query)

    def test_tampering_is_found(self):
        for label in 'ABC':
            self._case(self._in(1000, label))
        first, *_rest, last = self.Event.search([('company_id', '=', self.company.id)], order='sequence')
        with self.subTest('uraian diganti'), self.cr.savepoint() as savepoint:
            self._tamper("UPDATE clickerp_money_event SET summary = 'lain' WHERE id = %s", first.id)
            self.assertIn('berubah', self.Event._verify(self.company))
            savepoint.rollback()
        self.env.invalidate_all()
        with self.subTest('yang terakhir dihapus'), self.cr.savepoint() as savepoint:
            self._tamper('DELETE FROM clickerp_money_event WHERE id = %s', last.id)
            self.assertIn('Catatan terakhir hilang', self.Event._verify(self.company))
            savepoint.rollback()
        self.env.invalidate_all()
        self._tamper('DELETE FROM clickerp_money_event WHERE id = %s', first.id)
        self.assertIn('hilang', self.Event._verify(self.company))
        self.assertEqual(self.Event.with_user(self.manager).action_verify()['params']['type'], 'danger')

    def test_nightly_check(self):
        self._case(self._in(1000, 'A'))
        self.Event._cron_verify()
        mails = self.env['mail.mail'].sudo().search_count([('email_to', '=', 'arsip@example.com')])
        self.company.money_anchor_email = 'arsip@example.com'
        self.Event._cron_verify()
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'arsip@example.com')]), mails + 1)

    def test_deleted_line_leaves_a_trace(self):
        line = self._in(765000, 'DIHAPUS').with_user(self.staff)
        line.unlink()
        event = self.Event.search([('action', '=', 'line_deleted')], limit=1)
        self.assertIn('DIHAPUS', event.summary)
        busy = self._in(765000, 'DISELIDIKI')
        self._case(busy).action_investigate()
        with self.assertRaisesRegex(UserError, 'sedang diselidiki'):
            busy.with_user(self.staff).clickerp_delete()
        self.assertEqual(self.Event._verify(self.company), '')

    def test_assignment_is_recorded(self):
        case = self._case(self._in(1000, 'A'))
        case.user_id = self.other
        event = self.Event.search([('res_id', '=', case.id), ('res_model', '=', case._name)], limit=1)
        self.assertEqual((event.action, json.loads(event.payload)['details']['after']['user_id']), ('assigned', self.other.id))
