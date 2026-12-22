from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

from .common import DossierCommon


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestDossierSecurity(DossierCommon):

    def test_ai_cannot_write_dossier_models(self):
        for model in ('pi.spec.attribute', 'pi.product.spec', 'pi.product.relation', 'pi.product.application', 'pi.product.faq', 'pi.spec.impact'):
            self.assertIn(model, WRITE_DENIED_MODELS, model)
        self.assertIn('pi_spec_revision', WRITE_DENIED_FIELDS['product.template'])
        self.assertIn('pi_dossier_score', WRITE_DENIED_FIELDS['product.template'])

    def test_company_rules_isolate_other_company(self):
        other_company = self.env['res.company'].create({'name': 'Perusahaan Lain Dossier'})
        outsider = self.env['res.users'].create({
            'name': 'dossier_outsider', 'login': 'dossier_outsider', 'company_id': other_company.id, 'company_ids': [(6, 0, other_company.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('clickerp_pi_core.group_pi_purchasing').id])]})
        product = self.make_air_product(company_id=self.company.id)
        spec = self.spec(product, self.attr_ip, value_enum='IP65')
        relation = self.env['pi.product.relation'].create({'from_tmpl_id': product.id, 'to_tmpl_id': self.make_product('B', company_id=self.company.id).id, 'type': 'accessory'})
        faq = self.env['pi.product.faq'].create({'product_tmpl_id': product.id, 'question': 'Q?', 'answer': 'A'})
        for record in (spec, relation, faq):
            self.assertFalse(record.with_user(outsider).with_company(other_company).search_count([('id', '=', record.id)]) if False else
                             self.env[record._name].with_user(outsider).search([('id', '=', record.id)]),
                             '%s milik perusahaan lain tidak boleh terlihat' % record._name)
            with self.assertRaises(AccessError):
                record.with_user(outsider).read(['create_date'])

    def test_sales_cannot_set_dossier_score_or_revision(self):
        product = self.make_air_product()
        with self.assertRaises(AccessError):
            product.with_user(self.admin_product).write({'pi_dossier_score': 100})
        with self.assertRaises(AccessError):
            product.with_user(self.admin_product).write({'pi_spec_revision': 50})
