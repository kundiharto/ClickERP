from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import PublishCommon


@tagged('post_install', '-at_install', 'clickerp_publish')
class TestPolicy(PublishCommon):

    def test_managers_change_it_and_others_do_not(self):
        for user in (self.manager, self.editor):
            action = self.env.ref('clickerp_publish.action_policy').with_user(user).run()
            with Form(self.env['clickerp.publish.policy'].with_user(user).browse(action['res_id'])) as form:
                with form.service_ids.edit(0) as line:
                    line.days = 9
                    line.user_id = self.writer
                form.need_datasheet = True
            self.assertEqual(self.policy.service_ids[0].days, 9)
        for user in (self.designer, self.writer, self.sales, self.gudang):
            with self.assertRaises(AccessError):
                self.policy.with_user(user).write({'need_photo': False})
            with self.assertRaises(AccessError):
                self.line('graphic_design').with_user(user).write({'enabled': False})

    def test_code_cannot_be_swapped_and_person_must_belong(self):
        with self.assertRaises(AccessError):
            self.line('graphic_design').with_user(self.manager).write({'code': 'web_listing'})
        other = self.env['res.company'].create({'name': 'PT Lain Pengaturan'})
        stranger = new_test_user(self.env, 'pb_asing', 'base.group_user', company_id=other.id, company_ids=[(6, 0, other.ids)])
        with self.assertRaises(ValidationError):
            self.line('graphic_design').user_id = stranger

    def test_each_company_has_one_and_cannot_see_the_other(self):
        other = self.env['res.company'].create({'name': 'PT Lain Aturan'})
        policy = self.env['clickerp.publish.policy']._for(other)
        self.assertNotEqual(policy, self.policy)
        self.assertEqual(self.env['clickerp.publish.policy']._for(other), policy)
        self.assertEqual(self.env['clickerp.publish.policy'].with_user(self.manager).search([]), self.policy)
        self.assertFalse(self.env['clickerp.publish.service'].with_user(self.gudang).search([('company_id', '=', other.id)]))
