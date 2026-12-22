from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import DossierCommon


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestImpact(DossierCommon):

    def make_order(self, product, confirm=False):
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': 1000})]})
        if confirm:
            order.action_confirm()
        return order

    def test_open_quotation_is_flagged_after_spec_change(self):
        product = self.make_air_product()
        draft = self.make_order(product)
        done = self.make_order(product, confirm=True)
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        impacts = self.env['pi.spec.impact'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(impacts.mapped('res_id'), [draft.id], 'hanya penawaran terbuka (draf/terkirim), bukan pesanan terkonfirmasi')
        self.assertEqual(impacts.state, 'open')
        self.assertIn('Spesifikasi produk', ' '.join(draft.message_ids.mapped('body')) or '')
        self.assertTrue(done)

    def test_flag_is_idempotent_and_can_be_acknowledged(self):
        product = self.make_air_product()
        self.make_order(product)
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.process_events()
        self.process_events()
        impact = self.env['pi.spec.impact'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(len(impact), 1)
        impact.with_user(self.sales).action_done()
        self.assertEqual(impact.state, 'done')
        self.assertEqual(impact.resolved_by, self.sales)
        spec = product.pi_spec_ids
        spec.write({'value_max': 40})
        self.process_events()
        self.assertEqual(self.env['pi.spec.impact'].search_count([('product_tmpl_id', '=', product.id)]), 2, 'revisi baru → penandaan baru')

    def test_quick_revisions_keep_one_open_flag_and_late_orders_are_not_flagged(self):
        product = self.make_air_product()
        early = self.make_order(product)
        spec = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        spec.write({'value_max': 31})
        late = self.make_order(product)   # dibuat setelah revisi: sudah memakai spesifikasi terbaru
        self.env.cr.execute("UPDATE sale_order_line SET create_date = create_date + interval '1 hour' WHERE order_id = %s", [late.id])
        self.env['sale.order.line'].invalidate_model(['create_date'])
        self.process_events()
        impacts = self.env['pi.spec.impact'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(impacts.mapped('res_id'), [early.id])
        self.assertEqual(impacts.revision, product.pi_spec_revision, 'revisi terbaru tercatat pada satu penandaan terbuka')
        self.assertTrue(late)

    def test_users_cannot_forge_impacts(self):
        product = self.make_air_product()
        with self.assertRaises(AccessError):
            self.env['pi.spec.impact'].with_user(self.sales).create({'product_tmpl_id': product.id, 'res_model': 'sale.order', 'res_id': 1})


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestInsights(DossierCommon):

    def rule(self, code):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        return next(r for r in RULES if r['code'] == code)['fn']

    def test_incomplete_dossier_and_open_impact_rules(self):
        product = self.make_air_product('Dossier Tipis', pi_brand=False, pi_model=False, description_sale=False)
        result = self.rule('pi_dossier_incomplete')(self.env)
        self.assertTrue(result, 'produk aktif berdossier < 50% dilaporkan')
        self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {
            'product_id': product.product_variant_id.id, 'product_uom_qty': 1, 'price_unit': 10})]})
        self.spec(product, self.attr_ip, value_enum='IP65')
        self.process_events()
        self.assertTrue(self.rule('pi_spec_impact_open')(self.env))
