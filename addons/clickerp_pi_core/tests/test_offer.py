from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_core')
class TestOffer(PiCommon):

    def test_submit_creates_approval_without_submitter_and_approval_activates(self):
        product = self.make_product()
        version = self.make_version(product, submit=True)
        request = version.approval_request_id
        self.assertEqual(version.state, 'in_review')
        self.assertNotIn(self.buyer, request.approver_ids.user_id)
        self.assertIn(self.pricer, request.approver_ids.user_id)
        request.with_user(self.pricer).action_approve()
        self.assertEqual(version.state, 'active')
        self.assertEqual(version.approved_by, self.pricer)
        self.assertEqual(version.offer_id.active_version_id, version)
        self.assertTrue(version._verify_hash())
        self.assertTrue(self.env['pi.decision'].search([('subject_model', '=', 'pi.offer.version'), ('subject_id', '=', version.id)]))

    def test_submitter_cannot_approve_own_price(self):
        both = self.env['res.users'].create({'name': 'dua', 'login': 'pi_both', 'group_ids': [(6, 0, [
            self.env.ref('base.group_user').id, self.env.ref('clickerp_pi_core.group_pi_purchasing').id,
            self.env.ref('clickerp_pi_core.group_pi_pricing_approver').id])]})
        product = self.make_product()
        offer = self.env['pi.offer'].with_user(both).create({'product_tmpl_id': product.id})
        version = self.env['pi.offer.version'].with_user(both).create({
            'offer_id': offer.id, 'selling_price': 10, 'valid_until_date': (self.now + timedelta(days=30)).date()})
        version.action_submit()
        self.assertNotIn(both, version.approval_request_id.approver_ids.user_id)

    def test_forced_approval_by_officer_is_rejected(self):
        officer = self.env['res.users'].create({'name': 'petugas', 'login': 'pi_officer', 'group_ids': [(6, 0, [
            self.env.ref('base.group_user').id, self.env.ref('clickerp_approvals.group_approval_user').id])]})
        version = self.make_version(self.make_product(), submit=True)
        with self.assertRaises(UserError):
            version.approval_request_id.with_user(officer).action_force_approve()

    def test_non_pricing_approver_cannot_complete_approval(self):
        version = self.make_version(self.make_product(), submit=True)
        request = version.approval_request_id
        request.sudo().approver_ids.filtered(lambda a: a.user_id == self.pricer).write({'status': 'approved'})
        request.sudo().approver_ids = [(0, 0, {'user_id': self.tech.id, 'status': 'pending'})]
        request.sudo().approver_ids.filtered(lambda a: a.user_id != self.tech).write({'status': 'approved'})
        with self.assertRaises(UserError):
            request.with_user(self.tech).action_approve()
        self.assertEqual(version.state, 'in_review')

    def test_refusal_returns_to_draft(self):
        version = self.make_version(self.make_product(), submit=True)
        version.approval_request_id.with_user(self.pricer).action_refuse('Belum lengkap')
        self.assertEqual(version.state, 'draft')
        self.assertFalse(version.approval_request_id)

    def test_submit_requires_future_validity_and_price(self):
        product = self.make_product()
        version = self.make_version(product, extras=False)
        version.valid_until_date = False
        with self.assertRaises(UserError):
            version.action_submit()

    def test_approved_version_is_immutable(self):
        version = self.make_version(self.make_product(), approve=True)
        for user in (self.buyer, self.pricer, self.admin_product):
            with self.assertRaises(UserError):
                version.with_user(user).write({'selling_price': 1})
        with self.assertRaises(UserError):
            version.sudo().write({'selling_price': 1})
        with self.assertRaises(AccessError):
            version.sudo().write({'state': 'draft'})
        with self.assertRaises(AccessError):
            version.sudo().with_context(pi_internal=True).write({'state': 'draft'})  # konteks RPC tak bisa memalsukan token
        with self.assertRaises(UserError):
            version.sudo().unlink()
        validity = version.validity_ids.filtered(lambda v: v.kind == 'selling_price')
        with self.assertRaises(UserError):
            validity.sudo().write({'end_date': (self.now + timedelta(days=900)).date()})
        with self.assertRaises(UserError):
            validity.sudo().unlink()
        with self.assertRaises(UserError):
            self.env['pi.validity'].sudo().create({'kind': 'special_terms', 'target_model': 'pi.offer.version',
                                                   'target_id': version.id, 'end_date': self.now.date()})
        with self.assertRaises(UserError):
            self.env['pi.offer.version.tier'].with_user(self.buyer).create({'version_id': version.id, 'min_qty': 1, 'unit_price': 1})

    def test_renew_non_price_validity_on_approved_version(self):
        product = self.make_product()
        self.verify(product)
        version = self.make_version(product, approve=True)
        availability = self.shift(version, 'availability', -10, -1)
        self.assertEqual(self.evaluate(product)['status'], 'conditional')
        wizard = self.env['pi.validity.renew'].with_user(self.buyer).create(
            {'validity_id': availability.id, 'end_date': (self.now + timedelta(days=7)).date()})
        wizard.action_renew()
        self.assertEqual(self.evaluate(product)['status'], 'eligible')
        self.assertTrue(version._verify_hash())
        price = version.validity_ids.filtered(lambda v: v.kind == 'selling_price')
        with self.assertRaises(UserError):
            self.env['pi.validity.renew'].with_user(self.buyer).create(
                {'validity_id': price.id, 'end_date': self.now.date()}).action_renew()

    def test_new_revision_supersedes_atomically_single_active(self):
        product = self.make_product()
        first = self.make_version(product, approve=True)
        second = self.make_version(product, price=1200, approve=True, extras=False)
        self.assertEqual(first.state, 'superseded')
        self.assertEqual(second.state, 'active')
        self.assertEqual(second.version_no, first.version_no + 1)
        self.assertEqual(second.offer_id.active_version_id, second)
        self.assertEqual(self.env['pi.offer.version'].search_count([('offer_id', '=', second.offer_id.id), ('state', '=', 'active')]), 1)

    def test_revision_copy_starts_as_draft_without_validity(self):
        version = self.make_version(self.make_product(), approve=True)
        action = version.with_user(self.buyer).action_new_revision()
        draft = self.env['pi.offer.version'].browse(action['res_id'])
        self.assertEqual(draft.state, 'draft')
        self.assertFalse(draft.validity_ids)
        self.assertEqual(draft.supersedes_id, version)

    def test_scheduled_version_does_not_replace_current_one(self):
        product = self.make_product()
        self.verify(product)
        first = self.make_version(product, approve=True)
        second = self.make_version(product, price=2000, extras=False,
                                   valid_from_date=(self.now + timedelta(days=10)).date())
        second.action_submit()
        second.approval_request_id.with_user(self.pricer).action_approve()
        self.assertEqual(second.state, 'approved')
        self.assertEqual(first.state, 'active')
        self.assertEqual(self.env['pi.commercial.service'].get_offer_version(product), first)
        self.assertEqual(self.env['pi.commercial.service'].get_offer_version(product, at=self.now + timedelta(days=12)), second)

    def test_offer_cannot_be_moved_to_another_product(self):
        version = self.make_version(self.make_product(), approve=True)
        other = self.make_product('Lain')
        with self.assertRaises(UserError):
            version.offer_id.with_user(self.buyer).write({'product_tmpl_id': other.id})
        with self.assertRaises(AccessError):
            version.offer_id.with_user(self.buyer).write({'active_version_id': False})

    def test_cancelled_approval_returns_version_to_draft(self):
        version = self.make_version(self.make_product(), submit=True)
        version.approval_request_id.with_user(self.buyer).action_cancel()
        self.assertEqual(version.state, 'draft')
        self.assertFalse(version.approval_request_id)

    def test_tier_price(self):
        version = self.make_version(self.make_product(), extras=False)
        self.env['pi.offer.version.tier'].with_user(self.buyer).create({'version_id': version.id, 'min_qty': 10, 'unit_price': 900})
        self.assertEqual(version._unit_price_for(1), 1000)
        self.assertEqual(version._unit_price_for(10), 900)

    def test_sales_cannot_see_cost(self):
        version = self.make_version(self.make_product(), approve=True)
        as_sales = version.with_user(self.sales)
        self.assertEqual(as_sales.selling_price, 1000)
        for name in ('purchase_cost', 'margin_pct', 'supplier_id', 'fx_rate'):
            self.assertNotIn(name, self.env['pi.offer.version'].with_user(self.sales).fields_get())
            with self.assertRaises(AccessError):
                as_sales.read([name])
        self.assertEqual(version.with_user(self.pricer).purchase_cost, 600)
        with self.assertRaises(AccessError):
            self.env['pi.offer.version'].with_user(self.sales).create({'offer_id': version.offer_id.id, 'selling_price': 1})

    def test_policy_cannot_lower_locked_requirement(self):
        Policy = self.env['pi.eligibility.policy'].with_user(self.governance)
        for code in ('R01', 'R02', 'R03', 'R04', 'R05', 'R06', 'R13', 'R14'):
            with self.assertRaises(ValidationError):
                Policy.create({'requirement_code': code, 'severity': 'warn'})
        Policy.create({'requirement_code': 'R07', 'severity': 'block'})
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            Policy.create({'requirement_code': 'R07', 'severity': 'warn'})
