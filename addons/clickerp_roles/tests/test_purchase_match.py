from ast import literal_eval

from odoo.addons.clickerp_purchase_match.tests.common import MatchCommon
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged


@tagged('post_install', '-at_install', 'clickerp_roles', 'clickerp_purchase_match')
class TestPurchaseMatchException(MatchCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.match_policy = 'hold'
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, *groups):
            return Users.create({'name': login, 'login': login, 'email': f'{login}@example.com', 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                 'group_ids': [(6, 0, [cls.env.ref(g).id for g in groups])]})
        cls.accountant = user('akuntan_cocok', 'clickerp_roles.role_accountant')
        cls.boss = user('penyetuju_cocok', 'base.group_user')
        cls.officer = user('petugas_cocok', 'clickerp_roles.role_accountant', 'clickerp_approvals.group_approval_user')
        cls.gate = cls.env.ref('clickerp_roles.gate_bill_match').sudo()
        cls.category = cls.gate.category_id
        cls.category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': cls.boss.id, 'required': True})]

    def _held_bill(self):
        po = self._po((self.goods, 10, 100))
        return self._bill((po.order_line, 10, 100))

    def _request(self, bill, user=None):
        action = bill.with_user(user or self.accountant).action_request_approval()
        return self.env['clickerp.approval.request'].sudo().browse(action['res_id'])

    def test_01_exception_releases_the_payment(self):
        bill = self._held_bill()
        with self.assertRaises(UserError):
            bill.with_user(self.accountant).action_register_payment()
        request = self._request(bill)
        self.assertIn('Lebih 10', request.reason)
        self.assertIn(self.vendor.display_name, request.name)
        self.assertIn(bill.name, request.name)
        self.assertEqual((request.state, request.partner_id, request.amount), ('pending', self.vendor, 1000))
        self.assertTrue(bill.match_hold, 'mengajukan saja belum melepas tahanan')
        request.with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        self.assertEqual((request.state, bill.match_hold, bill.match_state), ('approved', False, 'mismatch'))
        guide = self.env['clickerp.guide.rule'].search([('code', '=', 'guide_match_mismatch')])
        self.assertFalse(bill.filtered_domain(literal_eval(guide.domain)), 'yang sudah dikecualikan tidak disuruh periksa ulang')
        self._pay(bill)
        self.assertIn(bill.payment_state, ('paid', 'in_payment'))

    def test_02_requester_cannot_approve(self):
        self.category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.boss.id}), (0, 0, {'user_id': self.officer.id})]
        bill = self._held_bill()
        request = self._request(bill, self.officer)
        for method in ('action_approve', 'action_force_approve'):
            with self.assertRaisesRegex(UserError, 'pengajunya sendiri'):
                getattr(request.with_user(self.officer), method)()
        self.assertEqual(request.state, 'pending')
        self.assertTrue(bill.match_hold)
        request.with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        self.assertFalse(bill.match_hold)

    def test_03_only_approver_cannot_request(self):
        self.category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.officer.id, 'required': True})]
        with self.assertRaisesRegex(UserError, 'rekan lain'):
            self._request(self._held_bill(), self.officer)
        self.category.approver_ids = [(5, 0, 0)]
        with self.assertRaisesRegex(UserError, 'belum diisi'):
            self._request(self._held_bill())

    def test_03b_superior_decides_for_an_approver(self):
        """Satu-satunya penyetuju yang mengajukan: pengecualiannya naik ke atasannya, bukan buntu."""
        self.category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.officer.id, 'required': True})]
        head = self.env['hr.employee'].sudo().create({'name': 'Atasan', 'user_id': self.boss.id})
        self.env['hr.employee'].sudo().create({'name': 'Petugas', 'user_id': self.officer.id, 'parent_id': head.id})
        bill = self._held_bill()
        request = self._request(bill, self.officer)
        self.assertEqual(request.sudo().approver_ids.user_id, self.boss)
        request.with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        self.assertFalse(bill.match_hold)

    def test_03c_without_a_gate(self):
        bill = self._held_bill()
        self.gate.active = False
        with self.assertRaisesRegex(UserError, 'Belum ada gerbang'):
            self._request(bill)

    def test_04_changing_the_bill_voids_the_exception(self):
        bill = self._held_bill()
        self._request(bill).with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        self.assertFalse(bill.match_hold)
        bill.button_draft()
        bill.invoice_line_ids.price_unit = 150
        bill.action_post()
        bill.invalidate_recordset()
        self.assertTrue(bill.match_hold)
        self.assertEqual(self._request(bill).state, 'pending', 'bisa diajukan lagi')

    def test_05_changed_while_waiting(self):
        bill = self._held_bill()
        request = self._request(bill)
        bill.button_draft()
        bill.invoice_line_ids.quantity = 20
        bill.action_post()
        with self.assertRaisesRegex(UserError, 'berubah sejak diajukan'):
            request.with_user(self.boss).action_approve()
        request.with_user(self.boss).action_refuse('Belum lengkap')
        bill.invalidate_recordset()
        self.assertEqual((bill.approval_status, bill.match_hold), ('refused', True))

    def test_06_the_key_cannot_be_forged(self):
        bill = self._held_bill()
        with self.assertRaises(AccessError):
            bill.with_user(self.accountant).write({'match_approved_key': bill._match_key()})
        # Permintaan buatan sendiri di kategori lain tidak melepas tahanan
        other = self.env['clickerp.approval.category'].sudo().create({'name': 'Kategori longgar', 'approver_ids': [(0, 0, {'user_id': self.boss.id})]})
        Request, vals = self.env['clickerp.approval.request'].with_user(self.accountant), {'category_id': other.id, 'res_model': 'account.move', 'res_id': bill.id}
        with self.assertRaises(AccessError):
            Request.create(vals)
        fake = Request.sudo().create(vals)   # lapis kedua: kategorinya tetap diperiksa walau tertaut
        fake.action_confirm()
        fake.with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        self.assertTrue(bill.match_hold)

    def test_07_cancelled_approval_holds_again(self):
        bill = self._held_bill()
        request = self._request(bill)
        request.with_user(self.boss).action_approve()
        request.with_user(self.accountant).action_cancel()
        bill.invalidate_recordset()
        self.assertTrue(bill.match_hold)

    def test_08_minimum_amount(self):
        bill = self._held_bill()
        self.gate.min_amount = 5000
        bill.invalidate_recordset()
        self.assertFalse(bill.match_hold, 'di bawah nominal minimum tidak ditahan')

    def test_09_not_held_needs_no_exception(self):
        self.company.match_policy = 'flag'
        with self.assertRaisesRegex(UserError, 'tidak ditahan'):
            self._request(self._held_bill())

    def test_10_batch_is_held_too(self):
        """Dibayar saat kebijakan masih menandai, lalu dimasukkan ke batch setelah kebijakan menahan."""
        self.company.match_policy = 'flag'
        self.env['res.partner.bank'].create({'account_number': '5550007777', 'partner_id': self.vendor.id, 'bank_name': 'Bank Uji'})
        bill = self._held_bill()
        payment = self._pay(bill)
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        batch.export_format = 'csv'
        self.company.match_policy = 'hold'
        bill.invalidate_recordset()
        self.assertTrue(bill.match_hold, 'batch masih draf, uangnya masih bisa ditahan')
        for method in ('validate_batch', 'action_generate_file'):
            with self.assertRaisesRegex(UserError, bill.name):
                getattr(batch, method)()
        self.assertEqual(batch.state, 'draft')
        self._request(bill).with_user(self.boss).action_approve()
        bill.invalidate_recordset()
        batch.validate_batch()
        self.assertEqual(batch.state, 'sent')
        self.assertTrue(batch.export_file)

    def test_11_manual_reconciliation(self):
        bill = self._held_bill()
        advance = self.env['account.payment'].create({'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': self.vendor.id, 'amount': 1000})
        advance.outstanding_account_id = advance.outstanding_account_id or self.outbound_payment_method_line.payment_account_id
        advance.action_post()
        payable = (bill | advance.move_id).line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        self.assertEqual(len(payable), 2)
        with self.assertRaises(UserError):
            payable.action_clickerp_reconcile_selected()

    def test_12_roles_can_open_the_bill(self):
        bill = self._held_bill()
        for user in (self.accountant, self.officer):
            with Form(bill.with_user(user)) as form:
                self.assertEqual(form.match_state, 'mismatch')
        guides = self.env['clickerp.guide.rule'].search([('code', 'in', ('guide_match_hold', 'guide_move_unpaid'))])
        self.assertEqual(len(guides), 2)

    def test_13_one_order_button(self):
        arch = self.env['account.move'].with_user(self.accountant).get_view(self.env.ref('account.view_move_form').id, 'form')['arch']
        names = ('action_view_source_purchase_orders', 'action_match_open_orders')
        self.assertEqual([name for name in names if 'name="%s"' % name in arch], ['action_view_source_purchase_orders'])
