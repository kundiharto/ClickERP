from ast import literal_eval
from datetime import timedelta

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_plm')
class TestEcoImpact(TransactionCase):
    """Order terbuka diputuskan sebelum resep berganti; yang sudah mulai dan pembelian tidak diubah sendiri."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.proposer = new_test_user(env, 'eco_pengusul', groups='mrp.group_mrp_manager')
        cls.approver = new_test_user(env, 'eco_penyetuju', groups='mrp.group_mrp_manager')
        cls.staff = new_test_user(env, 'eco_supervisor', groups='mrp.group_mrp_user')
        cls.done, cls.old, cls.new, cls.same = env['product.product'].create([{'name': name, 'type': 'consu', 'is_storable': True} for name in ('Rakitan', 'Bahan Lama', 'Bahan Baru', 'Baut')])
        cls.bom = env['mrp.bom'].create({'product_tmpl_id': cls.done.product_tmpl_id.id, 'product_qty': 1, 'bom_line_ids': [
            (0, 0, {'product_id': cls.old.id, 'product_qty': 2}), (0, 0, {'product_id': cls.same.id, 'product_qty': 1})]})
        cls.stage = env['clickerp.eco.stage'].search([('final', '=', True)], limit=1)
        cls.stage.approval_template_ids.user_ids = cls.proposer | cls.approver
        warehouse = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        for product in (cls.old, cls.new, cls.same):
            env['stock.quant']._update_available_quantity(product, warehouse.lot_stock_id, 100)

    def _order(self, qty=3, confirm=True, start=False):
        order = self.env['mrp.production'].create({'product_id': self.done.id, 'bom_id': self.bom.id, 'product_qty': qty})
        if confirm:
            order.action_confirm()
        if start:
            order.qty_producing = 1
            order.move_raw_ids.write({'quantity': 1, 'picked': True})
            self.assertEqual(order.state, 'progress')
        return order

    def _eco(self, approve=True, **vals):
        eco = self.env['clickerp.eco'].with_user(self.proposer).create(
            {'title': 'Ganti bahan', 'product_tmpl_id': self.done.product_tmpl_id.id, 'bom_id': self.bom.id, **vals})
        eco.action_new_revision()
        eco.new_bom_id.bom_line_ids.filtered(lambda l: l.product_id == self.old).product_id = self.new
        while not eco.stage_final:
            eco.action_next_stage()
        if approve:
            eco.approval_ids.with_user(self.approver).action_approve()
        return eco

    def _used(self, order):
        return {move.product_id: move.product_uom_qty for move in order.move_raw_ids if move.state != 'cancel'}

    def test_every_open_order_needs_a_decision(self):
        draft, confirmed, running = self._order(confirm=False), self._order(), self._order(start=True)
        finished = self._order()
        finished.action_cancel()
        eco = self._eco()
        self.assertEqual(set(eco.impact_ids.mapped('label')), set((draft | confirmed | running).mapped('name')))
        window = eco.action_apply()
        self.assertEqual((window['res_model'], window['target'], eco.state), ('clickerp.eco', 'new', 'progress'))
        self.assertTrue(self.bom.active)
        eco.action_impact_update()
        eco.action_apply()
        self.assertEqual(eco.state, 'done')
        for order in (draft, confirmed):
            self.assertEqual(order.bom_id, eco.new_bom_id)
            self.assertEqual(self._used(order), {self.new: 6, self.same: 3})
        self.assertEqual(running.bom_id, self.bom)
        self.assertIn(self.old, self._used(running), 'order yang sudah mulai tidak diubah')
        self.assertTrue(running.activity_ids.filtered(lambda a: 'Resep berubah' in (a.summary or '')))
        self.assertFalse(confirmed.activity_ids)
        with self.assertRaises(UserError):
            eco.impact_ids[0].decision = 'keep'

    def test_updated_order_can_still_be_finished(self):
        order = self._order()
        order.action_assign()
        eco = self._eco()
        eco.action_impact_update()
        eco.action_apply()
        order.action_assign()
        order.qty_producing = 3
        order._set_qty_producing()
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        self.assertEqual({m.product_id: m.quantity for m in order.move_raw_ids if m.state == 'done'}, {self.new: 6, self.same: 3})

    def test_kept_order_stays_and_choice_is_logged(self):
        order = self._order()
        eco = self._eco()
        eco.impact_ids.decision = 'keep'
        self.assertEqual((eco.impact_ids.user_id, bool(eco.impact_ids.date)), (self.proposer, True))
        self.assertTrue(any(order.name in (body or '') and 'Lanjut resep lama' in body for body in eco.message_ids.mapped('body')))
        eco.action_apply()
        self.assertEqual((order.bom_id, set(self._used(order))), (self.bom, {self.old, self.same}))
        self.assertTrue(any('resep lama' in (body or '') for body in order.message_ids.mapped('body')))

    def test_new_order_after_the_decision_is_asked_too(self):
        self._order()
        eco = self._eco()
        eco.action_impact_keep()
        late = self._order()
        self.assertEqual(eco.action_apply()['target'], 'new')
        self.assertEqual(eco.impact_ids.filtered(lambda r: not r.decision).label, late.name)

    def test_schedule_waits_for_the_decision(self):
        order = self._order()
        eco = self._eco(effectivity='date', effectivity_date=fields.Datetime.now() - timedelta(minutes=1))
        kind = self.env.ref('clickerp_plm.activity_eco_impact')
        for _twice in range(2):
            self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertNotEqual(eco.state, 'done')
        tasks = eco.sudo().activity_ids.filtered(lambda a: a.activity_type_id == kind)
        self.assertEqual((len(tasks), tasks.user_id), (1, self.proposer))
        eco.action_impact_update()
        self.assertFalse(tasks.exists())
        self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertEqual((eco.state, order.bom_id), ('done', eco.new_bom_id))

    def test_purchases_of_dropped_components(self):
        if 'purchase.order' not in self.env:
            self.skipTest('Pembelian tidak terpasang')
        buyer = new_test_user(self.env, 'eco_pembeli', groups='purchase.group_purchase_user')
        order = self.env['purchase.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Pemasok'}).id, 'user_id': buyer.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_qty': 5, 'price_unit': 1}) for product in (self.old, self.same)]})
        eco = self._eco()
        self.assertEqual((eco.impact_ids.product_id, eco.impact_ids.quantity), (self.old, 5))
        self.assertEqual(eco.sudo().impact_ids.action_open_document()['res_id'], order.id)
        eco.action_impact_update()
        eco.action_apply()
        self.assertEqual(order.activity_ids.user_id, buyer)
        self.assertEqual(sum(order.order_line.mapped('product_qty')), 10)

    def test_supervisor_sees_but_does_not_decide(self):
        self._order()
        eco = self._eco()
        row = eco.with_user(self.staff).impact_ids
        self.assertTrue(row.label)
        self.assertFalse(eco.with_user(self.staff).can_decide)
        with self.assertRaises(AccessError):
            row.write({'decision': 'keep'})
        with self.assertRaises(UserError):
            eco.impact_ids.write({'outcome': 'x'})

    def test_cancel_forgets_the_list(self):
        self._order()
        eco = self._eco()
        eco.action_cancel()
        self.assertFalse(eco.impact_ids)

    def test_proposer_does_not_approve_own_change(self):
        eco = self._eco(approve=False)
        todo = eco.sudo().activity_ids.user_id
        self.assertEqual(todo, self.approver)
        with self.assertRaisesRegex(UserError, 'eco_penyetuju'):
            eco.approval_ids.action_approve()
        eco.approval_ids.with_user(self.approver).action_approve()
        self.assertTrue(eco.can_apply)

    def test_only_approver_may_approve_own_change(self):
        self.stage.approval_template_ids.user_ids = self.proposer
        eco = self._eco(approve=False)
        self.assertEqual(eco.sudo().activity_ids.user_id, self.proposer)
        eco.approval_ids.action_approve()
        self.assertTrue(eco.can_apply)

    def test_approver_without_access_does_not_count(self):
        """Penyetuju yang ditunjuk tetapi tidak bisa membuka ECO tidak membuat usulannya buntu."""
        outsider = new_test_user(self.env, 'eco_luar', groups='base.group_user')
        self.stage.approval_template_ids.user_ids = self.proposer | outsider
        self.assertFalse(self.env['clickerp.eco'].new({'stage_id': self.stage.id, 'state': 'draft'}).approver_note, 'masih ada satu yang bisa')
        eco = self._eco(approve=False)
        eco.approval_ids.action_approve()
        self.assertTrue(eco.can_apply)

    def test_only_people_who_can_open_an_eco_are_offered(self):
        outsider = new_test_user(self.env, 'eco_luar2', groups='base.group_user')
        template = self.stage.approval_template_ids
        arch = etree.fromstring(self.env['clickerp.eco.stage'].get_view(self.env.ref('clickerp_plm.view_eco_stage_form').id, 'form')['arch'])
        offered = self.env['res.users'].search(literal_eval(arch.xpath("//field[@name='user_ids']")[0].get('domain')))
        template.user_ids = outsider
        template.invalidate_recordset()
        self.assertEqual(template.user_ids, outsider, 'yang terlanjur dipilih tetap terbaca, supaya persetujuannya tidak terbuka untuk semua')
        self.assertIn(self.approver, offered)
        self.assertNotIn(outsider, offered)

    def test_blocked_stage_is_told_before_it_is_reached(self):
        """Penyetuju yang kehilangan haknya disebut sejak ECO masih draf, dan ia tidak diberi tugas yang tidak bisa dibukanya."""
        outsider = new_test_user(self.env, 'eco_luar3', groups='base.group_user', name='Penyetuju Pindah')
        self.stage.approval_template_ids.user_ids = outsider
        first = self.env['clickerp.eco.stage'].search([], limit=1)
        draft = self.env['clickerp.eco'].with_user(self.staff).new({'stage_id': first.id, 'state': 'draft'})
        self.assertIn('Penyetuju Pindah', draft.approver_note)
        eco = self._eco(approve=False)
        self.assertIn('Penyetuju Pindah', eco.approver_note)
        self.assertNotIn(outsider, eco.sudo().activity_ids.user_id)
        outsider.sudo().group_ids += self.env.ref('mrp.group_mrp_user')
        eco.invalidate_recordset()
        self.assertFalse(eco.approver_note)
