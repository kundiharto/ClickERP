from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestSequentialAndDelegation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        make = lambda n: cls.env['res.users'].create({'name': n, 'login': n.lower().replace(' ', '.') + '@example.com', 'group_ids': [(6, 0, cls.env.ref('base.group_user').ids)]})
        cls.owner, cls.one, cls.two, cls.spare = (make(n) for n in ('Pemohon Uji', 'Penyetuju Satu', 'Penyetuju Dua', 'Pengganti Uji'))
        cls.category = cls.env['clickerp.approval.category'].create({
            'name': 'Berurutan Uji', 'approval_minimum': 2, 'sequential': True, 'allow_delegation': True,
            'approver_ids': [(0, 0, {'user_id': cls.one.id, 'required': True, 'sequence': 1}), (0, 0, {'user_id': cls.two.id, 'required': True, 'sequence': 2})]})

    def request(self):
        request = self.env['clickerp.approval.request'].with_user(self.owner).create({'name': 'Uji', 'category_id': self.category.id, 'request_owner_id': self.owner.id})
        request.action_confirm()
        return request

    def status(self, request):
        return request.sudo().approver_ids.sorted('sequence').mapped('status')

    def test_01_one_at_a_time(self):
        request = self.request()
        self.assertEqual(self.status(request), ['pending', 'new'])
        with self.assertRaises(UserError):
            request.with_user(self.two).action_approve()
        request.with_user(self.one).action_approve()
        self.assertEqual((self.status(request), request.state), (['approved', 'pending'], 'pending'))
        request.with_user(self.two).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_02_refusal_stops(self):
        request = self.request()
        request.with_user(self.one).action_refuse('Belum lengkap')
        self.assertEqual(request.state, 'refused')

    def test_03_parallel_is_default(self):
        self.category.sequential = False
        self.assertEqual(self.status(self.request()), ['pending', 'pending'])

    def delegate(self, request, user, to):
        return self.env['clickerp.approval.delegate'].with_user(user).create({'request_id': request.id, 'user_id': to.id, 'reason': 'Cuti'}).action_delegate()

    def test_04_delegate(self):
        request = self.request()
        for user, to in ((self.two, self.spare), (self.one, self.owner), (self.one, self.two)):
            with self.assertRaises(UserError):
                self.delegate(request, user, to)
        self.delegate(request, self.one, self.spare)
        line = request.sudo().approver_ids.sorted('sequence')[0]
        self.assertEqual((line.user_id, line.delegated_by_id, line.status), (self.spare, self.one, 'pending'))
        self.assertEqual(request.sudo().activity_ids.user_id, self.spare)
        with self.assertRaises(UserError):
            request.with_user(self.one).action_approve()
        request.with_user(self.spare).action_approve()
        self.assertEqual(self.status(request), ['approved', 'pending'])

    def test_05_delegation_off(self):
        self.category.allow_delegation = False
        with self.assertRaises(UserError):
            self.delegate(self.request(), self.one, self.spare)
