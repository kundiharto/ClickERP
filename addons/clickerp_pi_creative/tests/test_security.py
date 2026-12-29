from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

from .common import CreativeCommon


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestSecurity(CreativeCommon):

    def test_ai_cannot_write_creative_models_or_state_fields(self):
        for model in ('pi.creative.request', 'pi.creative.brief', 'pi.catalog', 'pi.catalog.line', 'pi.creative.claim'):
            self.assertIn(model, WRITE_DENIED_MODELS)
        for field in ('pi_creative_state', 'pi_spec_stale', 'pi_offer_version_ids', 'pi_approved_by'):
            self.assertIn(field, WRITE_DENIED_FIELDS['clickerp.documents.document'])

    def test_request_state_and_approval_cannot_be_forged(self):
        product = self.make_product()
        request = self.make_request(product)
        for vals in ({'state': 'approved'}, {'revision_count': 0}, {'escalated': False}, {'commercial_dependency': 'none'}, {'offer_version_ids': [(5, 0, 0)]}):
            with self.assertRaises(AccessError):
                request.with_user(self.designer).write(vals)
        forged = self.env['pi.creative.request'].with_user(self.designer).create({'title': 'Palsu', 'product_ids': [(6, 0, product.ids)], 'state': 'delivered', 'revision_count': 9})
        self.assertEqual((forged.state, forged.revision_count), ('new', 0))

    def test_sales_can_request_but_not_run_the_studio(self):
        product = self.make_product()
        request = self.env['pi.creative.request'].with_user(self.sales).create({'title': 'Minta Brosur', 'product_ids': [(6, 0, product.ids)]})
        self.assertEqual(request.state, 'new')
        self.assertTrue(request.brief_id)
        with self.assertRaises(AccessError):
            self.env['pi.catalog'].with_user(self.sales).create({'title': 'x'})
        with self.assertRaises(AccessError):
            self.env['pi.asset.type'].with_user(self.sales).create({'name': 'x'})
        with self.assertRaises(AccessError):
            self.env['clickerp.documents.document'].with_user(self.sales).create({
                'name': 'x.pdf', 'folder_id': self.folder.id, 'pi_asset_type_id': self.type_brochure.id})

    def test_users_without_pi_cannot_read_creative_models(self):
        outsider = self.env['res.users'].create({'name': 'Luar', 'login': 'pc_outsider', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        request = self.make_request(self.make_product())
        try:
            seen = self.env['pi.creative.request'].with_user(outsider).search([])
        except AccessError:     # tanpa ClickPublish, karyawan lain tidak punya hak baca sama sekali
            seen = self.env['pi.creative.request']
        self.assertNotIn(request, seen, 'permintaan orang lain tidak terlihat')
        with self.assertRaises(AccessError):
            self.env['pi.catalog'].with_user(outsider).search([])

    def test_company_rule_isolates_requests(self):
        other = self.env['res.company'].create({'name': 'PT Lain Kreatif'})
        product = self.make_product()
        request = self.make_request(product)
        request.sudo().write({'company_id': other.id})
        self.env.invalidate_all()
        self.assertFalse(self.env['pi.creative.request'].with_user(self.designer).search([('id', '=', request.id)]))

    def test_decision_log_is_append_only_for_creative_decisions(self):
        product = self.make_product()
        self.approve_request_flow(self.make_request(product))
        decision = self.env['pi.decision'].search([('decision_type', '=', 'creative_approval')], limit=1)
        self.assertTrue(decision)
        with self.assertRaises(AccessError):
            decision.with_user(self.manager).write({'summary': 'diubah'})

    def test_closed_request_cannot_change_scope(self):
        product = self.make_product()
        request = self.make_request(product)
        self.approve_request_flow(request)
        with self.assertRaises(UserError):
            request.with_user(self.designer).write({'product_ids': [(5, 0, 0)]})
