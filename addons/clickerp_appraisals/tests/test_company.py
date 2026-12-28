from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals')
class TestTemplateCompany(TransactionCase):

    def test_template_of_another_company_is_hidden(self):
        """Templat tanpa perusahaan dipakai bersama; templat milik perusahaan lain tidak terbaca."""
        other = self.env['res.company'].create({'name': 'Perusahaan Templat Lain'})
        shared, ours, theirs = templates = self.env['hr.appraisal.template'].create([
            {'name': 'Templat Uji', 'company_id': company} for company in (False, self.env.company.id, other.id)])
        user = new_test_user(self.env, 'templat_a', groups='base.group_user')
        Template = self.env['hr.appraisal.template'].with_user(user)
        self.assertEqual(Template.search([('id', 'in', templates.ids)]), shared | ours)
        with self.assertRaises(AccessError):
            Template.browse(theirs.id).read(['name'])
