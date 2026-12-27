from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_helpdesk import T, Common


@tagged('post_install', '-at_install', 'clickerp_helpdesk')
class TestSlaHours(Common):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.stage_cancel = cls.env.ref('clickerp_helpdesk.stage_cancel')
        cls.team.stage_ids |= cls.stage_cancel
        cls.sla = cls.env['clickerp.helpdesk.sla'].create({'name': 'Selesai 8 jam', 'team_id': cls.team.id, 'stage_id': cls.stage_done.id, 'time_hours': 8})

    def aged(self, hours, deadline_passed=True, **kw):
        """Tiket yang dibuat beberapa jam lalu; tenggatnya sudah atau belum lewat."""
        ticket, now = self._ticket(**kw), fields.Datetime.now()
        self.env.cr.execute('UPDATE clickerp_helpdesk_ticket SET create_date = %s WHERE id = %s', [now - timedelta(hours=hours), ticket.id])
        ticket.invalidate_recordset(['create_date'])
        ticket.sla_ids.deadline = now + timedelta(hours=-1 if deadline_passed else 1)
        return ticket

    def test_late_ticket_keeps_its_hours(self):
        ticket = self.aged(30)
        self.env[T]._cron_sla()
        self.assertEqual((ticket.sla_ids.status, bool(ticket.sla_ids.reached_on)), ('failed', False))
        ticket.with_user(self.a1).action_close()
        self.assertEqual(ticket.sla_ids.status, 'failed')
        self.assertAlmostEqual(ticket.sla_ids.hours_to_reach, 30, delta=0.1)

    def test_on_time_ticket(self):
        ticket = self.aged(5, deadline_passed=False)
        ticket.with_user(self.a1).action_close()
        self.assertEqual(ticket.sla_ids.status, 'success')
        self.assertAlmostEqual(ticket.sla_ids.hours_to_reach, 5, delta=0.1)

    def test_reopened_keeps_first_result(self):
        ticket = self.aged(30)
        self.env[T]._cron_sla()
        ticket.stage_id = self.stage_done
        first = ticket.sla_ids.reached_on
        ticket.stage_id = self.stage_prog
        ticket.sla_ids.flush_recordset()
        self.env.cr.execute("UPDATE clickerp_helpdesk_ticket_sla SET reached_on = %s WHERE id = %s", [first - timedelta(hours=3), ticket.sla_ids.id])
        ticket.sla_ids.invalidate_recordset()
        ticket.stage_id = self.stage_done
        self.assertEqual(ticket.sla_ids.reached_on, first - timedelta(hours=3), 'ditutup lagi tidak menggeser waktu yang pertama')

    def test_cancelled_is_not_success(self):
        ticket = self.aged(5, deadline_passed=False)
        ticket.stage_id = self.stage_cancel
        self.assertEqual((ticket.sla_ids.status, ticket.sla_ids.reached_on, ticket.sla_failed), ('cancelled', False, False))
        ticket.stage_id = self.stage_prog
        self.assertEqual(ticket.sla_ids.status, 'ongoing', 'dibuka lagi, targetnya berjalan lagi')

    def test_cancelled_late_stays_failed(self):
        ticket = self.aged(30)
        self.env[T]._cron_sla()
        ticket.stage_id = self.stage_cancel
        self.assertEqual((ticket.sla_ids.status, ticket.sla_ids.reached_on), ('failed', False))

    def test_priority_change_keeps_failed(self):
        self.sla.priority = '2'
        ticket = self.aged(30, priority='2')
        self.env[T]._cron_sla()
        ticket.with_user(self.a1).priority = '0'
        self.assertEqual(ticket.sla_ids.status, 'failed', 'target yang sudah terlewat tidak bisa dihapus dengan menurunkan prioritas')

    def test_agent_cannot_edit_result(self):
        line = self.aged(30).sla_ids
        for vals in ({'status': 'success'}, {'deadline': fields.Datetime.now() + timedelta(days=9)}, {'reached_on': fields.Datetime.now()}):
            with self.assertRaises(AccessError):
                line.with_user(self.a1).write(vals)
        with self.assertRaises(AccessError):
            line.with_user(self.a1).unlink()

    def test_average_skips_unreached(self):
        done = self.aged(30)
        self.aged(50)
        self.env[T]._cron_sla()
        done.stage_id = self.stage_done
        [[hours, count]] = self.env['clickerp.helpdesk.ticket.sla']._read_group([('sla_id', '=', self.sla.id)], [], ['hours_to_reach:avg', '__count'])
        self.assertEqual(count, 2)
        self.assertAlmostEqual(hours, 30, delta=0.1)

    def test_backfill(self):
        late, cancelled = self.aged(30), self.aged(5, deadline_passed=False)
        self.env[T]._cron_sla()
        late.stage_id, cancelled.stage_id = self.stage_done, self.stage_cancel
        (late | cancelled).sla_ids.flush_recordset()
        late.sla_ids.reached_on = False
        cancelled.sla_ids.write({'status': 'success', 'reached_on': cancelled.close_date})
        self.env['clickerp.helpdesk.ticket.sla']._fill_history()
        self.assertEqual((late.sla_ids.status, late.sla_ids.reached_on), ('failed', late.close_date))
        self.assertAlmostEqual(late.sla_ids.hours_to_reach, 30, delta=0.1)
        self.assertEqual((cancelled.sla_ids.status, cancelled.sla_ids.reached_on), ('cancelled', False))
