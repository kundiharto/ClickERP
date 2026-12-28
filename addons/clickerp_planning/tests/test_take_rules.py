"""Aturan mengambil shift, dipakai layar Planning dan Kepegawaian Saya: satu aturan untuk keduanya."""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import LockError, UserError
from odoo.tests import tagged

from .test_planning import S, PlanningCommon


@tagged('post_install', '-at_install', 'clickerp_planning')
class TestTakeRules(PlanningCommon):

    def open_slot(self, **kw):
        slot = self._slot(**kw)
        slot.action_publish()
        return slot

    def test_past_shift_is_not_taken(self):
        gone = self.open_slot(start=fields.Datetime.now() - timedelta(days=2))
        with self.assertRaisesRegex(UserError, 'sudah lewat'):
            gone.with_user(self.u1).action_take_open()
        swap = self.open_slot(emp=self.e1, start=fields.Datetime.now() - timedelta(days=3))
        swap.request_to_switch = True
        with self.assertRaisesRegex(UserError, 'sudah lewat'):
            swap.with_user(self.u2).action_take_switch()

    def test_shift_of_another_company_is_not_taken(self):
        away = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        slot = self.open_slot(company_id=away.id)
        with self.assertRaisesRegex(UserError, 'perusahaan lain'):
            slot.with_user(self.u1).sudo().action_take_open()
        self.assertTrue(slot.is_open)

    def test_draft_swap_is_not_taken(self):
        slot = self._slot(self.e1, request_to_switch=True)
        with self.assertRaises(UserError):
            slot.with_user(self.u2).sudo().action_take_switch()
        self.assertEqual(slot.employee_id, self.e1)

    def test_only_the_first_one_gets_it(self):
        slot = self.open_slot()
        slot.with_user(self.u1).action_take_open()
        with self.assertRaises(UserError):
            slot.with_user(self.u2).action_take_open()
        self.assertEqual(slot.employee_id, self.e1)

    def test_the_row_is_locked_before_it_is_taken(self):
        """Klik bersamaan: yang kedua mendapat kalimat yang bisa dipahami, bukan shift yang sama."""
        slot = self.open_slot()

        def busy(records, **_kw):
            raise LockError('terkunci')
        with patch.object(type(self.env[S]), 'lock_for_update', busy), self.assertRaisesRegex(UserError, 'sedang diambil'):
            slot.with_user(self.u1).action_take_open()
        self.assertTrue(slot.is_open)

    def test_domain_matches_the_rule(self):
        """Daftar shift yang bisa diambil memakai aturan yang sama dengan tombolnya."""
        mine, foreign = self.open_slot(), self.open_slot(role_id=self.role2.id)
        gone, draft = self.open_slot(start=fields.Datetime.now() - timedelta(days=2)), self._slot()
        later = self.open_slot(start=self.future + timedelta(days=1))
        swap = self.open_slot(emp=self.e2, start=self.future + timedelta(days=2))
        swap.request_to_switch = True
        everything = mine | foreign | gone | draft | later | swap
        self.assertEqual(self.env[S].sudo()._takeable(self.e1) & everything, mine | later | swap)
        self._slot(self.e1, start=self.future + timedelta(hours=1))
        self.assertEqual(self.env[S].sudo()._takeable(self.e1) & everything, later | swap)
        self.assertNotIn(swap, self.env[S].sudo()._takeable(self.e2), 'shiftnya sendiri')
