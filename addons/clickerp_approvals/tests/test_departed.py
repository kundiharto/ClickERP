"""Penyetuju yang sudah keluar dan atasan yang belum diisi tidak boleh membuat permintaan macet atau lolos diam-diam."""
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestDeparted(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.people = {}
        for name in ('puncak', 'atasan', 'staf', 'penyetuju', 'lain'):
            user = new_test_user(cls.env, f'ap_{name}', groups='base.group_user')
            cls.people[name] = (user, cls.env['hr.employee'].create({'name': f'Uji {name}', 'user_id': user.id}))
        cls.employee('atasan').parent_id = cls.employee('puncak')
        cls.employee('staf').parent_id = cls.employee('atasan')
        cls.employee('penyetuju').parent_id = cls.employee('atasan')
        cls.category = cls.env['clickerp.approval.category'].create({'name': 'Uji Keluar', 'approver_ids': [(0, 0, {'user_id': cls.user('penyetuju').id, 'required': True})]})

    @classmethod
    def user(cls, name):
        return cls.people[name][0]

    @classmethod
    def employee(cls, name):
        return cls.people[name][1]

    def request(self, owner='staf', **vals):
        user = self.user(owner)
        return self.env['clickerp.approval.request'].with_user(user).create({'name': 'Uji', 'category_id': self.category.id, 'request_owner_id': user.id, **vals})

    # ------------------------------------------------------------------ penyetuju nonaktif
    def test_departed_approver_is_replaced_by_the_superior(self):
        self.employee('penyetuju').action_archive()
        self.user('penyetuju').action_archive()
        request = self.request()
        request.action_confirm()
        line = request.sudo().approver_ids
        self.assertEqual((line.user_id, line.required, line.status), (self.user('atasan'), True, 'pending'))

    def test_departed_approver_without_superior_stops_the_request(self):
        self.employee('penyetuju').parent_id = False
        self.user('penyetuju').action_archive()
        request = self.request()
        with self.assertRaisesRegex(UserError, 'sudah tidak aktif'):
            request.action_confirm()
        self.assertEqual(request.state, 'new')

    def test_draft_made_before_the_departure_is_refreshed(self):
        request = self.request()
        self.assertEqual(request.approver_ids.user_id, self.user('penyetuju'))
        self.user('penyetuju').action_archive()
        request.action_confirm()
        self.assertEqual(request.sudo().approver_ids.user_id, self.user('atasan'))

    def test_waiting_request_moves_when_the_account_is_turned_off(self):
        waiting, decided = self.request(), self.request()
        (waiting | decided).action_confirm()
        decided.with_user(self.user('penyetuju')).action_approve()
        self.user('penyetuju').active = False
        line = waiting.sudo().approver_ids
        self.assertEqual((line.user_id, line.delegated_by_id, line.status), (self.user('atasan'), self.user('penyetuju'), 'pending'))
        self.assertEqual(waiting.sudo().activity_ids.user_id, self.user('atasan'))
        self.assertIn('sudah tidak aktif', ''.join(waiting.sudo().message_ids.mapped('body')))
        self.assertEqual(decided.sudo().approver_ids.user_id, self.user('penyetuju'))
        waiting.with_user(self.user('atasan')).action_approve()
        self.assertEqual(waiting.state, 'approved')

    def test_requester_never_becomes_the_replacement(self):
        request = self.request('atasan')
        request.action_confirm()
        self.user('penyetuju').active = False
        self.assertEqual(request.sudo().approver_ids.user_id, self.user('puncak'))

    # ------------------------------------------------------------------ atasan kosong
    def test_missing_superior_stops_the_request(self):
        self.category.manager_approval = True
        self.employee('staf').parent_id = False
        request = self.request()
        with self.assertRaisesRegex(UserError, 'Atasan'):
            request.action_confirm()

    def test_leader_without_superior_may_proceed(self):
        self.category.manager_approval = True
        request = self.request('puncak')
        request.action_confirm()
        self.assertEqual((request.state, request.sudo().approver_ids.user_id), ('pending', self.user('penyetuju')))

    def test_inactive_superior_is_skipped(self):
        self.category.manager_approval = True
        self.user('atasan').action_archive()
        request = self.request()
        request.action_confirm()
        self.assertEqual(request.sudo().approver_ids.user_id, self.user('puncak') | self.user('penyetuju'))
