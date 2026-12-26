from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from ..lib import vault as V
from .common import KEY_1, HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestBankChange(HcmCase):

    def request(self, user=None, number='1234567890', **vals):
        change = self.env['hcm.bank.change'].with_user(user or self.staff_user).create({'employee_id': self.staff.id, 'bank_name': 'Bank Contoh', 'account_number': number, 'holder_name': 'Karyawan Uji', **vals})
        change.action_submit()
        return change

    def test_two_people_change_an_account(self):
        change = self.request()
        self.assertEqual((change.state, change.account_number), ('pending_verification', '••••7890'))
        self.assertFalse(self.staff.bank_account_ids)
        self.assertIn(self.finance, change.sudo().activity_ids.user_id)
        self.assertNotIn(self.staff_user, change.sudo().activity_ids.user_id)
        change.with_user(self.finance).action_approve()
        account = self.staff.primary_bank_account_id
        self.assertEqual((account.account_number, account.bank_name, account.allow_out_payment), ('1234567890', 'Bank Contoh', True))
        self.assertFalse(change.sudo().activity_ids)
        actions = self.env['hcm.audit.log'].search([('employee_id', '=', self.staff.id)]).mapped('action')
        self.assertIn('request_bank_change', actions)
        self.assertIn('approve_bank_change', actions)
        self.assertNotIn('1234567890', account.display_name)

    def test_nobody_approves_their_own(self):
        change = self.request(self.hr_manager)
        with self.assertRaises(UserError):
            change.with_user(self.hr_manager).action_approve()
        self.staff_user.group_ids += self.env.ref('hr.group_hr_manager')
        with self.assertRaises(UserError):
            change.with_user(self.staff_user).action_approve()
        with self.assertRaises((AccessError, UserError)):
            change.with_user(self.hr_user).action_approve()
        self.assertEqual(change.state, 'pending_verification')
        change.with_user(self.finance).action_approve()
        with self.assertRaises(UserError):
            change.with_user(self.finance).action_approve()

    def test_status_and_content_cannot_be_written(self):
        change = self.request()
        for vals in ({'state': 'approved'}, {'account_number': '999999999'}, {'employee_id': self.other.id}):
            with self.assertRaises(UserError):
                change.with_user(self.hr_manager).write(vals)
        forged = self.env['hcm.bank.change'].with_user(self.hr_user).create({'employee_id': self.other.id, 'bank_name': 'Bank', 'account_number': '1234567', 'holder_name': 'A', 'state': 'approved'})
        self.assertEqual(forged.state, 'draft')
        with self.assertRaises(UserError):
            change.with_user(self.hr_manager).unlink()

    def test_reject_needs_a_reason_and_keeps_old_account(self):
        change = self.request().with_user(self.finance)
        with self.assertRaises(UserError):
            change.action_reject()
        change.refuse_reason = 'Nama pemilik berbeda'
        change.action_reject()
        self.assertEqual(change.state, 'rejected')
        self.assertFalse(self.staff.bank_account_ids)
        self.assertEqual(self.request().state, 'pending_verification', 'boleh mengajukan lagi')

    def test_direct_edit_is_closed(self):
        self.request().with_user(self.finance).action_approve()
        account = self.staff.primary_bank_account_id
        foreign = self.env['res.partner.bank'].create({'account_number': '55555555', 'partner_id': self.staff.work_contact_id.id})
        with self.assertRaises(UserError):
            self.staff.with_user(self.hr_manager).write({'bank_account_ids': [(6, 0, foreign.ids)]})
        with self.assertRaises(UserError):
            self.staff.with_user(self.hr_manager).with_context(hcm_bank_approved=True).write({'bank_account_ids': [(4, foreign.id)]})
        with self.assertRaises(UserError):
            account.with_user(self.hr_manager).account_number = '777777777'
        with self.assertRaises(UserError):
            self.staff_user.with_user(self.staff_user).write({'employee_bank_account_ids': [(6, 0, foreign.ids)]})
        self.staff.with_user(self.hr_manager).write({'bank_account_ids': [(6, 0, account.ids)]})
        self.policy.bank_dual = False
        self.staff.with_user(self.hr_manager).write({'bank_account_ids': [(6, 0, foreign.ids)]})
        self.assertEqual(self.staff.bank_account_ids, foreign)

    def test_linking_a_user_still_works(self):
        self.request().with_user(self.finance).action_approve()
        new_user = self.env['res.users'].create({'name': 'Akun Baru', 'login': 'hcm_akun_baru'})
        self.staff.with_user(self.hr_manager).user_id = new_user
        self.assertEqual(self.staff.primary_bank_account_id.partner_id, new_user.partner_id)

    def test_policy_switches(self):
        self.policy.bank_self = False
        with self.assertRaises(UserError):
            self.request()
        self.policy.write({'bank_self': True, 'bank_proof': True})
        with self.assertRaises(UserError):
            self.request()
        self.policy.write({'bank_proof': False, 'bank_dual': False})
        self.assertEqual(self.request().state, 'approved')

    def test_bad_number_and_privacy(self):
        with self.assertRaises(UserError):
            self.request(number='123')
        change = self.request()
        with self.assertRaises(AccessError):
            change.with_user(self.other_user).read(['bank_name'])
        with self.assertRaises(AccessError):
            self.env['hcm.bank.change'].with_user(self.other_user).create({'employee_id': self.staff.id, 'bank_name': 'B', 'account_number': '1234567', 'holder_name': 'x'})
        self.assertEqual(change.with_user(self.finance).hcm_reveal('account_number')['value'], '1234567890')

    def test_encrypted_like_other_data(self):
        self.keys(KEY_1)
        self.env['hcm.vault']._activate()
        change = self.request()
        self.assertTrue(V.is_token(self.column(change.sudo(), 'account_number')))
        change.with_user(self.finance).action_approve()
        self.assertEqual(self.staff.primary_bank_account_id.account_number, '1234567890')
