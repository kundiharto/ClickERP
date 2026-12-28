from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestDecisionLock(TransactionCase):
    """Keputusan hanya berubah lewat tombol dan metode resmi, siapa pun yang menulisnya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        make = lambda name, *groups: cls.env['res.users'].create({
            'name': name, 'login': name.lower().replace(' ', '.') + '@example.com',
            'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.owner, cls.boss, cls.second, cls.friend = (make(n) for n in ('Pengaju Kunci', 'Atasan Kunci', 'Kedua Kunci', 'Rekan Kunci'))
        cls.officer = make('Petugas Kunci', 'clickerp_approvals.group_approval_user')
        cls.category = cls.env['clickerp.approval.category'].create({
            'name': 'Kunci Uji', 'approval_minimum': 2,
            'approver_ids': [(0, 0, {'user_id': cls.boss.id, 'required': True}), (0, 0, {'user_id': cls.second.id})]})
        cls.Request = cls.env['clickerp.approval.request']
        cls.Approver = cls.env['clickerp.approval.approver']

    def draft(self, **vals):
        return self.Request.with_user(self.owner).create({'name': 'Uji', 'category_id': self.category.id, **vals})

    def sent(self):
        request = self.draft()
        request.action_confirm()
        return request

    def linked(self):
        """Seperti yang dibuat gerbang untuk sebuah transaksi."""
        partner = self.env['res.partner'].create({'name': 'Dokumen Uji'})
        return self.Request.with_user(self.owner).sudo().create({
            'name': 'Uji', 'category_id': self.category.id, 'res_model': 'res.partner', 'res_id': partner.id}).sudo(False)

    def line(self, request, user):
        return request.sudo().approver_ids.filtered(lambda a: a.user_id == user)

    # ------------------------------------------------------------------ kolom keputusan
    def test_01_request_decision_fields(self):
        request = self.sent()
        partner = self.env['res.partner'].create({'name': 'Lain'})
        for user in (self.owner, self.boss, self.officer):
            for vals in ({'state': 'approved'}, {'forced': True}, {'approval_minimum': 0}, {'res_model': 'res.partner', 'res_id': partner.id}):
                with self.subTest(user=user.name, vals=vals), self.assertRaises(AccessError):
                    request.with_user(user).write(vals)
        self.assertEqual((request.state, request.approval_minimum), ('pending', 2))

    def test_02_approver_decision_fields(self):
        request = self.sent()
        for user in (self.owner, self.second, self.officer):
            line = self.line(request, self.boss).with_user(user)
            for vals in ({'status': 'approved'}, {'delegated_by_id': user.id}, {'user_id': self.friend.id}, {'required': False}, {'sequence': 99}):
                with self.subTest(user=user.name, vals=vals), self.assertRaises(UserError):
                    line.write(vals)
        self.assertEqual(self.line(request, self.boss).status, 'pending')

    def test_03_decision_fields_on_create(self):
        for vals in ({'state': 'approved'}, {'forced': True}, {'approval_minimum': 0}, {'res_model': 'res.partner', 'res_id': 1},
                     {'approver_ids': [(0, 0, {'user_id': self.friend.id, 'status': 'approved'})]},
                     {'approver_ids': [(0, 0, {'user_id': self.friend.id, 'delegated_by_id': self.boss.id})]}):
            with self.subTest(vals=vals), self.assertRaises(AccessError):
                self.draft(**vals)
        with self.assertRaises(AccessError):
            self.draft().copy({'state': 'approved'})

    def test_04_defaults_cannot_carry_a_decision(self):
        """Nilai bawaan dari konteks maupun yang disimpan pengguna sendiri diabaikan, juga saat sistem yang membuatnya."""
        forged = {'state': 'approved', 'forced': True, 'approval_minimum': 0, 'res_model': 'res.partner', 'res_id': 1, 'status': 'approved', 'delegated_by_id': self.boss.id,
                  'approver_ids': [(0, 0, {'user_id': self.owner.id})]}
        context = {f'default_{name}': value for name, value in forged.items()}
        self.env['ir.default'].set('clickerp.approval.request', 'state', 'approved', user_id=self.owner.id)
        self.env['ir.default'].set('clickerp.approval.approver', 'status', 'approved', user_id=self.owner.id)
        Model = self.Request.with_user(self.owner)
        for case, Request in (('tersimpan', Model), ('konteks', Model.with_context(**context)), ('sistem', Model.with_context(**context).sudo())):
            with self.subTest(case):
                request = Request.create({'name': 'Uji', 'category_id': self.category.id}).sudo()
                self.assertEqual((request.state, request.forced, request.approval_minimum, request.res_model, request.res_id), ('new', False, 2, False, 0))
                self.assertEqual(request.approver_ids.user_id, self.boss | self.second)
                self.assertEqual(set(request.approver_ids.mapped('status')), {'new'})
                self.assertFalse(request.approver_ids.delegated_by_id)

    # ------------------------------------------------------------------ baris penyetuju
    def test_05_approvers_fixed_after_sending(self):
        request = self.sent()
        other = self.draft()
        for user in (self.owner, self.boss, self.officer):
            with self.subTest(user=user.name):
                with self.assertRaises(UserError):
                    self.Approver.with_user(user).create({'request_id': request.id, 'user_id': self.friend.id})
                with self.assertRaises(UserError):
                    self.line(request, self.boss).with_user(user).unlink()
                with self.assertRaises(UserError):
                    request.with_user(user).write({'approver_ids': [(5, 0, 0)]})
        with self.assertRaises(AccessError):
            self.line(other, self.boss).with_user(self.owner).write({'request_id': request.id})
        self.assertEqual(request.approver_ids.user_id, self.boss | self.second)

    def test_06_owner_cannot_be_own_approver(self):
        request = self.draft()
        for change in (lambda: request.write({'approver_ids': [(0, 0, {'user_id': self.owner.id})]}),
                       lambda: self.line(request, self.second).with_user(self.owner).write({'user_id': self.owner.id}),
                       lambda: self.draft(approver_ids=[(0, 0, {'user_id': self.owner.id})])):
            with self.assertRaises(UserError):
                change()

    def test_07_owner_swap_is_caught(self):
        """Mengalihkan pemilik kepada rekan yang sekaligus dijadikan penyetuju sama saja dengan menyetujui sendiri."""
        # Pengaju yang juga penyetuju kategori tetap punya akses sesudah kepemilikannya dialihkan
        request = self.Request.with_user(self.second).create({'name': 'Uji', 'category_id': self.category.id})
        with self.assertRaisesRegex(UserError, 'permintaannya sendiri'):
            request.write({'request_owner_id': self.friend.id, 'approver_ids': [(0, 0, {'user_id': self.friend.id})]})
        # Disiapkan lebih dulu, lalu dialihkan: tertangkap saat dikirim
        request.sudo().write({'request_owner_id': self.friend.id, 'approver_ids': [(0, 0, {'user_id': self.friend.id})]})
        with self.assertRaisesRegex(UserError, 'permintaannya sendiri'):
            request.with_user(self.friend).action_confirm()

    def test_08_category_approvers_come_back_when_sending(self):
        request = self.draft()
        self.line(request, self.second).with_user(self.owner).unlink()
        self.line(request, self.boss).with_user(self.owner).write({'required': False})
        request.write({'approver_ids': [(0, 0, {'user_id': self.friend.id})]})
        request.action_confirm()
        self.assertEqual(request.approver_ids.user_id, self.boss | self.second | self.friend, 'tambahan dari pengaju tetap boleh')
        self.assertTrue(self.line(request, self.boss).required)
        self.assertIn(self.second.name, ' '.join(request.message_ids.mapped('body')))
        for user in (self.second, self.friend):
            request.with_user(user).action_approve()
        self.assertEqual(request.state, 'pending', 'penyetuju wajib dari kategori belum memutuskan')

    def test_09_only_owner_edits_the_draft_list(self):
        request = self.draft()
        with self.assertRaises(AccessError):
            self.line(request, self.second).with_user(self.boss).write({'user_id': self.friend.id})

    def test_10_linked_request_is_set_by_the_system(self):
        request = self.linked()
        loose = self.env['clickerp.approval.category'].create({'name': 'Longgar', 'approver_ids': [(0, 0, {'user_id': self.friend.id})]})
        for vals in ({'category_id': loose.id}, {'request_owner_id': self.friend.id}, {'approver_ids': [(0, 0, {'user_id': self.friend.id})]}, {'approver_ids': [(5, 0, 0)]}):
            with self.subTest(vals=vals), self.assertRaises(AccessError):
                request.write(vals)
        request.action_confirm()
        self.assertEqual(request.state, 'pending')

    # ------------------------------------------------------------------ alur resmi tetap jalan
    def test_11_official_flow(self):
        request = self.sent()
        request.with_user(self.second).action_approve()
        request.with_user(self.second).action_withdraw()
        self.assertEqual(self.line(request, self.second).status, 'pending')
        request.with_user(self.boss).action_refuse('Belum lengkap')
        self.assertEqual(request.state, 'refused')
        request.action_draft()
        request.write({'approver_ids': [(0, 0, {'user_id': self.friend.id})]})
        request.action_confirm()
        for user in (self.boss, self.second):
            request.with_user(user).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_12_form_payload_is_accepted(self):
        """Formulir mengirim semua isiannya, termasuk status awal dan penyetuju dari kategori (yang bisa saja pengaju sendiri)."""
        self.category.approver_ids = [(0, 0, {'user_id': self.owner.id})]
        users = self.boss | self.second | self.owner | self.friend
        request = self.draft(state='new', forced=False, res_model=False, res_id=False, approver_ids=[
            (0, 0, {'user_id': user.id, 'required': user == self.boss, 'status': 'new', 'delegated_by_id': False}) for user in users])
        request.action_confirm()
        self.assertEqual(request.approver_ids.user_id, users)

    # ------------------------------------------------------------------ isi permintaan
    def test_13_content_fixed_after_sending(self):
        """Yang dibaca penyetuju adalah yang diajukan. Memperbaikinya lewat Batalkan, Kembali ke Draft, lalu kirim lagi."""
        request = self.draft(amount=1000)
        request.write({'amount': 2000, 'reason': '<p>Awal</p>'})
        request.action_confirm()
        partner = self.env['res.partner'].create({'name': 'Lain'})
        for user in (self.owner, self.boss, self.officer):
            for vals in ({'amount': 1}, {'name': 'Lain'}, {'reason': 'Lain'}, {'partner_id': partner.id}, {'quantity': 9}, {'date': '2026-01-01'}, {'request_properties': {}},
                         {'company_id': self.env.company.id}, {'product_line_ids': [(0, 0, {'description': 'Lain'})]}):
                with self.subTest(user=user.name, vals=vals), self.assertRaises(UserError):
                    request.with_user(user).write(vals)
        for user in (self.boss, self.second):
            request.with_user(user).action_approve()
        with self.assertRaises(UserError):
            request.write({'amount': 1})
        self.assertEqual(request.amount, 2000)
        request.action_cancel()
        request.action_draft()
        request.write({'amount': 1500})
        self.assertEqual(request.amount, 1500)

    def test_14_product_lines_fixed_after_sending(self):
        Line = self.env['clickerp.approval.product.line']
        request = self.draft(product_line_ids=[(0, 0, {'description': 'Kertas', 'quantity': 2})])
        line = request.product_line_ids
        with self.assertRaises(UserError):
            line.with_user(self.boss).write({'quantity': 3})
        line.write({'quantity': 3})
        request.action_confirm()
        other = self.draft(product_line_ids=[(0, 0, {'description': 'Tinta'})]).product_line_ids
        for user in (self.owner, self.boss, self.officer):
            with self.subTest(user=user.name):
                for change in (lambda: line.with_user(user).write({'quantity': 99}), lambda: line.with_user(user).unlink(),
                               lambda: Line.with_user(user).create({'request_id': request.id, 'description': 'Tambahan'})):
                    with self.assertRaises(UserError):
                        change()
        with self.assertRaises(UserError):
            other.write({'request_id': request.id})
        self.assertEqual((request.product_line_ids, line.quantity), (line, 3))

    def test_15_linked_content_follows_the_transaction(self):
        request = self.linked()
        for vals in ({'amount': 1}, {'name': 'Lain'}, {'reference': 'Lain'}, {'partner_id': self.owner.partner_id.id}, {'product_line_ids': [(0, 0, {'description': 'Lain'})]}):
            with self.subTest(vals=vals), self.assertRaises(UserError):
                request.write(vals)
        request.write({'reason': '<p>Penjelasan tambahan</p>'})
        self.assertIn('Penjelasan', request.reason)
