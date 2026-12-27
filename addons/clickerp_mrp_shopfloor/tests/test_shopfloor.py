from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


class ShopFloorCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.product = env['product.product'].create({'name': 'Kursi SF', 'type': 'consu', 'is_storable': True})
        cls.comp = env['product.product'].create({'name': 'Kayu SF', 'type': 'consu', 'is_storable': True})
        cls.wc = env['mrp.workcenter'].create({'name': 'Perakitan SF'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.product.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.comp.id, 'product_qty': 2})],
            'operation_ids': [(0, 0, {'name': 'Rakit', 'workcenter_id': cls.wc.id, 'time_cycle_manual': 30})],
        })
        cls.op = cls.bom.operation_ids
        cls.step_check = env['clickerp.mrp.step'].create({'name': 'Pasang kaki', 'operation_id': cls.op.id, 'kind': 'checklist'})
        cls.step_measure = env['clickerp.mrp.step'].create({
            'name': 'Ukur tinggi', 'operation_id': cls.op.id, 'kind': 'measure', 'unit': 'cm',
            'norm': 45, 'tolerance_min': 44, 'tolerance_max': 46})
        cls.step_opt = env['clickerp.mrp.step'].create({
            'name': 'Foto akhir', 'operation_id': cls.op.id, 'kind': 'photo', 'required': False})
        cls.mo = env['mrp.production'].create({'product_id': cls.product.id, 'bom_id': cls.bom.id, 'product_qty': 4})
        cls.mo.action_confirm()
        cls.wo = cls.mo.workorder_ids
        cls.emp = env['hr.employee'].create({'name': 'Operator Satu', 'pin': '1234'})


@tagged('post_install', '-at_install', 'clickerp_mrp_shopfloor')
class TestShopFloor(ShopFloorCommon):

    def test_01_steps_created_and_card(self):
        d = self.wo.sf_detail()
        self.assertEqual(len(d['steps']), 3)
        self.assertEqual(d['steps_total'], 3)
        self.assertEqual(d['components'][0]['qty'], 8.0)
        data = self.env['mrp.workorder'].sf_load()
        self.assertIn(self.wo.id, [c['id'] for c in data['cards']])

    def test_02_wrong_pin_rejected(self):
        with self.assertRaises(UserError):
            self.wo.sf_start(self.emp.id, '0000')

    def test_03_start_records_operator_and_pause(self):
        d = self.wo.sf_start(self.emp.id, '1234')
        self.assertEqual(d['state'], 'progress')
        self.assertTrue(d['is_working'])
        self.assertEqual(d['operators'], ['Operator Satu'])
        d = self.wo.sf_pause()
        self.assertFalse(d['is_working'])

    def test_04_finish_requires_mandatory_steps(self):
        self.wo.sf_start()
        with self.assertRaises(UserError):
            self.wo.sf_finish()

    def test_05_measure_tolerance(self):
        d = self.wo.sf_detail()
        res = {s['kind']: s['id'] for s in d['steps']}
        d = self.wo.sf_step(res['measure'], 'done', value=50.0)
        self.assertEqual([s for s in d['steps'] if s['kind'] == 'measure'][0]['state'], 'fail')
        d = self.wo.sf_step(res['measure'], 'done', value=45.2)
        self.assertEqual([s for s in d['steps'] if s['kind'] == 'measure'][0]['state'], 'done')

    def test_06_required_step_cannot_be_skipped_optional_can(self):
        d = self.wo.sf_detail()
        res = {s['kind']: s['id'] for s in d['steps']}
        with self.assertRaises(UserError):
            self.wo.sf_step(res['checklist'], 'skip')
        d = self.wo.sf_step(res['photo'], 'skip')
        self.assertEqual([s for s in d['steps'] if s['kind'] == 'photo'][0]['state'], 'skipped')

    def test_07_full_flow_and_close_mo(self):
        d = self.wo.sf_start(self.emp.id, '1234')
        res = {s['kind']: s['id'] for s in d['steps']}
        self.wo.sf_step(res['checklist'], 'done')
        self.wo.sf_step(res['measure'], 'done', value=45)
        d = self.wo.sf_set_qty(4)
        self.assertEqual(d['qty_producing'], 4)
        d = self.wo.sf_finish()
        self.assertEqual(d['state'], 'done')
        self.assertTrue(d['can_close_mo'])
        self.wo.sf_close_mo()
        self.assertEqual(self.mo.state, 'done')

    def test_08_block_and_unblock(self):
        losses = self.env['mrp.workcenter.productivity.loss'].search([('loss_type', '!=', 'productive')])
        self.assertTrue(losses)
        self.wo.sf_start()
        d = self.wo.sf_block(losses[0].id, 'Mesin macet')
        self.assertIn('Mesin macet', d['blocked_reason'])
        self.assertFalse(d['is_working'])
        self.assertEqual(self.wc.working_state, 'blocked')
        d = self.wo.sf_unblock()
        self.assertEqual(d['blocked_reason'], '')
        with self.assertRaises(UserError):
            productive = self.env['mrp.workcenter.productivity.loss'].search([('loss_type', '=', 'productive')], limit=1)
            self.wo.sf_block(productive.id)

    def test_09_board_api(self):
        self.wo.sf_start(self.emp.id, '1234')
        board = self.env['mrp.workorder'].sf_board(employee_id=self.emp.id, only_ready=False)
        card = [c for c in board['cards'] if c['id'] == self.wo.id][0]
        self.assertTrue(card['board'] and card['mine'])
        self.assertEqual(len(card['steps']), 3)
        self.assertIn(self.mo.id, [m['id'] for m in board['overview']])
        mo = [m for m in board['overview'] if m['id'] == self.mo.id][0]
        self.assertEqual(mo['workorders'][0]['workcenter'], 'Perakitan SF')
        self.assertFalse(mo['can_close'])
        self.assertEqual(board['capabilities']['quality'], 'clickerp.quality.alert' in self.env)
        found = self.env['mrp.workorder'].sf_board(search='Kursi SF', only_ready=False)
        self.assertTrue(found['overview'])
        none = self.env['mrp.workorder'].sf_board(search='tidak-ada-xyz', only_ready=False)
        self.assertFalse(none['overview'])

    def test_10_log_note_and_maintenance(self):
        self.wo.sf_log_note('Cek mesin')
        self.assertTrue(self.mo.message_ids.filtered(lambda m: 'Cek mesin' in (m.body or '')))
        with self.assertRaises(UserError):
            self.wo.sf_log_note('  ')
        result = self.wo.sf_request_maintenance('Bearing berisik')
        self.assertTrue(self.env['maintenance.request'].browse(result['id']).exists())

    def test_11_add_workorder_component_byproduct(self):
        extra_wc = self.env['mrp.workcenter'].create({'name': 'Gudang Finishing SF'})
        wo_id = self.mo.sf_add_workorder('Pengemasan', extra_wc.id, 15)
        new_wo = self.env['mrp.workorder'].browse(wo_id)
        self.assertEqual(new_wo.production_id, self.mo)
        self.assertEqual(new_wo.duration_expected, 15)
        self.assertEqual(len(self.mo.workorder_ids), 2)
        extra = self.env['product.product'].create({'name': 'Lem SF', 'type': 'consu'})
        self.wo.sf_add_component(extra.id, 3)
        self.assertEqual(sum(self.mo.move_raw_ids.filtered(lambda m: m.product_id == extra).mapped('product_uom_qty')), 3)
        bp = self.env['product.product'].create({'name': 'Serbuk SF', 'type': 'consu'})
        self.wo.sf_add_byproduct(bp.id, 2)
        self.assertEqual(sum(self.mo.move_finished_ids.filtered(lambda m: m.product_id == bp).mapped('product_uom_qty')), 2)
        with self.assertRaises(UserError):
            self.wo.sf_add_byproduct(self.product.id, 1)
        with self.assertRaises(UserError):
            self.wo.sf_add_component(extra.id, 0)

    def test_12_modify_routing(self):
        other = self.env['mrp.workcenter'].create({'name': 'Mesin Lain SF'})
        self.wo.sf_modify_routing(other.id, 45)
        self.assertEqual(self.wo.workcenter_id, other)
        self.assertEqual(self.wo.duration_expected, 45)
        self.wo.sf_start()
        with self.assertRaises(UserError):
            self.wo.sf_modify_routing(self.wc.id, 10)

    def test_13_lot_registration(self):
        plain = self.env['product.product'].create({'name': 'Polos SF', 'type': 'consu'})
        pb = self.env['mrp.bom'].create({'product_tmpl_id': plain.product_tmpl_id.id, 'product_qty': 1, 'bom_line_ids': [(0, 0, {'product_id': self.comp.id, 'product_qty': 1})]})
        self.untracked_mo = self.env['mrp.production'].create({'product_id': plain.id, 'bom_id': pb.id, 'product_qty': 1})
        tracked = self.env['product.product'].create({'name': 'Kursi Berlot SF', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        bom = self.env['mrp.bom'].create({'product_tmpl_id': tracked.product_tmpl_id.id, 'product_qty': 1,
                                           'bom_line_ids': [(0, 0, {'product_id': self.comp.id, 'product_qty': 1})],
                                           'operation_ids': [(0, 0, {'name': 'Rakit', 'workcenter_id': self.wc.id, 'time_cycle_manual': 5})]})
        mo = self.env['mrp.production'].create({'product_id': tracked.id, 'bom_id': bom.id, 'product_qty': 2})
        mo.action_confirm()
        with self.assertRaises(UserError):
            mo.sf_register_lots(['A', 'B'])
        self.assertEqual(mo.sf_register_lots(['LOT-SF-1']), ['LOT-SF-1'])
        self.assertEqual(mo.lot_producing_ids.name, 'LOT-SF-1')
        with self.assertRaises(UserError):
            self.untracked_mo.sf_register_lots(['X'])    # produk tidak dilacak

    def test_14_component_lot_registration(self):
        tracked = self.env['product.product'].create({'name': 'Kayu Berlot SF', 'type': 'consu', 'is_storable': True, 'tracking': 'lot'})
        self.env['mrp.bom.line'].create({'bom_id': self.bom.id, 'product_id': tracked.id, 'product_qty': 1})
        mo = self.env['mrp.production'].create({'product_id': self.product.id, 'bom_id': self.bom.id, 'product_qty': 1})
        mo.action_confirm()
        move = mo.move_raw_ids.filtered(lambda m: m.product_id == tracked)
        wo = mo.workorder_ids
        kayu9 = self.env['stock.lot'].create({'name': 'KAYU-9', 'product_id': tracked.id})
        self.env['stock.quant']._update_available_quantity(tracked, move.location_id, 1, lot_id=kayu9)
        wo.sf_register_component(move.id, 'KAYU-9', 1)
        self.assertEqual(move.move_line_ids.lot_id.name, 'KAYU-9')
        self.assertEqual(wo._sf_components()[-1]['lots'] or wo._sf_components()[0]['lots'], ['KAYU-9'])
        with self.assertRaises(UserError):
            wo.sf_register_component(mo.move_raw_ids.filtered(lambda m: m.product_id == self.comp).id, 'Z', 1)

    def test_15_barcode_and_product_search(self):
        self.product.barcode = 'SF-BARCODE-1'
        board = self.env['mrp.workorder'].sf_board(search='SF-BARCODE-1', only_ready=False)
        self.assertIn(self.mo.id, [m['id'] for m in board['overview']])
        board = self.env['mrp.workorder'].sf_board(search=self.wo.barcode, only_ready=False)
        self.assertIn(self.mo.id, [m['id'] for m in board['overview']])
        self.assertTrue(self.env['mrp.workorder'].sf_products('Kayu SF'))
        self.assertTrue(self.env['mrp.workorder'].sf_workcenters())
