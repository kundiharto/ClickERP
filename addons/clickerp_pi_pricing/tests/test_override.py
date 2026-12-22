from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import M, PricingCommon

REASON = {'reason_code': 'competitor', 'reason_note': 'Pesaing lebih murah', 'competitor_ref': 'Q-88'}


@tagged('post_install', '-at_install', 'clickerp_pi_pricing')
class TestOverride(PricingCommon):

    def below(self, price=11.8 * M, **kw):
        """Lantai 12,1 jt; 11,8 jt = selisih 2,5% (tingkat 1) dan masih untung."""
        product = self.ready_product()
        self.sheet(product)
        line = self.line(product, selected_unit_price=price, **kw)
        self.assertEqual(line.pricing_status, 'below_floor_pending_approval')
        return line

    def ask(self, line, **values):
        line.with_user(self.sales).request_price_override({**REASON, **values})
        return line.sudo().price_override_id

    def test_full_flow(self):
        line = self.below(qty=2)   # draf di bawah lantai tetap tersimpan
        with self.assertRaisesRegex(UserError, 'Ajukan Override Approval'):
            self.quote(line.inquiry_id)
        override = self.ask(line)
        self.assertEqual((override.state, override.approver_role_required, override.gap_amount), ('pending', 'l1', 300_000))
        self.assertAlmostEqual(override.projected_net_profit, (11.8 * M * 0.98 - 10 * M) * 2)
        with self.assertRaises(UserError):
            self.quote(line.inquiry_id)
        override.with_user(self.approver_l1).decide('approve', 'Pelanggan penting')
        self.assertEqual((override.state, override.decided_by, override.decision_note), ('approved', self.approver_l1, 'Pelanggan penting'))
        self.assertEqual(line.pricing_status, 'approved_override')
        decision = self.env['pi.decision'].search([('decision_type', '=', 'price_override'), ('subject_id', '=', override.id)])
        self.assertEqual(decision.outcome, 'approved')
        order = self.quote(line.inquiry_id)
        self.assertEqual((order.order_line.price_unit, order.order_line.pi_price_override_id), (11.8 * M, override))

    def test_lowering_price_invalidates(self):
        line = self.below()
        override = self.ask(line)
        override.with_user(self.approver_l1).decide('approve')
        line.selected_unit_price = 11.9 * M   # lebih tinggi dari yang disetujui: tetap sah
        self.assertEqual((override.state, line.pricing_status), ('approved', 'approved_override'))
        line.selected_unit_price = 11.7 * M
        self.assertEqual((override.state, line.pricing_status), ('invalidated', 'below_floor_pending_approval'))
        with self.assertRaises(UserError):
            self.quote(line.inquiry_id)

    def test_quantity_and_cost_change_invalidate(self):
        for change in (lambda l: l.write({'qty': 5}), lambda l: self.sheet(l.product_tmpl_id, cost=10.5 * M)):
            line = self.below()
            override = self.ask(line)
            override.with_user(self.approver_l1).decide('approve')
            change(line)
            self.assertEqual((override.state, line.pricing_status), ('invalidated', 'below_floor_pending_approval'))

    def test_change_while_pending_closes_the_request(self):
        line = self.below()
        override = self.ask(line)
        line.selected_unit_price = 11 * M
        self.assertEqual((override.state, override.approval_request_id.state), ('invalidated', 'cancel'))
        with self.assertRaises(UserError):
            override.with_user(self.approver_l1).decide('approve')
        self.assertNotEqual(self.ask(line), override)

    def test_no_self_approval(self):
        l2 = self.env.ref('clickerp_pi_pricing.group_pricing_approve_l2')
        self.sales.group_ids += l2
        override = self.ask(self.below())
        self.assertNotIn(self.sales, override.approval_request_id.approver_ids.user_id)
        with self.assertRaises(UserError):
            override.with_user(self.sales).decide('approve')
        self.assertEqual(override.state, 'pending')

    def test_tier_two(self):
        deep = self.ask(self.below(11 * M))   # 9% di bawah lantai
        loss = self.ask(self.below(9 * M))
        self.assertEqual((deep.approver_role_required, loss.approver_role_required), ('l2', 'l2'))
        self.assertLess(loss.projected_net_profit, 0)
        with self.assertRaises(UserError):
            deep.with_user(self.approver_l1).decide('approve')
        deep.with_user(self.pricer).decide('approve')
        self.assertEqual(deep.state, 'approved')

    def test_refusal_needs_a_note(self):
        line = self.below()
        override = self.ask(line)
        with self.assertRaises(UserError), self.cr.savepoint():
            override.with_user(self.approver_l1).decide('reject')
        override.with_user(self.approver_l1).decide('reject', 'Terlalu rendah')
        self.assertEqual((override.state, line.pricing_status), ('rejected', 'below_floor_pending_approval'))
        with self.assertRaises(UserError):
            override.approval_request_id.with_user(self.approver_l1).action_withdraw()
        with self.assertRaises(UserError):
            override.approval_request_id.with_user(self.sales).action_draft()

    def test_decide_from_the_approval_page(self):
        line = self.below()
        override = self.ask(line)
        request = override.approval_request_id.with_user(self.approver_l1)
        self.assertEqual((request.price_requested, request.price_decision_note), (11.8 * M, False))
        with self.assertRaises(UserError), self.cr.savepoint():
            request.action_refuse()
        request.price_decision_note = 'Setuju sekali ini'
        request.action_approve()
        self.assertEqual((override.state, override.decision_note), ('approved', 'Setuju sekali ini'))
        with self.assertRaises(AccessError):
            override.approval_request_id.with_user(self.sales).read(['price_net_profit'])

    def test_forced_approval_is_refused(self):
        override = self.ask(self.below())
        officer = self.tech
        officer.group_ids += self.env.ref('clickerp_approvals.group_approval_user')
        with self.assertRaises(UserError):
            override.approval_request_id.with_user(officer).action_force_approve()

    def test_open_inquiry_button_only_for_inquiry_readers(self):
        def shown(user):
            arch = self.env['pi.price.override'].with_user(user).get_view(view_type='form')['arch']
            return 'action_open_line' in arch
        self.assertTrue(shown(self.sales))
        self.assertFalse(shown(self.approver_l1))

    def test_sales_cannot_tamper(self):
        line = self.below()
        override = self.ask(line).with_user(self.sales)
        with self.assertRaises(AccessError):
            override.write({'state': 'approved'})
        with self.assertRaises(AccessError):
            override.with_context(pi_internal=True).write({'state': 'approved'})
        with self.assertRaises(AccessError):
            override.read(['projected_net_profit'])
        with self.assertRaises(UserError):
            line.write({'pricing_status': 'approved_override'})
        with self.assertRaises(AccessError):
            self.env['sale.order.line'].with_user(self.sales).create({'pi_price_override_id': override.id, 'name': 'x', 'display_type': 'line_note'})

    def test_override_passes_r14_only_while_it_matches(self):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'enforce')
        product = self.ready_product(approved=20 * M)
        self.sheet(product)
        line = self.line(product, selected_unit_price=19.5 * M)
        override = self.ask(line)
        override.with_user(self.approver_l1).decide('approve')
        order = self.quote(line.inquiry_id)
        sale_line = order.order_line
        self.assertEqual(sale_line.price_unit, 19.5 * M)
        self.assertNotIn('R14', self.codes(sale_line._pi_evaluate('confirm')))
        with self.assertRaises(UserError):
            sale_line.with_user(self.sales).write({'price_unit': 19 * M})
        copied = order.with_user(self.sales).copy
        with self.assertRaises(UserError):
            copied()   # salinan tidak membawa persetujuan

    def test_events_recalculate_open_lines(self):
        product = self.make_product()
        self.verify(product)
        line = self.line(product)
        self.assertEqual(line.pricing_status, 'pending_sourcing')
        self.make_version(product, price=5 * M, approve=True)
        self.process_events()
        self.assertGreater(line.selected_unit_price, 5 * M - 1)
        self.assertNotEqual(line.pricing_status, 'pending_sourcing')
