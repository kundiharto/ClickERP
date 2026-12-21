from datetime import timedelta

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_core')
class TestEligibility(PiCommon):

    def setUp(self):
        super().setUp()
        self.set_mode('observe')

    def ready(self, **vals):
        product = self.make_product(**vals)
        self.verify(product)
        version = self.make_version(product, approve=True)
        return product, version

    def test_eligible_then_each_requirement(self):
        product, version = self.ready()
        result = self.evaluate(product)
        self.assertEqual((result['status'], self.codes(result)), ('eligible', set()))
        self.assertTrue(result['customer_quotation_max_valid_until'])
        for kind, code, status in (('supplier_quotation', 'R07', 'conditional'), ('purchase_cost', 'R08', 'conditional'),
                                   ('availability', 'R11', 'conditional'), ('lead_time', 'R12', 'conditional'),
                                   ('selling_price', 'R05', 'blocked'), ('product_offer', 'R06', 'blocked')):
            with self.subTest(code=code), self.env.cr.savepoint() as sp:
                self.shift(version, kind, -10, -1)
                result = self.evaluate(product)
                self.assertEqual((result['status'], self.codes(result)), (status, {code}))
                if status == 'conditional':
                    self.assertTrue(result['clauses'])
                sp.rollback()
                self.env.invalidate_all()

    def test_R01_R02(self):
        product, _version = self.ready()
        internal(product).write({'pi_state': 'discontinued'})
        self.assertEqual(self.codes(self.evaluate(product)), {'R01'})
        internal(product).write({'pi_state': 'active'})
        product.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'Recall'})
        result = self.evaluate(product)
        self.assertEqual((result['status'], self.codes(result)), ('blocked', {'R02'}))

    def test_R03_R04(self):
        product = self.make_product()
        self.assertEqual(self.evaluate(product)['status'], 'no_offer')
        version = self.make_version(product, approve=True)
        self.assertEqual(self.codes(self.evaluate(product)), {'R03'})
        self.verify(product)
        self.assertEqual(self.evaluate(product)['status'], 'eligible')
        version.approval_request_id.sudo().write({'state': 'cancel'})
        self.assertIn('R04', self.codes(self.evaluate(product)))

    def test_R09_R10_R15(self):
        product, version = self.ready()
        self.env['pi.eligibility.policy'].with_user(self.governance).create({'requirement_code': 'R09', 'severity': 'block'})
        self.assertEqual(self.evaluate(product)['status'], 'eligible', 'garansi 12 bulan sudah diisi')
        product2 = self.make_product('Tanpa Garansi')
        self.verify(product2)
        self.make_version(product2, approve=True, warranty_months=0)
        self.assertIn('R09', self.codes(self.evaluate(product2)))
        doc_type = self.env['pi.product.document.type'].create({'name': 'Sertifikat Kalibrasi', 'required': True})
        result = self.evaluate(product)
        self.assertEqual((result['status'], self.codes(result)), ('blocked', {'R10'}))
        folder = self.env['clickerp.documents.folder'].create({'name': 'Uji PI'})
        doc = self.env['clickerp.documents.document'].create({
            'name': 'Sertifikat', 'folder_id': folder.id, 'pi_document_type_id': doc_type.id,
            'res_model': 'product.template', 'res_id': product.id})
        self.assertIn('R10', self.codes(self.evaluate(product)), 'dokumen tanpa masa berlaku tidak cukup')
        self.env['pi.validity'].create({'kind': 'document', 'target_model': 'clickerp.documents.document', 'target_id': doc.id,
                                        'end_date': (self.now + timedelta(days=100)).date()})
        self.assertEqual(self.evaluate(product)['status'], 'eligible')
        product.write({'pi_brand': False, 'description_sale': False})
        self.assertEqual(self.codes(self.evaluate(product)), {'R15'})

    def test_R13_special_terms_only_when_used(self):
        product = self.make_product()
        self.verify(product)
        version = self.make_version(product, special_terms='Promo bundling')
        version.action_submit()
        version.approval_request_id.with_user(self.pricer).action_approve()
        result = self.evaluate(product)
        self.assertEqual((result['status'], self.codes(result)), ('blocked', {'R13'}))

    def test_R14_price_and_margin_floor(self):
        product, _version = self.ready()
        self.assertIn('R14', self.codes(self.evaluate(product, price=999.0)))
        self.assertNotIn('R14', self.codes(self.evaluate(product, price=1000.0)))
        self.env['pi.eligibility.policy'].with_user(self.governance).create(
            {'requirement_code': 'R14', 'severity': 'block', 'margin_floor_pct': 50})
        self.assertIn('R14', self.codes(self.evaluate(product)), 'biaya 600 dari harga 1000 = margin 40%')

    def test_category_policy_overrides_company_policy(self):
        product, version = self.ready()
        self.shift(version, 'availability', -10, -1)
        Policy = self.env['pi.eligibility.policy'].with_user(self.governance)
        Policy.create({'requirement_code': 'R11', 'severity': 'block'})
        self.assertEqual(self.evaluate(product)['status'], 'blocked')
        Policy.create({'requirement_code': 'R11', 'severity': 'ignore', 'category_id': product.categ_id.id or
                       self.env['product.category'].create({'name': 'Kat PI'}).id})
        if not product.categ_id:
            product.categ_id = self.env['product.category'].search([('name', '=', 'Kat PI')], limit=1)
        self.assertEqual(self.evaluate(product)['status'], 'eligible')

    def test_services_do_not_require_stock(self):
        product = self.make_product('Jasa Kalibrasi', type='service')
        self.verify(product)
        version = self.make_version(product, extras=False, offer_kind='service')
        version.action_submit()
        version.approval_request_id.with_user(self.pricer).action_approve()
        codes = self.codes(self.evaluate(product))
        self.assertNotIn('R11', codes)
        self.assertIn('R12', codes)

    def test_legacy_backfill_idempotent_conditional_then_blocked(self):
        product = self.make_product('Produk Lama')
        Service = self.env['pi.commercial.service']
        first = Service._backfill_legacy()
        self.assertGreaterEqual(first, 1)
        self.assertEqual(Service._backfill_legacy(), 0)
        result = self.evaluate(product)
        self.assertEqual((result['status'], self.codes(result)), ('conditional', {'LEGACY'}))
        self.assertEqual(product.list_price, 1000.0, 'data produk tidak diubah')
        version = self.env['pi.offer.version'].search([('product_tmpl_id', '=', product.id)])
        later = self.evaluate(product, at=version.legacy_deadline + timedelta(seconds=1))
        self.assertEqual(later['status'], 'blocked')
        product.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'x'})
        self.assertEqual(self.evaluate(product)['status'], 'blocked')

    def test_candidate_cannot_be_sold(self):
        product = self.make_product('Kandidat', pi_state='candidate')
        self.assertFalse(product.sale_ok)
        self.assertFalse(product.purchase_ok)
        with self.assertRaises(UserError):
            product.with_user(self.admin_product).write({'sale_ok': True})
        with self.assertRaises(UserError):
            product.write({'pi_state': 'active'})
        product.with_user(self.buyer).action_pi_submit_review()
        self.assertEqual(product.pi_state, 'under_review')
        with self.assertRaises(UserError):
            product.with_user(self.admin_product).action_pi_approve()
        self.verify(product)
        product.with_user(self.admin_product).action_pi_approve()
        self.assertTrue(product.sale_ok)
        product.with_user(self.admin_product).action_pi_activate()
        self.assertEqual(product.pi_state, 'active')

    def _order(self, product, price=1000.0, user=None):
        env = self.env if user is None else self.env(user=user)
        return env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': price})]})

    def _logs(self, order):
        return self.env['pi.eligibility.log'].search([('source_model', '=', 'sale.order.line'),
                                                      ('source_id', 'in', order.order_line.ids)])

    def test_observe_mode_only_logs(self):
        product = self.make_product('Tanpa Penawaran')
        order = self._order(product)
        self.assertEqual(self._logs(order).mapped('result'), ['no_offer'])
        self.assertTrue(self._logs(order).would_block)
        self.assertFalse(order.order_line.pi_clauses)
        order.order_line.write({'product_uom_qty': 2})
        self.assertEqual(len(self._logs(order)), 1, 'hasil yang sama tidak dicatat berulang')

    def test_eligible_line_is_not_logged(self):
        product, _version = self.ready()
        self.assertFalse(self._logs(self._order(product)))

    def test_warn_mode_adds_clause_and_note(self):
        product, version = self.ready()
        self.shift(version, 'availability', -10, -1)
        self.set_mode('warn')
        order = self._order(product)
        self.assertIn('ketersediaan', order.order_line.pi_clauses.lower())
        self.assertIn('R11', order.message_ids.filtered(lambda m: 'R11' in (m.body or ''))[:1].body)

    def test_enforce_mode_rejects_for_everyone(self):
        product = self.make_product('Tanpa Penawaran')
        self.set_mode('enforce')
        with self.assertRaises(UserError):
            self._order(product)
        with self.assertRaises(UserError):
            self.env['sale.order'].sudo().create({'partner_id': self.partner.id, 'order_line': [
                (0, 0, {'product_id': product.product_variant_id.id})]})
        order = self.env['sale.order'].create({'partner_id': self.partner.id})
        with self.assertRaises(UserError):
            self.env['sale.order.line'].create({'order_id': order.id, 'product_id': product.product_variant_id.id})
        good, _version = self.ready()
        self.assertTrue(self._order(good).order_line)

    def test_enforce_mode_rejects_price_below_approved(self):
        product, _version = self.ready()
        self.set_mode('enforce')
        order = self._order(product)
        with self.assertRaises(UserError):
            order.order_line.write({'price_unit': 500})
        with self.assertRaises(UserError):
            order.order_line.write({'discount': 10})

    def test_unknown_mode_falls_back_to_observe(self):
        self.set_mode('enforced')
        self.assertEqual(self.env['pi.commercial.service']._enforcement_mode(), 'observe')

    def test_revalidation_task_is_idempotent(self):
        product = self.make_product()
        Service = self.env['pi.commercial.service'].with_user(self.sales)
        first = Service.request_revalidation(product.with_user(self.sales), 'x')
        self.assertEqual(Service.request_revalidation(product.with_user(self.sales), 'y'), first)

    def test_validate_commercial_validity_lists_eight_kinds(self):
        product, _version = self.ready()
        rows = self.env['pi.commercial.service'].validate_commercial_validity(product)
        self.assertEqual(len({r['kind'] for r in rows}), 8)
