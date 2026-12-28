from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import J, KEYS, ControlCommon


@tagged('post_install', '-at_install', 'clickerp_finance_control')
class TestSettings(ControlCommon):

    def test_01_page_and_gates_are_one(self):
        gate = self.env.ref('clickerp_finance_control.gate_payment')
        self.control.write({'payment_on': True, 'payment_min': 7 * J})
        self.assertEqual((gate.active, gate.min_amount), (True, 7 * J))
        gate.min_amount = 9 * J
        self.env.invalidate_all()
        self.assertEqual(self.control.payment_min, 9 * J)
        self.assertIn('Pembayaran Satuan: mati → menyala', self.control.message_ids[0].body)

    def test_02_suggested(self):
        self.control.action_suggested()
        self.assertTrue(all(self.control[f'{key}_on'] for key in KEYS) and self.control.audit_on)
        self.assertEqual((self.control.payment_min, self.control.payment_days, self.control.credit_min), (10 * J, 1, 5 * J))
        self.assertTrue(self.env.company.restrictive_audit_trail)

    def test_03_needs_an_approver(self):
        self.category.approver_ids = [Command.clear()]
        self.env.invalidate_all()
        for call in (lambda: self.control.write({'payment_on': True}), self.control.action_suggested):
            with self.assertRaisesRegex(UserError, 'Penyetujunya belum diisi'):
                call()
        with self.assertRaises(ValidationError):
            self.control.payment_min = -1

    def test_04_who_may_change(self):
        control = self.control.with_user(self.payer)
        self.assertFalse(control.can_edit)
        control.read(['payment_on', 'approver_ids', 'credit_mode'])
        for call in (lambda: control.write({'payment_on': False}), control.action_suggested):
            with self.assertRaises(AccessError):
                call()
        with self.assertRaises(AccessError):
            self.control.with_user(new_test_user(self.env, 'staf.biasa', groups='base.group_user')).read(['payment_on'])
        admin = new_test_user(self.env, 'admin.kendali', groups='base.group_system')
        with Form(self.control.with_user(admin)) as form:
            form.entry_on = True
            form.entry_min = 3 * J
        self.assertEqual(self.control.entry_min, 3 * J)

    def test_05_second_company(self):
        company = self.env['res.company'].create({'name': 'Cabang Uji'})
        control = self.env['clickerp.finance.control'].create({'company_id': company.id})
        with self.assertRaises(UserError):
            control.payment_on = True
        control.write({'payment_min': 2 * J})
        category = control.category_id
        self.assertEqual(category.company_id, company)
        category.approver_ids = [Command.create({'user_id': self.boss.id})]
        control.payment_on = True
        self.assertFalse(self.control.payment_on)

    def test_06_audit_trail(self):
        self.control.audit_on = True
        payment = self.direct(3 * J)
        payment.action_post()
        self.flush_tracking() if hasattr(self, 'flush_tracking') else self.env.cr.precommit.run()
        payment.memo = 'Diubah'
        self.env.cr.precommit.run()
        tracked = self.env['mail.message'].search([('model', '=', 'account.payment'), ('res_id', '=', payment.id), ('message_type', '=', 'tracking')])
        self.assertTrue(tracked)
        with self.assertRaises(UserError):
            tracked.unlink()
        with self.assertRaises(UserError):
            payment.move_id.button_draft()
            payment.move_id.unlink()
        payment.action_draft() if payment.state != 'draft' else None
        payment.action_cancel()
        self.assertEqual((payment.state, payment.move_id.state), ('canceled', 'cancel'))
        draft = self.direct(1 * J)
        draft.memo = 'Batal'
        self.env.cr.precommit.run()
        draft.unlink()

    def test_07_open_from_menu(self):
        action = self.env['clickerp.finance.control'].with_user(self.payer).action_open_current()
        self.assertEqual(action['res_id'], self.control.id)
        self.assertEqual(self.control.action_open_credit()['res_model'], 'clickerp.sale.control')
        self.assertEqual(self.control.action_open_approvers()['res_id'], self.category.id)
