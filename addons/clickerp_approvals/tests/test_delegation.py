from datetime import timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestDelegation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner, cls.boss, cls.sub, cls.third, cls.top = [new_test_user(cls.env, f'ganti_{n}', groups='base.group_user', name=f'Uji {n}') for n in ('pemilik', 'atasan', 'pengganti', 'ketiga', 'direktur')]
        Employee = cls.env['hr.employee']
        top = Employee.create({'name': 'Direktur', 'user_id': cls.top.id})
        Employee.create({'name': 'Atasan', 'user_id': cls.boss.id, 'parent_id': top.id})
        cls.category = cls.env['clickerp.approval.category'].create({'name': 'Izin Pengganti', 'approver_ids': [(0, 0, {'user_id': cls.boss.id, 'required': True})]})
        cls.today = cls.env['clickerp.approval.delegation']._today()

    def request(self, owner=None):
        owner = owner or self.owner
        request = self.env['clickerp.approval.request'].with_user(owner).create({'name': 'Uji', 'category_id': self.category.id, 'request_owner_id': owner.id})
        request.action_confirm()
        return request

    def delegate(self, user=None, to=None, start=0, days=3, as_user=None):
        user = user or self.boss
        return self.env['clickerp.approval.delegation'].with_user(as_user or user).create({
            'user_id': user.id, 'substitute_id': (to or self.sub).id, 'date_from': self.today + timedelta(days=start), 'date_to': self.today + timedelta(days=start + days), 'reason': 'Cuti'})

    def later(self, days):
        return freeze_time(fields.Datetime.now() + timedelta(days=days))

    def test_new_request_goes_to_the_substitute(self):
        self.delegate()
        request = self.request()
        line = request.sudo().approver_ids
        self.assertEqual((line.user_id, line.delegated_by_id, line.status), (self.sub, self.boss, 'pending'))
        self.assertEqual(request.sudo().activity_ids.user_id, self.sub)
        with self.assertRaises(UserError):
            request.with_user(self.boss).action_approve()
        request.with_user(self.sub).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_waiting_request_moves_and_returns(self):
        request, decided = self.request(), self.request()
        decided.with_user(self.boss).action_approve()
        delegation = self.delegate(start=1, days=2)
        self.assertEqual((delegation.state, request.sudo().approver_ids.user_id), ('scheduled', self.boss))
        with self.later(1):
            self.env.invalidate_all()
            self.env['clickerp.approval.delegation']._cron_sync()
            self.env['clickerp.approval.delegation']._cron_sync()
            self.assertEqual(request.sudo().approver_ids.user_id, self.sub)
            self.assertEqual(len(request.sudo().activity_ids), 1)
        with self.later(4):
            self.env.invalidate_all()
            self.env['clickerp.approval.delegation']._cron_sync()
            line = request.sudo().approver_ids
            self.assertEqual((line.user_id, line.delegated_by_id.id, line.delegation_id.id), (self.boss, False, False))
            self.assertEqual(request.sudo().activity_ids.user_id, self.boss)
        self.assertEqual(decided.sudo().approver_ids.user_id, self.boss, 'keputusan lama tidak berpindah nama')

    def test_decided_by_substitute_stays_after_end(self):
        delegation = self.delegate()
        request = self.request()
        request.with_user(self.sub).action_approve()
        delegation.with_user(self.boss).action_cancel()
        line = request.sudo().approver_ids
        self.assertEqual((line.user_id, line.delegated_by_id, line.status), (self.sub, self.boss, 'approved'))

    def test_applicant_never_decides_own_request(self):
        self.delegate()
        line = self.request(self.sub).sudo().approver_ids
        self.assertEqual((line.user_id, line.delegated_by_id), (self.top, self.boss), 'naik ke atasan yang digantikan')

    def test_substitute_who_already_approves(self):
        self.category.approver_ids = [(0, 0, {'user_id': self.sub.id})]
        self.delegate()
        lines = self.request().sudo().approver_ids
        self.assertEqual(lines.user_id, self.sub | self.top)

    def test_category_may_insist_on_the_person(self):
        self.category.substitute_absent = False
        self.delegate()
        self.assertEqual(self.request().sudo().approver_ids.user_id, self.boss)

    def test_chain_and_circle(self):
        self.delegate()
        self.delegate(self.sub, self.third)
        self.assertEqual(self.request().sudo().approver_ids.user_id, self.third)
        self.assertEqual(self.env['clickerp.approval.delegation']._acting_for(self.third), self.boss | self.sub)
        self.assertFalse(self.env['clickerp.approval.delegation']._acting_for(self.sub))
        with self.assertRaises(ValidationError):
            self.delegate(self.third, self.boss)
        self.delegate(self.third, self.boss, start=10)

    def test_guards(self):
        self.delegate()
        with self.assertRaises(ValidationError):
            self.delegate(to=self.third, start=2)
        with self.assertRaises(AccessError):
            self.delegate(as_user=self.third)
        self.delegate(self.third, self.top, as_user=self.env.ref('base.user_admin'))
        portal = new_test_user(self.env, 'ganti_portal', groups='base.group_portal')
        with self.assertRaises(ValidationError):
            self.delegate(self.top, portal, as_user=self.env.ref('base.user_admin'))
        mine = self.env['clickerp.approval.delegation'].with_user(self.boss).search([])
        self.assertEqual(mine.user_id, self.boss)
        with self.assertRaises(UserError):
            mine.cancelled = True

    def test_substitute_gains_no_group(self):
        before = self.sub.all_group_ids
        self.delegate()
        self.request()
        self.assertEqual(self.sub.all_group_ids, before)

    def test_line_fields_are_system_only(self):
        delegation = self.delegate()
        request = self.request()
        with self.assertRaises(UserError):
            request.with_user(self.owner).approver_ids.write({'delegation_id': delegation.id})

    def test_resubmitted_after_the_absence(self):
        self.delegate(days=1)
        request = self.request()
        request.with_user(self.sub).action_refuse('Belum lengkap')
        with self.later(5):
            request.with_user(self.owner).action_draft()
            request.with_user(self.owner).action_confirm()
            self.assertEqual(request.sudo().approver_ids.user_id, self.boss)
