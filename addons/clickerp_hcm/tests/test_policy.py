from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import SQL

from .common import HcmCase


@tagged('post_install', '-at_install', 'clickerp_hcm')
class TestPolicy(HcmCase):

    def test_one_policy_per_company(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Uji Dua'})
        policy = self.env['hcm.policy']._for(other)
        self.assertEqual(policy, self.env['hcm.policy']._for(other))
        self.assertNotEqual(policy, self.policy)
        self.assertTrue(policy.onboarding_step_ids)

    def test_defaults_chosen_by_owner(self):
        policy = self.env['hcm.policy']._for(self.env['res.company'].create({'name': 'Perusahaan Uji Tiga'}))
        self.assertEqual(policy.pii_group_ids, self.env.ref('hr.group_hr_user'))
        self.assertEqual(policy.bank_group_ids, self.env.ref('hr.group_hr_manager') | self.env.ref('account.group_account_manager'))
        self.assertEqual((policy.asset_rule, policy.reminder_days), ('block', '60, 30, 7'))

    def test_setup_guide_edits_the_same_record(self):
        policy = self.policy.with_user(self.hr_manager)
        action = self.env['hcm.policy'].with_user(self.hr_manager)._open(setup=True)
        self.assertEqual((action['res_id'], action['target']), (self.policy.id, 'new'))
        keys = policy._step_keys()
        for key in keys:
            self.assertEqual(policy.setup_step, key)
            action = policy.action_next()
        self.assertEqual(policy.setup_step, keys[-1])
        self.assertIn('60, 30, 7', policy.setup_summary)
        policy.action_finish_setup()
        self.assertTrue(policy.setup_done)
        policy.action_open_setup()
        self.assertEqual(policy.setup_step, keys[0])

    def test_setup_view_has_a_section_for_every_step(self):
        arch = self.env['hcm.policy'].get_view(self.env.ref('clickerp_hcm.view_policy_setup').id, 'form')['arch']
        for key in self.policy._step_keys():
            self.assertIn(f"setup_step != '{key}'", arch)

    def test_only_manager_changes_policy(self):
        with self.assertRaises(AccessError):
            self.policy.with_user(self.hr_user).reveal_reason = True
        with self.assertRaises(UserError):
            self.env['hcm.policy'].with_user(self.hr_user)._open()

    def test_values_are_validated(self):
        for vals in ({'reminder_days': 'enam puluh'}, {'reminder_days': ' '}, {'probation_days': '30;60'}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.policy.write(vals)
        with self.assertRaises(ValidationError):
            self.policy.write({'bank_group_ids': [(5,)], 'bank_user_ids': [(5,)]})

    def test_core_contract_notice_follows_policy(self):
        self.policy.reminder_days = '90, 14'
        self.assertEqual(self.company.contract_expiration_notice_period, 90)

    def test_capabilities(self):
        can = lambda what, user: self.env['hcm.policy']._can(what, self.company, user)
        self.assertTrue(can('view_sensitive_pii', self.hr_user))
        self.assertFalse(can('view_medical', self.hr_user))
        self.assertTrue(can('approve_bank_change', self.finance))
        self.assertFalse(can('view_sensitive_pii', self.finance))
        self.assertFalse(can('manage_core_hr', self.staff_user))

    def test_new_roles_reach_an_existing_policy(self):
        """Modul yang dipasang belakangan mengisi peran bawaannya, tetapi tidak menimpa pilihan perusahaan."""
        policy = self.env['hcm.policy']._for(self.env.company)
        table, column = policy._fields['pii_group_ids'].relation, policy._fields['pii_group_ids'].column1
        self.env.cr.execute(SQL('DELETE FROM %s WHERE %s = %s', SQL.identifier(table), SQL.identifier(column), policy.id))
        policy.invalidate_recordset()
        self.assertFalse(policy.pii_group_ids)
        policy._fill_new_roles('view_sensitive_pii')
        self.assertTrue(policy.pii_group_ids)
        chosen = self.env.ref('base.group_system')
        policy.pii_group_ids = chosen
        policy._fill_new_roles('view_sensitive_pii')
        self.assertEqual(policy.pii_group_ids, chosen)
