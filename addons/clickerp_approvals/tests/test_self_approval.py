from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestSelfApproval(TransactionCase):
    """Penyetuju yang mengajukan: atasannya yang memutuskan. Tanpa atasan, ia memutuskan sendiri dan itu tercatat."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        make = lambda name, *groups: cls.env['res.users'].create({
            'name': name, 'login': name.lower().replace(' ', '.') + '@example.com',
            'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.lead, cls.head, cls.director, cls.staff, cls.peer = (make(n) for n in ('Penyetuju Uji', 'Atasan Uji', 'Direktur Uji', 'Staf Uji', 'Rekan Uji'))
        cls.officer = make('Petugas Uji', 'clickerp_approvals.group_approval_user')
        employee = lambda user, parent=None: cls.env['hr.employee'].create({
            'name': user.name, 'user_id': user.id, 'company_id': cls.env.company.id, 'parent_id': parent.id if parent else False})
        cls.e_director = employee(cls.director)
        cls.e_head = employee(cls.head, cls.e_director)
        cls.e_lead = employee(cls.lead, cls.e_head)
        cls.e_staff = employee(cls.staff, cls.e_lead)
        cls.e_officer = employee(cls.officer, cls.e_head)
        cls.category = cls.category_of(cls.lead)
        cls.Request = cls.env['clickerp.approval.request']

    @classmethod
    def category_of(cls, *users, **vals):
        return cls.env['clickerp.approval.category'].create({
            'name': 'Uji Sendiri', 'approver_ids': [(0, 0, {'user_id': u.id, 'required': not i, 'sequence': i}) for i, u in enumerate(users)], **vals})

    def ask(self, user, category=None, send=True, **vals):
        request = self.Request.with_user(user).create({'name': 'Uji', 'category_id': (category or self.category).id, **vals})
        if send:
            request.action_confirm()
        return request

    def history(self, request):
        return ' '.join(request.sudo().message_ids.mapped(lambda m: str(m.body)))

    def test_01_superior_decides(self):
        request = self.ask(self.lead)
        self.assertEqual(request.approver_ids.user_id, self.head)
        self.assertTrue(request.approver_ids.required, 'kewajibannya ikut pindah')
        with self.assertRaises(UserError):
            request.action_approve()
        self.assertEqual(request.sudo().activity_ids.user_id, self.head, 'atasannya mendapat tugas')
        self.assertIn(self.head.name, self.history(request))
        request.with_user(self.head).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_02_nobody_above_decides_alone(self):
        category = self.category_of(self.director)
        request = self.ask(self.director, category)
        self.assertEqual(request.approver_ids.user_id, self.director)
        request.action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertIn('tidak punya atasan', self.history(request))

    def test_03_others_are_not_affected(self):
        request = self.ask(self.staff)
        self.assertEqual(request.approver_ids.user_id, self.lead)
        self.assertNotIn('atasan', self.history(request))

    def test_04_superior_without_account_is_skipped(self):
        for blocked in ({'active': False}, {'company_ids': [(6, 0, self.env['res.company'].create({'name': 'Lain Uji'}).ids)]}):
            with self.subTest(blocked=list(blocked)):
                head = self.head.copy({'login': 'kepala.%s@example.com' % list(blocked)[0]})
                self.e_head.user_id = head
                if 'company_ids' in blocked:
                    blocked['company_id'] = blocked['company_ids'][0][2][0]
                head.write(blocked)
                self.assertEqual(self.ask(self.lead).approver_ids.user_id, self.director)
        self.e_head.user_id = False
        self.assertEqual(self.ask(self.lead).approver_ids.user_id, self.director)

    def test_05_circular_hierarchy_ends(self):
        self.env.cr.execute('UPDATE hr_employee SET parent_id = %s WHERE id = %s', [self.e_lead.id, self.e_head.id])
        self.env.invalidate_all()
        self.assertEqual(self.ask(self.lead).approver_ids.user_id, self.head)
        self.e_head.user_id = False
        self.assertEqual(self.ask(self.lead).approver_ids.user_id, self.lead)

    def test_06_superior_already_listed(self):
        """Tidak ada penyetuju kembar, dan yang tadinya pilihan menjadi wajib karena menggantikan penyetuju wajib."""
        category = self.category_of(self.lead, self.head, self.peer, approval_minimum=1)
        request = self.ask(self.lead, category)
        self.assertEqual(request.approver_ids.user_id, self.head | self.peer)
        self.assertTrue(request.approver_ids.filtered(lambda a: a.user_id == self.head).required)
        request.with_user(self.peer).action_approve()
        self.assertEqual(request.state, 'pending')

    def test_07_asking_in_someone_elses_name(self):
        """Mengatasnamakan orang lain, sejak awal atau belakangan, tidak mengembalikan hak memutuskan kepada pembuatnya."""
        category = self.category_of(self.officer)
        first = self.ask(self.officer, category, request_owner_id=self.staff.id)
        second = self.ask(self.officer, category, send=False)
        second.write({'request_owner_id': self.staff.id})
        second.action_confirm()
        third = self.ask(self.lead, send=False)
        third.write({'request_owner_id': self.staff.id})
        third.with_user(self.staff).action_confirm()
        for request in (first, second, third):
            self.assertEqual(request.sudo().approver_ids.user_id, self.head)
        with self.assertRaisesRegex(UserError, 'atasan'):
            first.action_force_approve()

    def test_08_own_request_cannot_be_forced(self):
        request = self.ask(self.officer)
        with self.assertRaisesRegex(UserError, 'atasan'):
            request.action_force_approve()
        self.assertEqual(request.state, 'pending')
        self.e_officer.parent_id = False
        request.action_force_approve()
        self.assertEqual((request.state, request.forced), ('approved', True))

    def test_09_delegation_does_not_return_it(self):
        category = self.category_of(self.officer, allow_delegation=True)
        request = self.ask(self.officer, category, request_owner_id=self.staff.id)
        delegate = self.env['clickerp.approval.delegate'].with_user(self.head).create({
            'request_id': request.id, 'user_id': self.officer.id, 'reason': 'Cuti'})
        with self.assertRaisesRegex(UserError, 'permintaannya sendiri'):
            delegate.action_delegate()

    def test_10_draft_from_before_is_handed_over(self):
        """Draf lama, atau yang disusun saat atasannya belum tercatat, disesuaikan ketika dikirim."""
        self.e_lead.parent_id = False
        request = self.ask(self.lead, send=False)
        self.assertEqual(request.approver_ids.user_id, self.lead)
        self.e_lead.parent_id = self.e_head
        request.action_confirm()
        self.assertEqual(request.approver_ids.user_id, self.head)
        self.assertEqual(request.approver_ids.status, 'pending')

    def test_11_form_shows_the_superior(self):
        spec = {'category_id': {}, 'approver_ids': {'fields': {'user_id': {}, 'required': {}}}}
        values = self.Request.with_user(self.lead).onchange({'category_id': self.category.id}, ['category_id'], spec)['value']
        self.assertEqual([command[2]['user_id'] for command in values['approver_ids'] if command[0] == 0], [self.head.id])

    def test_12_minimum_stays_reachable(self):
        """Dua penyetuju menjadi satu orang: jumlah minimumnya mengikuti, jadi permintaannya tidak buntu."""
        request = self.ask(self.lead, self.category_of(self.lead, self.head, approval_minimum=2))
        request.with_user(self.head).action_approve()
        self.assertEqual(request.state, 'approved')
