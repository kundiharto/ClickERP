from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestApprovals(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        mk = lambda n, extra=(): Users.create({'name': n, 'login': n.lower().replace(' ', '_'),
                                               'email': n.lower().replace(' ', '_') + '@example.com',
                                               'group_ids': [(6, 0, [base, *extra])]})
        cls.owner = mk('Pemohon Ap')
        cls.a1 = mk('Approver Satu')
        cls.a2 = mk('Approver Dua')
        cls.a3 = mk('Approver Tiga')
        cls.officer = mk('Petugas Ap', [cls.env.ref('clickerp_approvals.group_approval_user').id])
        cls.cat = cls.env['clickerp.approval.category'].create({
            'name': 'Uji', 'has_amount': 'required', 'approval_minimum': 2,
            'approver_ids': [(0, 0, {'user_id': cls.a1.id, 'required': True}),
                             (0, 0, {'user_id': cls.a2.id}), (0, 0, {'user_id': cls.a3.id})],
        })

    def _req(self, **kw):
        vals = {'category_id': self.cat.id, 'request_owner_id': self.owner.id, 'amount': 1000}
        vals.update(kw)
        return self.env['clickerp.approval.request'].with_user(self.owner).create(vals)

    def test_01_defaults_and_submit(self):
        r = self._req()
        self.assertEqual(r.name, 'Uji')
        self.assertEqual(len(r.approver_ids), 3)
        self.assertEqual(r.approval_minimum, 2)
        r.action_confirm()
        self.assertEqual(r.state, 'pending')
        self.assertTrue(all(a.status == 'pending' for a in r.approver_ids))
        self.assertEqual(len(r.activity_ids), 3)

    def test_02_required_fields_and_approvers(self):
        r = self._req(amount=0)
        with self.assertRaises(UserError):
            r.action_confirm()
        r.amount = 5
        r.approver_ids = [(5, 0, 0)]
        with self.assertRaises(UserError):
            r.action_confirm()

    def test_03_minimum_and_required(self):
        r = self._req()
        r.action_confirm()
        r.with_user(self.a2).action_approve()
        r.with_user(self.a3).action_approve()
        self.assertEqual(r.state, 'pending', 'approver wajib (a1) belum setuju')
        r.with_user(self.a1).action_approve()
        self.assertEqual(r.state, 'approved')
        self.assertFalse(r.activity_ids)

    def test_04_refuse_and_withdraw(self):
        r = self._req()
        r.action_confirm()
        r.with_user(self.a2).action_refuse('Belum lengkap')
        self.assertEqual(r.state, 'refused')
        r.with_user(self.a2).action_withdraw()
        self.assertEqual(r.state, 'pending')
        with self.assertRaises(UserError):
            self.env['clickerp.approval.request'].browse(r.id).with_user(self.owner).action_approve()

    def test_05_force_and_access(self):
        r = self._req()
        r.action_confirm()
        with self.assertRaises(AccessError):
            r.with_user(self.a1).action_force_approve()
        r.with_user(self.officer).action_force_approve()
        self.assertEqual(r.state, 'approved')
        self.assertTrue(r.forced)
        with self.assertRaises(UserError):
            r.unlink()

    def test_06_cancel_and_redraft(self):
        r = self._req()
        r.action_confirm()
        r.action_cancel()
        self.assertEqual(r.state, 'cancel')
        r.action_draft()
        self.assertEqual(r.state, 'new')
        r.action_confirm()
        self.assertEqual(r.state, 'pending')

    def test_07_document_required(self):
        self.cat.has_document = 'required'
        r = self._req()
        with self.assertRaises(UserError):
            r.action_confirm()
        self.env['ir.attachment'].create({'name': 'a.txt', 'res_model': r._name, 'res_id': r.id, 'raw': b'x'})
        r.invalidate_recordset()
        r.action_confirm()
        self.assertEqual(r.state, 'pending')

    def test_08_visibility_and_edit_guard(self):
        r = self._req()
        r.action_confirm()
        Req = self.env['clickerp.approval.request']
        self.assertIn(r, Req.with_user(self.a1).search([]))
        outsider = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Orang Luar', 'login': 'luar_ap', 'email': 'luar@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.assertNotIn(r, Req.with_user(outsider).search([]))
        with self.assertRaises(AccessError):
            r.with_user(outsider).write({'amount': 1})
        for vals in ({'quantity': 1}, {'reference': 'x'}):      # tidak dipakai kategorinya, atau bukan untuk penyetuju
            with self.assertRaises(AccessError):
                r.with_user(self.a1).write(vals)

    def test_09_manager_approval_and_sequence(self):
        mgr_emp = self.env['hr.employee'].create({'name': 'Atasan', 'user_id': self.a1.id})
        self.env['hr.employee'].create({'name': 'Pemohon', 'user_id': self.owner.id, 'parent_id': mgr_emp.id})
        cat = self.env['clickerp.approval.category'].create({
            'name': 'Mgr', 'manager_approval': True, 'automated_sequence': True, 'sequence_code': 'MGR',
            'approver_ids': [(0, 0, {'user_id': self.a2.id})]})
        r = self.env['clickerp.approval.request'].with_user(self.owner).create({
            'category_id': cat.id, 'request_owner_id': self.owner.id})
        self.assertTrue(r.name.startswith('MGR/'))
        mgr_line = r.approver_ids.filtered(lambda a: a.user_id == self.a1)
        self.assertTrue(mgr_line.required)
        self.assertEqual(len(r.approver_ids), 2)

    def test_10_create_rfq(self):
        vendor = self.env['res.partner'].create({'name': 'Pemasok Uji'})
        prod = self.env['product.product'].create({'name': 'Barang Uji', 'type': 'consu'})
        cat = self.env['clickerp.approval.category'].create({
            'name': 'RFQ Uji', 'create_rfq': True, 'has_item': 'required', 'has_partner': 'required',
            'approver_ids': [(0, 0, {'user_id': self.a1.id, 'required': True})]})
        r = self.env['clickerp.approval.request'].with_user(self.owner).create({
            'category_id': cat.id, 'request_owner_id': self.owner.id, 'partner_id': vendor.id,
            'product_line_ids': [(0, 0, {'product_id': prod.id, 'quantity': 3})]})
        r.action_confirm()
        r.with_user(self.a1).action_approve()
        self.assertEqual(r.state, 'approved')
        self.assertTrue(r.rfq_id)
        rfq = r.rfq_id.sudo()
        self.assertEqual(rfq.order_line.product_qty, 3)
        self.assertEqual(rfq.partner_id, vendor)

    def test_11_counts_and_default_data(self):
        r = self._req()
        r.action_confirm()
        self.assertEqual(self.cat.with_user(self.a1).to_review_count, 1)
        self.assertEqual(self.cat.with_user(self.owner).my_pending_count, 1)
        self.assertTrue(self.env.ref('clickerp_approvals.category_rfq').create_rfq)

    def test_12_activity_done_approves(self):
        r = self._req()
        r.action_confirm()
        act = r.activity_ids.filtered(lambda a: a.user_id == self.a2)
        self.assertEqual(len(act), 1)
        act.with_user(self.a2).action_feedback(feedback='ok')
        self.assertEqual(r.approver_ids.filtered(lambda a: a.user_id == self.a2).status, 'approved')
        self.assertEqual(r.state, 'pending')

    def test_13_custom_properties(self):
        self.cat.request_properties_definition = [
            {'name': 'plat', 'string': 'Plat Nomor', 'type': 'char'}]
        r = self._req()
        r.request_properties = {'plat': 'B 1234 XY'}
        self.assertEqual(r.request_properties['plat'], 'B 1234 XY')
