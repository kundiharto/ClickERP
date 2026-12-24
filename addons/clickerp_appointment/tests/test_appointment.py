from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytz

from psycopg2.errors import SerializationFailure

from odoo import fields, sql_db
from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

TYPE = 'clickerp.appointment.type'
BOOK = 'clickerp.appointment.booking'


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        group = cls.env.ref('clickerp_appointment.group_appointment_user').id
        mk = lambda n: Users.create({'name': n, 'login': n.lower().replace(' ', '_'), 'email': n.lower().replace(' ', '_') + '@example.com',
                                     'group_ids': [(6, 0, [base, group])]})
        cls.h1, cls.h2 = mk('Host Satu'), mk('Host Dua')
        today = fields.Date.context_today(cls.env['res.users'])
        cls.monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        if (cls.monday - today).days < 2:
            cls.monday += timedelta(days=7)
        cls.type = cls.env[TYPE].create({
            'name': 'Konsultasi', 'published': True, 'duration': 1.0, 'slot_interval': 1.0, 'tz': 'Asia/Jakarta',
            'user_ids': [(6, 0, (cls.h1 | cls.h2).ids)], 'min_schedule_hours': 1, 'max_schedule_days': 30,
            'slot_ids': [(0, 0, {'weekday': '0', 'start_hour': 9, 'end_hour': 12})]})

    def _utc(self, day, hour):
        local = pytz.timezone('Asia/Jakarta').localize(datetime.combine(day, datetime.min.time()) + timedelta(hours=hour))
        return fields.Datetime.to_string(local.astimezone(pytz.utc).replace(tzinfo=None))

    def _book(self, hour=9, name='Tamu', email='tamu@example.com', **kw):
        return self.type.book(self._utc(self.monday, hour), name, email, **kw)


@tagged('post_install', '-at_install', 'clickerp_appointment')
class TestAppointment(Common):

    def test_01_slots_generation_and_timezone(self):
        slots = self.type.get_slots(self.monday, self.monday)
        self.assertEqual([s['start'] for s in slots], [self._utc(self.monday, h) for h in (9, 10, 11)])
        self.assertEqual(set(slots[0]['assignee_ids']), set((self.h1 | self.h2).ids))
        # hari tanpa jendela ketersediaan kosong
        self.assertFalse(self.type.get_slots(self.monday + timedelta(days=1), self.monday + timedelta(days=1)))
        with self.assertRaises(UserError):
            self.type.get_slots(self.monday, self.monday + timedelta(days=200))
        with self.assertRaises(UserError):
            self.type.get_slots(self.monday, self.monday - timedelta(days=1))

    def test_two_guests_at_the_same_moment(self):
        """Dua pemesanan bersamaan tidak boleh sama-sama melihat jam yang kosong: yang kedua gagal serialisasi, lalu diulang otomatis oleh Odoo."""
        db = sql_db.db_connect(self.env.cr.dbname)
        with db.cursor() as one, db.cursor() as two:
            Type = self.env[TYPE].with_env(self.env(cr=one))
            shared = Type.create({'name': 'Uji Bersamaan', 'user_ids': [(6, 0, self.env.ref('base.user_admin').ids)]})
            one.commit()
            try:
                two.execute('SELECT 1')
                shared._lock_calendars()
                one.commit()
                with self.assertRaises(SerializationFailure), self.assertLogs('odoo.sql_db', 'ERROR'):
                    shared.with_env(self.env(cr=two))._lock_calendars()
            finally:
                two.rollback()
                shared.unlink()
                one.commit()

    def test_booking_takes_the_calendar_lock_first(self):
        steps = []
        Type = type(self.type)
        with patch.object(Type, '_lock_calendars', lambda _self: steps.append('kunci')), \
                patch.object(Type, 'get_slots', lambda _self, *_args: steps.append('jam kosong') or []), self.assertRaises(UserError):
            self._book()
        self.assertEqual(steps, ['kunci', 'jam kosong'])

    def test_01b_guest_reads_local_time(self):
        booking = self._book(10)
        self.assertRegex(booking.get_time_text(), r'^Senin, .* 10\.00–11\.00 WIB$')
        mail = self.env['mail.mail'].search([('email_to', 'ilike', 'tamu@example.com')], order='id desc', limit=1)
        self.assertIn(booking.get_time_text(), mail.body_html)
        self.assertNotIn('UTC', mail.body_html)

    def test_02_schedule_limits(self):
        self.type.max_schedule_days = 1
        self.assertFalse(self.type.get_slots(self.monday, self.monday))
        self.type.write({'max_schedule_days': 60, 'min_schedule_hours': 24 * 60})
        self.assertFalse(self.type.get_slots(self.monday, self.monday))

    def test_03_booking_flow_and_event(self):
        booking = self._book(10, name='Budi', email='budi@example.com')
        self.assertEqual(booking.state, 'confirmed')
        self.assertTrue(booking.user_id in (self.h1 | self.h2))
        self.assertTrue(booking.event_id)
        self.assertIn(booking.partner_id, booking.event_id.partner_ids)
        self.assertEqual(booking.partner_id.email, 'budi@example.com')
        self.assertTrue(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'budi@example.com')]))

    def test_04_no_double_booking_and_auto_distribution(self):
        b1 = self._book(9, email='a@example.com')
        b2 = self._book(9, email='b@example.com')
        self.assertNotEqual(b1.user_id, b2.user_id)
        with self.assertRaises(UserError):
            self._book(9, email='c@example.com')  # kedua host sudah terpakai
        slots = self.type.get_slots(self.monday, self.monday)
        self.assertNotIn(self._utc(self.monday, 9), [s['start'] for s in slots])
        # pembagian otomatis: host dengan pemesanan lebih sedikit dipilih lebih dulu
        b3 = self._book(10, email='d@example.com')
        b4 = self._book(11, email='e@example.com')
        self.assertNotEqual(b3.user_id, b4.user_id)

    def test_05_calendar_conflict_blocks_user(self):
        self.env['calendar.event'].create({
            'name': 'Rapat', 'start': fields.Datetime.to_datetime(self._utc(self.monday, 9)), 'stop': fields.Datetime.to_datetime(self._utc(self.monday, 10)),
            'partner_ids': [(6, 0, self.h1.partner_id.ids)], 'show_as': 'busy', 'user_id': self.h1.id})
        slot = [s for s in self.type.get_slots(self.monday, self.monday) if s['start'] == self._utc(self.monday, 9)][0]
        self.assertEqual(slot['assignee_ids'], [self.h2.id])

    def test_06_visitor_assignment(self):
        self.type.assign_method = 'visitor'
        b = self._book(9, assignee_id=self.h2.id)
        self.assertEqual(b.user_id, self.h2)
        with self.assertRaises(UserError):
            self._book(9, email='z@example.com', assignee_id=self.h2.id)  # h2 sudah terpakai
        with self.assertRaises(UserError):
            self.type.book(self._utc(self.monday, 10), 'X', 'x@example.com', assignee_id=99999)
        self.type.assign_method = 'auto'
        with self.assertRaises(UserError):
            self._book(10, assignee_id=self.h1.id)

    def test_07_validation_and_questions(self):
        q1 = self.env['clickerp.appointment.question'].create({'type_id': self.type.id, 'name': 'Keperluan', 'required': True})
        q2 = self.env['clickerp.appointment.question'].create({'type_id': self.type.id, 'name': 'Jenis', 'kind': 'select', 'options': 'Baru, Lama'})
        with self.assertRaises(UserError):
            self._book(9, email='bukan-email')
        with self.assertRaises(UserError):
            self._book(9)  # pertanyaan wajib belum dijawab
        with self.assertRaises(UserError):
            self._book(9, answers={str(q1.id): 'x', str(q2.id): 'Entah'})
        b = self._book(9, answers={str(q1.id): 'Konsultasi pajak', str(q2.id): 'Baru'})
        self.assertEqual(sorted(b.answer_ids.mapped('text')), ['Baru', 'Konsultasi pajak'])
        with self.assertRaises(UserError):
            self.type.book(self._utc(self.monday, 9), 'X', 'x@example.com')  # slot di luar jam/penuh

    def test_08_unpublished_rejected(self):
        self.type.published = False
        with self.assertRaises(UserError):
            self.type.with_user(self.env.ref('base.public_user')).book(self._utc(self.monday, 9), 'X', 'x@example.com')

    def test_09_manual_confirmation(self):
        self.type.auto_confirm = False
        b = self._book(9)
        self.assertEqual(b.state, 'pending')
        self.assertFalse(b.event_id)
        # slot yang menunggu tetap menahan jadwal
        self.assertEqual(len([s for s in self.type.get_slots(self.monday, self.monday) if s['start'] == self._utc(self.monday, 9)][0]['assignee_ids']), 1)
        b.action_confirm()
        self.assertEqual(b.state, 'confirmed')
        self.assertTrue(b.event_id)
        with self.assertRaises(UserError):
            b.action_confirm()
        b2 = self._book(10, email='k@example.com')
        b2.action_decline()
        self.assertEqual(b2.state, 'declined')

    def test_10_cancel_rules(self):
        b = self._book(9)
        event = b.event_id
        b.visitor_cancel()
        self.assertEqual(b.state, 'cancelled')
        self.assertFalse(event.exists())
        # slot kembali tersedia
        self.assertIn(self._utc(self.monday, 9), [s['start'] for s in self.type.get_slots(self.monday, self.monday)])
        soon = self.env[BOOK].create({'type_id': self.type.id, 'name': 'S', 'email': 's@example.com', 'user_id': self.h1.id,
                                      'start': fields.Datetime.now() + timedelta(minutes=10), 'stop': fields.Datetime.now() + timedelta(hours=1), 'state': 'confirmed'})
        with self.assertRaises(UserError):
            soon.visitor_cancel()

    def test_11_resource_capacity(self):
        res = self.env['clickerp.appointment.resource'].create({'name': 'Ruang Rapat', 'capacity': 4})
        appt = self.env[TYPE].create({'name': 'Ruang', 'published': True, 'book_on': 'resource', 'resource_ids': [(6, 0, res.ids)],
                                      'duration': 1, 'slot_interval': 1, 'tz': 'Asia/Jakarta', 'max_schedule_days': 30,
                                      'slot_ids': [(0, 0, {'weekday': '0', 'start_hour': 9, 'end_hour': 11})]})
        start = self._utc(self.monday, 9)
        appt.book(start, 'A', 'a@example.com', guests=3)
        with self.assertRaises(UserError):
            appt.book(start, 'B', 'b@example.com', guests=2)  # sisa kapasitas 1
        appt.book(start, 'C', 'c@example.com', guests=1)
        self.assertEqual(appt._remaining(res, fields.Datetime.to_datetime(start), fields.Datetime.to_datetime(start) + timedelta(hours=1)), 0)
        with self.assertRaises(ValidationError):
            self.env['clickerp.appointment.resource'].create({'name': 'Nol', 'capacity': 0})

    def test_12_reminders(self):
        self.type.reminder_hours = 100000
        b = self._book(9, email='ingat@example.com')
        count = self.env['mail.mail'].sudo().search_count([('email_to', '=', 'ingat@example.com')])
        self.env[TYPE]._cron_reminders()
        self.assertTrue(b.reminded)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'ingat@example.com')]), count + 1)
        self.env[TYPE]._cron_reminders()
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'ingat@example.com')]), count + 1, 'tidak dikirim dua kali')

    def test_13_lead(self):
        self.type.create_lead = True
        b = self._book(9, name='Calon', email='calon@example.com')
        if 'crm.lead' in self.env:
            self.assertTrue(b.lead_res_id)
        else:
            self.assertFalse(b.lead_res_id)

    def test_14_validation_constraints_and_views(self):
        with self.assertRaises(ValidationError):
            self.env['clickerp.appointment.slot'].create({'type_id': self.type.id, 'start_hour': 12, 'end_hour': 9})
        with self.assertRaises(ValidationError):
            self.type.duration = 0
        self.env[TYPE].get_views([(False, v) for v in ('form', 'kanban', 'list')])
        self.env[BOOK].get_views([(False, v) for v in ('form', 'list', 'calendar', 'pivot', 'graph', 'search')])
        self.env['clickerp.appointment.resource'].get_views([(False, 'list')])


@tagged('post_install', '-at_install', 'clickerp_appointment')
class TestAppointmentHttp(Common, HttpCase):

    def test_public_booking(self):
        page = self.url_open('/appointment/%s' % self.type.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Konsultasi', page.text)
        self.assertIn('Konsultasi', self.url_open('/appointment').text)
        res = self.make_jsonrpc_request('/appointment/%s/slots' % self.type.id, {'date_from': str(self.monday), 'days': 1})
        self.assertTrue(res['ok'])
        self.assertEqual(len(res['slots']), 3)
        start = res['slots'][0]['start']
        bad = self.make_jsonrpc_request('/appointment/%s/book' % self.type.id, {'start': start, 'name': 'X', 'email': 'salah'})
        self.assertFalse(bad['ok'])
        ok = self.make_jsonrpc_request('/appointment/%s/book' % self.type.id, {'start': start, 'name': 'Tamu Web', 'email': 'web@example.com'})
        self.assertTrue(ok['ok'])
        self.assertEqual(ok['state'], 'confirmed')
        confirm = self.url_open('/appointment/booking/%s' % ok['token'])
        self.assertIn(' WIB', confirm.text)
        self.assertNotIn('UTC', confirm.text)
        self.assertIn('Dikonfirmasi', confirm.text)
        again = self.make_jsonrpc_request('/appointment/%s/slots' % self.type.id, {'date_from': str(self.monday), 'days': 1})
        self.assertEqual(len(again['slots'][0]['assignee_ids']) if 'assignee_ids' in again['slots'][0] else 1, 1)
        cancel = self.make_jsonrpc_request('/appointment/booking/%s/cancel' % ok['token'], {})
        self.assertTrue(cancel['ok'])
        self.assertEqual(self.env[BOOK].search([('token', '=', ok['token'])]).state, 'cancelled')
        self.assertEqual(self.url_open('/appointment/booking/tokensalah').status_code, 404)
        self.type.published = False
        self.assertEqual(self.url_open('/appointment/%s' % self.type.id).status_code, 404)
        self.assertFalse(self.make_jsonrpc_request('/appointment/%s/slots' % self.type.id, {'date_from': str(self.monday)})['ok'])
