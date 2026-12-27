from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .test_quarantine import QuarantineCommon


@tagged('post_install', '-at_install', 'clickerp_quality', 'quality_units')
class TestUnits(QuarantineCommon):
    """Hasil uji per nomor seri: dibuat sekali per unit, diisi dalam satu tabel, yang gagal diputuskan satu per satu."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.device = cls.env['product.product'].create({'name': 'Transmitter Uji', 'type': 'consu', 'is_storable': True, 'tracking': 'serial'})
        cls.unit_point = cls.env['clickerp.quality.point'].create({
            'title': 'Uji tekanan', 'test_type': 'measure', 'tolerance_min': 9.8, 'tolerance_max': 10.2, 'unit': 'bar', 'check_scope': 'unit',
            'picking_type_ids': [Command.set((cls.warehouse.in_type_id | cls.warehouse.out_type_id).ids)], 'product_ids': [Command.set(cls.device.ids)]})

    def fill(self, picking, names, qty=1):
        picking.move_ids.move_line_ids.filtered(lambda l: not l.lot_name).unlink()
        picking.move_ids[:1].move_line_ids = [Command.create({'product_id': self.device.id, 'lot_name': name, 'quantity': qty, 'picking_id': picking.id,
                                                              'location_id': picking.location_id.id, 'location_dest_id': picking.location_dest_id.id}) for name in names]

    def receipt(self, count=20, **kw):
        picking = self.transfer(qty=count, product=self.device, **kw)
        self.assertFalse(picking.quality_check_ids, 'nomornya belum ada')
        self.fill(picking, [f'SN-{i:03d}' for i in range(1, count + 1)])
        return picking

    def test_70_one_row_per_serial(self):
        picking = self.receipt()
        self.assertEqual((len(picking.quality_check_ids), len(set(picking.quality_check_ids.mapped('serial')))), (20, 20))
        for _i in range(3):
            picking._create_quality_checks()
        picking.action_open_quality_checks()
        self.assertEqual(len(picking.quality_check_ids), 20)
        self.assertEqual(picking.quality_pending_count, 20)

    def test_71_table_to_validation(self):
        picking = self.receipt()
        checks = picking.quality_check_ids.sorted('serial')
        with self.assertRaisesRegex(UserError, 'dan 17 lainnya'):
            picking.button_validate()
        checks[:19].measure = 10
        checks[19].measure = 11
        self.assertEqual(checks.mapped('suggestion'), ['pass'] * 19 + ['fail'])
        self.assertEqual(set(checks.mapped('quality_state')), {'none'}, 'mengetik angka belum memutuskan hasil')
        action = picking.action_open_quality_checks()
        wizard = self.env['clickerp.quality.check'].with_user(self.keeper).with_context(action['context']).action_confirm_passed()
        wizard = self.env[wizard['res_model']].with_user(self.keeper).browse(wizard['res_id'])
        self.assertEqual((wizard.ready_ids, wizard.outside_ids, wizard.unmeasured_count), (checks[:19], checks[19], 0))
        wizard.action_confirm()
        self.assertEqual(checks.mapped('quality_state'), ['pass'] * 19 + ['none'])
        with self.assertRaises(UserError):
            checks[19].do_pass()
        checks[19].do_fail()
        self.assertIn('SN-020', checks[19].alert_ids.title)
        window = self.window(picking.button_validate())
        self.assertEqual(window.line_ids.mapped('lot_label'), ['SN-020'])
        window.action_quarantine()
        self.assertEqual((picking.state, self.at(self.stock, self.device), self.at(self.quarantine, self.device)), ('done', 19, 1))
        self.assertEqual(checks.mapped('lot_id.name'), checks.mapped('serial'))
        self.assertEqual(checks[19].alert_ids.lot_id.name, 'SN-020')

    def test_72_renamed_and_removed_serials(self):
        picking = self.receipt(4)
        done = picking.quality_check_ids.filtered(lambda c: c.serial == 'SN-001')
        done.do_measure(10)
        lines = {l.lot_name: l for l in picking.move_line_ids}
        lines['SN-002'].lot_name = 'SN-02B'
        lines['SN-003'].unlink()
        picking._create_quality_checks()
        self.assertEqual(sorted(picking.quality_check_ids.mapped('serial')), ['SN-001', 'SN-004', 'SN-02B'])
        lines['SN-001'].lot_name = 'SN-01B'
        self.assertEqual(done.exists().quality_state, 'pass', 'hasil yang sudah dicatat tidak dihapus')

    def test_73_sample(self):
        self.unit_point.write({'check_scope': 'sample', 'sample_percent': 25})
        picking = self.receipt(10)
        first = picking.quality_check_ids
        self.assertEqual(len(first), 3, 'dibulatkan ke atas')
        picking._create_quality_checks()
        self.assertEqual(picking.quality_check_ids, first)
        first.do_measure(10)
        self.fill(picking, ['SN-011', 'SN-012'])
        self.assertEqual((first.exists(), len(picking.quality_check_ids)), (first, 3))
        with self.assertRaises(ValidationError):
            self.unit_point.sample_percent = 0

    def test_74_partial_receipt(self):
        picking = self.receipt(4)
        for line in picking.move_line_ids:
            line.picked = line.lot_name in ('SN-001', 'SN-002')
        picking.quality_check_ids.filtered(lambda c: c.serial in ('SN-001', 'SN-002')).do_measure(10)
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(sorted(picking.quality_check_ids.mapped('serial')), ['SN-001', 'SN-002'])

    def test_75_delivery(self):
        for name in ('KRM-1', 'KRM-2'):
            lot = self.env['stock.lot'].create({'name': name, 'product_id': self.device.id})
            self.env['stock.quant']._update_available_quantity(self.device, self.stock, 1, lot_id=lot)
        picking = self.transfer(qty=2, kind='out_type_id', source=self.stock, dest=self.customer, product=self.device)
        picking.action_assign()
        self.assertEqual(sorted(picking.quality_check_ids.mapped('lot_id.name')), ['KRM-1', 'KRM-2'])

    def test_76_history(self):
        check = self.receipt(1).quality_check_ids.with_user(self.keeper)
        self.env.cr.precommit.run()
        before = len(check.message_ids)
        for value in (11, 10):
            check.measure = value
            self.env.flush_all()
            self.env.cr.precommit.run()
        self.assertEqual(len(check.message_ids), before + 2, 'setiap perubahan angka tercatat')
        with self.assertRaises(AccessError):
            check.write({'fail_action': 'release'})

    def test_77_untracked_product_stays_simple(self):
        self.unit_point.product_ids = [Command.link(self.product.id)]
        self.assertEqual(self.transfer().quality_check_ids.filtered(lambda c: c.point_id == self.unit_point).mapped('serial'), [False])

    def test_78_scope_changed_midway(self):
        self.unit_point.check_scope = 'product'
        picking = self.transfer(qty=2, product=self.device)
        self.assertEqual(len(picking.quality_check_ids), 1)
        self.unit_point.check_scope = 'unit'
        self.fill(picking, ['A-1', 'A-2'])
        self.assertEqual(sorted(picking.quality_check_ids.mapped('serial')), ['A-1', 'A-2'])

    def test_79_passfail_units(self):
        self.unit_point.write({'test_type': 'passfail'})
        picking = self.receipt(3)
        picking.quality_check_ids[0].do_fail()
        wizard = picking.quality_check_ids.with_user(self.keeper).action_confirm_passed()
        wizard = self.env[wizard['res_model']].with_user(self.keeper).browse(wizard['res_id'])
        self.assertEqual((wizard.ready_count, wizard.unmeasured_count), (2, 2))
        wizard.action_confirm()
        self.assertEqual(sorted(picking.quality_check_ids.mapped('quality_state')), ['fail', 'pass', 'pass'])
