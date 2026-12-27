from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_quality')
class TestQuality(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.product = env['product.product'].create({'name': 'Rak QC', 'type': 'consu', 'is_storable': True})
        cls.comp = env['product.product'].create({'name': 'Besi QC', 'type': 'consu', 'is_storable': True})
        cls.wc = env['mrp.workcenter'].create({'name': 'Las QC'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.product.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.comp.id, 'product_qty': 1})],
            'operation_ids': [(0, 0, {'name': 'Las', 'workcenter_id': cls.wc.id, 'time_cycle_manual': 10})],
        })
        cls.op = cls.bom.operation_ids
        cls.receipts = env['stock.picking.type'].search([('code', '=', 'incoming')], limit=1)
        cls.point_mo = env['clickerp.quality.point'].create({
            'title': 'Ukur lebar', 'test_type': 'measure', 'unit': 'cm', 'norm': 100,
            'tolerance_min': 99, 'tolerance_max': 101, 'operation_ids': [(6, 0, cls.op.ids)],
            'product_ids': [(6, 0, cls.product.ids)]})
        cls.point_in = env['clickerp.quality.point'].create({
            'title': 'Periksa kemasan', 'picking_type_ids': [(6, 0, cls.receipts.ids)], 'product_ids': [(6, 0, cls.comp.ids)]})

    def test_01_sequences(self):
        self.assertTrue(self.point_mo.name.startswith('QP'))

    def test_02_receipt_blocked_until_checked(self):
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.receipts.id,
            'location_id': self.env.ref('stock.stock_location_suppliers').id,
            'location_dest_id': self.receipts.default_location_dest_id.id,
            'move_ids': [(0, 0, {'product_id': self.comp.id, 'product_uom_qty': 5, 'location_id': self.env.ref('stock.stock_location_suppliers').id,
                                  'location_dest_id': self.receipts.default_location_dest_id.id, 'description_picking': 'x'})],
        })
        picking.action_confirm()
        self.assertEqual(len(picking.quality_check_ids), 1)
        self.assertEqual(picking.quality_pending_count, 1)
        with self.assertRaises(UserError):
            picking.button_validate()
        picking.quality_check_ids.do_pass()
        self.assertEqual(picking.quality_pending_count, 0)
        picking.move_ids.quantity = 5
        res = picking.button_validate()
        self.assertEqual(picking.state, 'done', res)

    def test_03_measure_pass_fail_alert(self):
        check = self.env['clickerp.quality.check'].create({
            'title': 'x', 'test_type': 'measure', 'norm': 100, 'tolerance_min': 99, 'tolerance_max': 101})
        check.do_measure(100.5)
        self.assertEqual(check.quality_state, 'pass')
        check.do_reset()
        check.do_measure(105)
        self.assertEqual(check.quality_state, 'fail')
        self.assertEqual(check.measure_success, 'fail')
        self.assertEqual(check.alert_count, 1)
        self.assertEqual(check.alert_ids.stage_id.name, 'Baru')
        with self.assertRaises(UserError):
            check.do_pass()

    def test_04_alert_stage_done_sets_date(self):
        check = self.env['clickerp.quality.check'].create({'title': 'y'})
        check.do_fail()
        alert = check.alert_ids
        alert.stage_id = self.env.ref('clickerp_quality.stage_alert_done')
        self.assertTrue(alert.date_close)

    def test_05_workorder_checks_in_shopfloor(self):
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        wo = mo.workorder_ids
        self.assertEqual(len(wo.quality_check_ids), 1)
        d = wo.sf_start()
        step = [s for s in d['steps'] if s['source'] == 'quality'][0]
        self.assertEqual(step['kind'], 'measure')
        with self.assertRaises(UserError):
            wo.sf_finish()
        # nilai di luar toleransi: gagal, peringatan dibuat, tapi work order boleh dilanjutkan; barangnya ditahan saat order diselesaikan
        d = wo.sf_step(step['id'], 'done', value=120)
        self.assertEqual([s for s in d['steps'] if s['source'] == 'quality'][0]['state'], 'fail')
        self.assertEqual(wo.quality_check_ids.alert_count, 1)
        d = wo.sf_finish()
        self.assertEqual(d['state'], 'done')

    def test_06_point_product_filter(self):
        other = self.env['product.product'].create({'name': 'Lain', 'type': 'consu'})
        self.assertFalse(self.point_mo._matches_product(other))
        self.assertTrue(self.point_mo._matches_product(self.product))

    def test_06b_category_covers_children(self):
        """Memilih kategori induk mengenai anak dan cucunya, tidak kategori di sampingnya."""
        Category = self.env['product.category']
        parent = Category.create({'name': 'Alat QC'})
        child = Category.create({'name': 'Sensor QC', 'parent_id': parent.id})
        grandchild = Category.create({'name': 'Sensor Getar QC', 'parent_id': child.id})
        sibling = Category.create({'name': 'Suku Cadang QC'})
        products = {c: self.env['product.product'].create({'name': f'Produk {c.name}', 'type': 'consu', 'categ_id': c.id}) for c in (parent, child, grandchild, sibling)}
        point = self.env['clickerp.quality.point'].create({'title': 'Periksa segel', 'category_ids': [(6, 0, parent.ids)], 'operation_ids': [(6, 0, self.op.ids)]})
        self.assertEqual([point._matches_product(products[c]) for c in (parent, child, grandchild, sibling)], [True, True, True, False])
        self.assertEqual(point.product_count, 3)
        self.assertEqual(self.env['product.product'].search(point.action_view_products()['domain']), products[parent] | products[child] | products[grandchild])
        point.category_ids = child
        self.assertFalse(point._matches_product(products[parent]), 'kategori induknya sendiri tidak ikut')
        self.assertEqual(point.product_count, 2)
        point.write({'category_ids': [(5, 0)], 'product_ids': [(6, 0, products[sibling].ids)]})
        self.assertEqual(point.product_count, 1)

    def test_06c_child_category_held_at_receipt(self):
        parent = self.env['product.category'].create({'name': 'Alat Terima QC'})
        child = self.env['product.category'].create({'name': 'Sensor Terima QC', 'parent_id': parent.id})
        product = self.env['product.product'].create({'name': 'Sensor Diterima', 'type': 'consu', 'is_storable': True, 'categ_id': child.id})
        ptype = self.env['stock.picking.type'].search([('code', '=', 'incoming'), ('company_id', '=', self.env.company.id)], limit=1)
        self.env['clickerp.quality.point'].create({'title': 'Periksa saat terima', 'category_ids': [(6, 0, parent.ids)], 'picking_type_ids': [(6, 0, ptype.ids)]})
        src = self.env.ref('stock.stock_location_suppliers')
        picking = self.env['stock.picking'].create({
            'picking_type_id': ptype.id, 'location_id': src.id, 'location_dest_id': ptype.default_location_dest_id.id,
            'move_ids': [(0, 0, {'product_id': product.id, 'product_uom_qty': 1, 'uom_id': product.uom_id.id, 'location_id': src.id,
                                 'location_dest_id': ptype.default_location_dest_id.id, 'description_picking': 'x'})]})
        picking.action_confirm()
        self.assertEqual(picking.quality_check_ids.title, 'Periksa saat terima')
        with self.assertRaisesRegex(UserError, 'Periksa saat terima'):
            picking.button_validate()

    def test_07_alert_from_shopfloor(self):
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        wo = mo.workorder_ids
        self.assertTrue(self.env['mrp.workorder'].sf_capabilities()['quality'])
        alert = self.env['clickerp.quality.alert'].browse(wo.sf_create_alert('Retak di sambungan'))
        self.assertEqual(alert.workorder_id, wo)
        self.assertIn('Retak', alert.description)

    def test_08_required_check_holds_production(self):
        """Pemeriksaan wajib pada operasi menahan order produksi dan work order, bukan hanya Shop Floor."""
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        self.assertEqual(mo.quality_pending_count, 1)
        with self.assertRaisesRegex(UserError, 'Ukur lebar'):
            mo.button_mark_done()
        with self.assertRaisesRegex(UserError, 'Ukur lebar'):
            mo.workorder_ids.button_finish()
        self.assertNotEqual(mo.state, 'done')
        mo.workorder_ids.quality_check_ids.do_measure(100)
        self.assertEqual(mo.quality_pending_count, 0)
        mo.with_context(skip_consumption=True).button_mark_done()
        self.assertEqual(mo.state, 'done')

    def test_09_point_added_after_confirm_and_failed_check(self):
        """Titik kontrol yang dibuat setelah order dikonfirmasi ikut menahan; hasil Gagal masuk karantina saat order diselesaikan."""
        self.point_mo.required = False
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        self.env['clickerp.quality.point'].create({'title': 'Periksa las', 'operation_ids': [(6, 0, self.op.ids)], 'product_ids': [(6, 0, self.product.ids)]})
        with self.assertRaisesRegex(UserError, 'Periksa las'):
            mo.button_mark_done()
        mo._quality_hold_checks().do_fail()
        action = mo.with_context(skip_consumption=True).button_mark_done()
        self.assertNotEqual(mo.state, 'done')
        self.env[action['res_model']].with_context(action['context']).browse(action['res_id']).action_quarantine()
        self.assertEqual((mo.state, mo.move_finished_ids.move_line_ids.location_dest_id), ('done', mo.picking_type_id.warehouse_id.quality_quarantine_id))

    def test_10_cancelled_workorder_does_not_hold(self):
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        mo.workorder_ids.action_cancel()
        self.assertFalse(mo._quality_hold_checks())
