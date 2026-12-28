"""Kartu Jadwal Saya: karyawan tanpa akses Planning melihat jadwalnya sendiri dan bisa mengambil shift terbuka."""
import json
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_attendance import TimeCase

S = 'clickerp.planning.slot'


@tagged('post_install', '-at_install')
class TestShiftCard(TimeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_bool('clickerp_planning.allow_unassign', False)
        cls.env[S].search([]).unlink()
        cls.role, cls.foreign = cls.env['clickerp.planning.role'].create([{'name': 'Gudang Uji'}, {'name': 'Kasir Uji'}])
        (cls.staff | cls.boss).write({'planning_role_ids': [(6, 0, cls.role.ids)]})
        cls.other.planning_role_ids = cls.foreign

    def slot(self, who=None, days=1, hours=8, role=None, **vals):
        """Mulai pukul 08.00 WIB, `days` hari dari hari ini (Rabu 10 Juni 2026)."""
        start = fields.Datetime.to_datetime('2026-06-10 01:00:00') + timedelta(days=days)
        return self.env[S].create({'resource_id': who.resource_id.id if who else False, 'role_id': (role or self.role).id, 'start_datetime': start,
                                   'end_datetime': start + timedelta(hours=hours), 'state': 'published', **vals})

    def space(self, user=None):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env['hcm.my.space'].with_user(user or self.staff_user)

    def card(self, user=None):
        return next((s for s in self.space(user).get_data()['sections'] if s['key'] == 'shift'), None)

    def button(self, row, label):
        return next(b for b in row['buttons'] if b['label'] == label)

    def press(self, row, label, user=None):
        button = self.button(row, label)
        return getattr(self.space(user), button['method'])(*button['args'])

    def test_no_planning_no_card(self):
        self.assertFalse(self.staff_user.has_group('clickerp_planning.group_planning_user'))
        self.assertIsNone(self.card())
        self.slot(self.other)
        self.slot(role=self.foreign)
        self.slot(self.staff, state='draft', days=2)
        self.assertIsNone(self.card(), 'jadwal orang lain, peran lain, dan draf tidak memunculkan kartunya')

    def test_own_shifts_of_the_next_seven_days(self):
        self.slot(self.staff)
        self.slot(self.staff, days=30)
        self.slot(self.staff, days=-1)
        self.slot(self.other, days=2)
        card = self.card()
        self.assertEqual(card['title'], 'Jadwal Saya')
        self.assertEqual([(row['name'], row['sub']) for row in card['rows']], [('Kamis, 11 Juni 2026, 08.00–16.00 WIB', 'Gudang Uji')])
        self.assertNotIn('Orang Lain', json.dumps(card))

    def test_the_next_one_is_named_when_the_week_is_empty(self):
        self.slot(self.staff, days=30)
        card = self.card()
        self.assertEqual(card['rows'], [])
        self.assertIn('10 Juli 2026', card['note'])

    def test_take_an_open_shift(self):
        slot = self.slot()
        self.slot(role=self.foreign, days=2)
        row, = self.card()['rows']
        self.assertEqual(row['badge'], 'terbuka')
        data = self.press(row, 'Saya Ambil')
        self.assertEqual(slot.employee_id, self.staff)
        self.assertEqual([r['badge'] for s in data['sections'] if s['key'] == 'shift' for r in s['rows']], [''])
        with self.assertRaisesRegex(UserError, 'tidak lagi tersedia'):
            self.press(row, 'Saya Ambil', self.boss_user)
        self.assertEqual(slot.employee_id, self.staff)

    def test_swap_goes_to_a_colleague_without_naming_anyone(self):
        slot = self.slot(self.staff)
        self.press(self.card()['rows'][0], 'Minta Tukar')
        self.assertTrue(slot.request_to_switch)
        self.button(self.card()['rows'][0], 'Batalkan Permintaan Tukar')
        card = self.card(self.boss_user)
        self.assertNotIn(self.staff.name, json.dumps(card))
        self.assertIsNone(self.card(self.other_user), 'perannya berbeda')
        self.press(card['rows'][0], 'Saya Ambil', self.boss_user)
        self.assertEqual((slot.employee_id, slot.request_to_switch), (self.boss, False))

    def test_swap_can_be_withdrawn(self):
        slot = self.slot(self.staff)
        self.press(self.card()['rows'][0], 'Minta Tukar')
        self.press(self.card()['rows'][0], 'Batalkan Permintaan Tukar')
        self.assertFalse(slot.request_to_switch)

    def test_leave_and_own_shift_hide_what_cannot_be_taken(self):
        busy, away = self.slot(days=1), self.slot(days=5)
        self.slot(self.staff, days=1, hours=4)
        kind = self.env['hr.work.entry.type'].create({'name': 'Cuti Uji Shift', 'code': 'UJISHIFT', 'requires_allocation': False, 'leave_validation_type': 'no_validation'}) \
            if 'leave_validation_type' in self.env['hr.work.entry.type']._fields else self.env['hr.work.entry.type'].search([], limit=1)
        leave = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create({
            'employee_id': self.staff.id, 'work_entry_type_id': kind.id, 'request_date_from': '2026-06-15', 'request_date_to': '2026-06-15'})
        if leave.state != 'validate':
            leave.with_context(leave_fast_create=True).action_approve()
        self.assertEqual(leave.state, 'validate')
        self.assertEqual([r['badge'] for r in self.card()['rows']], [''])
        for slot in (busy, away):
            with self.assertRaises(UserError):
                self.space().take_shift(slot.id)
            with self.assertRaises(UserError):
                slot.with_user(self.staff_user).sudo().action_take_open()
            self.assertFalse(slot.employee_id)

    def test_somebody_elses_shift_is_out_of_reach(self):
        """Nomor shift datang dari peramban, jadi setiap tindakan memeriksanya lagi. Pesannya tidak menyebut apa pun tentang shift itu."""
        theirs, draft, foreign = self.slot(self.boss), self.slot(state='draft', days=2), self.slot(role=self.foreign, days=3)
        for slot in (theirs, draft, foreign, self.env[S].browse(987654321)):
            with self.assertRaisesRegex(UserError, 'tidak lagi tersedia') as caught:
                self.space().take_shift(slot.id)
            self.assertNotIn('Kasir', str(caught.exception))
            for method in ('ask_shift_switch', 'cancel_shift_switch', 'release_shift'):
                with self.assertRaises(UserError):
                    getattr(self.space(), method)(slot.id)
        self.assertFalse(theirs.request_to_switch)
        self.assertEqual(theirs.employee_id, self.boss)
        with self.assertRaises(AccessError):
            theirs.with_user(self.staff_user).read(['name'])

    def test_company_that_allows_releasing(self):
        """Bila pelepasan shift dinyalakan, tombolnya mengikuti layar Planning: melepas, bukan bertukar."""
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_planning.allow_unassign', True)
        self.env['ir.config_parameter'].sudo().set_int('clickerp_planning.unassign_days', 3)
        near, far = self.slot(self.staff, days=1), self.slot(self.staff, days=6)
        rows = self.card()['rows']
        self.assertEqual([[b['label'] for b in row['buttons']] for row in rows], [[], ['Saya Tidak Bisa Hadir']])
        self.press(rows[1], 'Saya Tidak Bisa Hadir')
        self.assertFalse(far.employee_id)
        self.assertEqual(near.employee_id, self.staff)
