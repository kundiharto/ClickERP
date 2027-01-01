from datetime import datetime

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestAdjust(TransactionCase):
    """Penyetuju membetulkan angkanya lalu menyetujui; yang diminta tetap tercatat dan pemohon dikabari."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        make = lambda name, *groups: cls.env['res.users'].create({
            'name': name, 'login': name.lower().replace(' ', '.') + '@example.com', 'email': name.lower().replace(' ', '.') + '@example.com',
            'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.owner, cls.boss, cls.second = (make(n) for n in ('Pemohon Ubah', 'Atasan Ubah', 'Kedua Ubah'))
        cls.officer = make('Petugas Ubah', 'clickerp_approvals.group_approval_user')
        cls.fan, cls.board = cls.env['product.product'].create([{'name': name} for name in ('Motor Kipas', 'Papan Kontrol')])
        cls.category = cls.env['clickerp.approval.category'].create({
            'name': 'Pengadaan Uji', 'approval_minimum': 1, 'has_amount': 'optional', 'has_item': 'optional', 'has_quantity': 'optional', 'has_date': 'optional',
            'has_location': 'optional', 'request_properties_definition': [{'name': 'aa11', 'type': 'selection', 'string': 'Kelas', 'selection': [['a', 'Hemat'], ['b', 'Mewah']]}],
            'approver_ids': [(0, 0, {'user_id': cls.boss.id, 'sequence': 1, 'required': True})]})
        cls.Request = cls.env['clickerp.approval.request']
        cls.Change = cls.env['clickerp.approval.change']

    def sent(self, **vals):
        request = self.Request.with_user(self.owner).create({
            'name': 'Bahan rakitan', 'category_id': self.category.id, 'amount': 9_000_000,
            'product_line_ids': [(0, 0, {'product_id': self.fan.id, 'quantity': 20})], **vals})
        request.action_confirm()
        return request

    def both(self):
        self.category.write({'approval_minimum': 2, 'approver_ids': [(0, 0, {'user_id': self.second.id, 'sequence': 2, 'required': True})]})

    def changes(self, request):
        return {c.label: (c.asked, c.approved, c.move) for c in self.Change.search([('res_model', '=', request._name), ('res_id', '=', request.id)])}

    # ------------------------------------------------------------------ alur utama
    def test_01_no_change_is_a_plain_approval(self):
        request = self.sent()
        request.with_user(self.boss).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertFalse(request.adjust_changed)
        self.assertFalse(self.changes(request))

    def test_02_reduce_and_approve(self):
        request = self.sent()
        before = request.message_ids
        mine = request.with_user(self.boss)
        mine.write({'amount': 7_400_000, 'product_line_ids': [(1, request.product_line_ids.id, {'quantity': 12})]})
        mine.adjust_note = 'Sisanya minggu depan'
        self.assertTrue(mine.adjust_changed)
        self.assertIn('7.400.000', mine.adjust_html.replace(',', '.'))
        mine.action_approve()
        self.assertEqual((request.state, request.amount, request.product_line_ids.quantity), ('approved', 7_400_000, 12))
        found = self.changes(request)
        self.assertEqual({label: row[2] for label, row in found.items()}, {'Nominal': 'down', 'Jumlah Motor Kipas': 'down'})
        self.assertIn('20', found['Jumlah Motor Kipas'][0])
        self.assertIn('12', found['Jumlah Motor Kipas'][1])
        told = (request.message_ids - before).filtered(lambda m: self.owner.partner_id in m.partner_ids)
        self.assertEqual(len(told), 1)
        self.assertIn('Sisanya minggu depan', told.body)

    def test_03_form_shows_the_difference_before_saving(self):
        request = self.sent()
        with Form(request.with_user(self.boss)) as form:
            self.assertFalse(form.adjust_changed)
            form.amount = 5_000_000
            self.assertTrue(form.adjust_changed)
            self.assertIn('Nominal', form.adjust_html)
            with form.product_line_ids.edit(0) as line:
                line.product_id = self.board
        self.assertEqual(request.product_line_ids.product_id, self.board)
        request.with_user(self.boss).action_approve()
        self.assertEqual(self.changes(request)['Barang'], ('Motor Kipas', 'Papan Kontrol', 'other'))

    def test_04_kinds_dates_places_and_properties(self):
        request = self.sent(date=datetime(2027, 1, 10, 3), location='Bandung', request_properties={'aa11': 'b'})
        mine = request.with_user(self.boss)
        mine.write({'date': datetime(2027, 1, 12, 3), 'location': 'Jakarta', 'request_properties': {'aa11': 'a'}})
        mine.action_approve()
        found = self.changes(request)
        self.assertEqual({label: row[2] for label, row in found.items()}, {'Tanggal': 'other', 'Lokasi': 'other', 'Kelas': 'other'})
        self.assertEqual(found['Kelas'][:2], ('Mewah', 'Hemat'))

    # ------------------------------------------------------------------ batasnya
    def test_05_raising_needs_permission_and_a_reason(self):
        request = self.sent()
        mine = request.with_user(self.boss)
        for vals in ({'amount': 9_500_000}, {'product_line_ids': [(1, request.product_line_ids.id, {'quantity': 21})]}):
            with self.assertRaisesRegex(UserError, 'tidak boleh lebih besar'), self.cr.savepoint():
                mine.write(vals)
        self.category.adjust_mode = 'any'
        mine.amount = 9_500_000
        with self.assertRaisesRegex(UserError, 'Tulis alasannya'), self.cr.savepoint():
            mine.action_approve()
        mine.adjust_note = 'Harganya naik'
        mine.action_approve()
        self.assertEqual(self.changes(request)['Nominal'][2], 'up')

    def test_06_switched_off(self):
        self.category.adjust_mode = 'no'
        request = self.sent()
        self.assertFalse(request.with_user(self.boss).can_adjust)
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(self.boss).amount = 1
        request.with_user(self.boss).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_07_only_the_awaited_approver(self):
        self.both()
        self.category.sequential = True
        request = self.sent()
        for user in (self.owner, self.second, self.officer):
            for vals in ({'amount': 1}, {'product_line_ids': [(1, request.product_line_ids.id, {'quantity': 1})]}, {'adjust_note': 'x'}):
                with self.subTest(user=user.name, vals=vals), self.assertRaises(UserError), self.cr.savepoint():
                    request.with_user(user).write(vals)
        request.with_user(self.boss).action_approve()
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(self.boss).amount = 1     # gilirannya sudah lewat
        request.with_user(self.second).amount = 8_000_000

    def test_08_what_an_approver_never_changes(self):
        request = self.sent()
        mine, line = request.with_user(self.boss), request.product_line_ids
        for vals in ({'category_id': self.category.copy().id}, {'request_owner_id': self.boss.id}, {'partner_id': self.owner.partner_id.id}, {'name': 'Lain'},
                     {'product_line_ids': [(0, 0, {'product_id': self.board.id, 'quantity': 1})]}, {'product_line_ids': [(2, line.id)]},
                     {'adjust_asked': {}}, {'adjust_waiting': True}, {'adjust_by_id': self.boss.id}, {'amount': 1, 'name': 'Lain'}):
            with self.subTest(vals=vals), self.assertRaises(UserError), self.cr.savepoint():
                mine.write(vals)
        with self.assertRaises(UserError), self.cr.savepoint():
            mine.write({'product_line_ids': [(1, line.id, {'quantity': -5})]})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.Change.with_user(self.boss).create({'label': 'palsu'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.Request.with_user(self.owner).create({'category_id': self.category.id, 'adjust_asked': {'amount': {}}})

    def test_09_asked_values_are_not_readable(self):
        request = self.sent()
        for user in (self.owner, self.boss, self.officer):
            with self.assertRaises(AccessError):
                request.with_user(user).read(['adjust_asked'])

    # ------------------------------------------------------------------ beberapa penyetuju
    def test_10_lower_keeps_earlier_approval(self):
        self.both()
        request = self.sent()
        request.with_user(self.boss).action_approve()
        request.with_user(self.second).amount = 8_000_000
        request.with_user(self.second).action_approve()
        self.assertEqual((request.state, request.amount), ('approved', 8_000_000))

    def test_11_raise_or_swap_asks_again(self):
        self.both()
        self.category.adjust_mode = 'any'
        for vals in ({'amount': 9_900_000}, {'location': 'Jakarta'}):
            with self.subTest(vals=vals):
                request = self.sent(location='Bandung')
                request.with_user(self.boss).action_approve()
                second = request.with_user(self.second)
                second.write({**vals, 'adjust_note': 'Perlu'})
                second.action_approve()
                self.assertEqual(request.state, 'pending')
                self.assertTrue(request.with_user(self.boss).can_approve)
                self.assertIn(self.boss, request.activity_ids.user_id)
                request.with_user(self.boss).action_approve()
                self.assertEqual(request.state, 'approved')
                self.assertEqual(request.sudo().adjust_by_id, self.boss)

    def test_12_raise_after_a_cut_is_measured_from_the_last_decision(self):
        """Diminta 9, dipotong 6, dinaikkan 8: masih di bawah yang diminta, tetapi yang memotong ditanya lagi."""
        self.both()
        self.category.sequential = True
        request = self.sent()
        request.with_user(self.boss).amount = 6_000_000
        request.with_user(self.boss).action_approve()
        request.with_user(self.second).amount = 8_000_000
        request.with_user(self.second).action_approve()
        self.assertEqual(request.state, 'pending')
        self.assertTrue(request.with_user(self.boss).can_approve)

    # ------------------------------------------------------------------ menunggu pemohon
    def test_13_wait_for_the_owner(self):
        self.category.adjust_effect = 'confirm'
        request = self.sent()
        request.with_user(self.boss).amount = 7_000_000
        request.with_user(self.boss).action_approve()
        self.assertEqual((request.state, request.adjust_waiting), ('pending', True))
        self.assertTrue(request.with_user(self.owner).adjust_mine)
        self.assertIn(self.owner, request.activity_ids.user_id)
        with self.assertRaises(UserError), self.cr.savepoint():
            request.with_user(self.second).sudo().with_user(self.second).action_adjust_accept()
        request.with_user(self.owner).action_adjust_accept()
        self.assertEqual((request.state, request.adjust_waiting), ('approved', False))
        self.assertEqual(self.Change.search([('res_id', '=', request.id), ('res_model', '=', request._name)]).user_id, self.boss)
        self.assertNotIn(self.owner, request.activity_ids.user_id)

    def test_14_unchanged_does_not_wait(self):
        self.category.adjust_effect = 'confirm'
        request = self.sent()
        request.with_user(self.boss).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_15_owner_turns_it_down(self):
        self.category.adjust_effect = 'confirm'
        request = self.sent()
        request.with_user(self.boss).write({'amount': 7_000_000, 'product_line_ids': [(1, request.product_line_ids.id, {'quantity': 3, 'product_id': self.board.id})]})
        request.with_user(self.boss).action_approve()
        owner = request.with_user(self.owner)
        owner.action_cancel()
        self.assertFalse(request.adjust_waiting)
        owner.action_draft()
        self.assertEqual((request.amount, request.product_line_ids.quantity, request.product_line_ids.product_id), (9_000_000, 20, self.fan))
        owner.action_confirm()
        self.assertEqual(request.state, 'pending')
        self.assertFalse(request.adjust_changed)

    # ------------------------------------------------------------------ jalur lain
    def test_16_forced_approval_refuses_changes(self):
        request = self.sent()
        request.with_user(self.boss).amount = 1_000
        with self.assertRaisesRegex(UserError, 'disetujui paksa'), self.cr.savepoint():
            request.with_user(self.officer).action_force_approve()

    def test_17_rfq_follows_what_was_approved(self):
        self.category.write({'create_rfq': True, 'has_partner': 'required'})
        vendor = self.env['res.partner'].create({'name': 'Pemasok Ubah'})
        request = self.sent(partner_id=vendor.id, product_line_ids=[(0, 0, {'product_id': self.fan.id, 'quantity': 20}), (0, 0, {'product_id': self.board.id, 'quantity': 5})])
        first, second = request.product_line_ids
        request.with_user(self.boss).write({'product_line_ids': [(1, first.id, {'quantity': 12}), (1, second.id, {'quantity': 0})]})
        request.with_user(self.boss).action_approve()
        self.assertEqual([(line.product_id, line.product_qty) for line in request.sudo().rfq_id.order_line], [(self.fan, 12)])

    def test_18_older_request_is_frozen_on_first_edit(self):
        request = self.sent()
        request.sudo().adjust_asked = False      # dikirim sebelum pembaruan ini
        request.with_user(self.boss).amount = 8_000_000
        self.assertTrue(request.adjust_changed)
        request.with_user(self.boss).action_approve()
        self.assertEqual(self.changes(request)['Nominal'][2], 'down')

    def test_19_delegate_may_change_too(self):
        self.category.allow_delegation = True
        request = self.sent()
        self.env['clickerp.approval.delegate'].with_user(self.boss).create({'request_id': request.id, 'user_id': self.second.id, 'reason': 'Cuti'}).action_delegate()
        request.with_user(self.second).amount = 8_000_000
        request.with_user(self.second).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_20_history_is_read_by_those_concerned(self):
        request = self.sent()
        request.with_user(self.boss).amount = 8_000_000
        request.with_user(self.boss).action_approve()
        row = self.Change.search([('res_id', '=', request.id), ('res_model', '=', request._name)])
        for user, seen in ((self.owner, True), (self.boss, True), (self.officer, True), (self.second, False)):
            self.assertEqual(bool(self.Change.with_user(user).search([('id', '=', row.id)])), seen, user.name)
        self.assertEqual(row.with_user(self.owner).action_open_document()['res_id'], request.id)
