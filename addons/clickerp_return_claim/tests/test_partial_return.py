from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


@tagged('post_install', '-at_install', 'clickerp_return_claim', 'clickerp_partial_return')
class TestPartialReturn(AssetCommon):
    """Retur sebagian hanya memuat yang kembali, dan penggantinya langsung bisa divalidasi (RET-04)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        role = cls.env.ref('clickerp_roles.role_warehouse', raise_if_not_found=False)
        cls.keeper = new_test_user(cls.env, 'gudang_sebagian', 'clickerp_roles.role_warehouse' if role else 'base.group_user,stock.group_stock_user')
        cls.goods = cls.env['product.product'].create([{'name': name, 'type': 'consu', 'is_storable': True} for name in ('Kabel Uji', 'Adaptor Uji')])
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        for product in cls.goods:
            cls.env['stock.quant']._update_available_quantity(product, cls.warehouse.lot_stock_id, 10)

    def _done(self, kind='out_type_id', qty=2):
        operation = self.warehouse[kind]
        ends = (self.warehouse.lot_stock_id, self.env.ref('stock.stock_location_customers')) if kind == 'out_type_id' else (
            self.env.ref('stock.stock_location_suppliers'), self.warehouse.lot_stock_id)
        picking = self.env['stock.picking'].create({
            'picking_type_id': operation.id, 'partner_id': self.customer.id, 'location_id': ends[0].id, 'location_dest_id': ends[1].id,
            'move_ids': [(0, 0, {'product_id': p.id, 'product_uom_qty': qty, 'location_id': ends[0].id, 'location_dest_id': ends[1].id}) for p in self.goods]}).with_user(self.keeper)
        picking.action_confirm()
        picking.action_assign()
        picking.move_ids.write({'quantity': qty, 'picked': True})
        picking.button_validate()
        self.assertEqual(picking.state, 'done')
        return picking

    def _back(self, picking, **qty):
        back = picking.browse(picking.action_return()['res_id'])
        self.assertEqual((len(back.move_ids), sum(back.move_ids.mapped('product_uom_qty'))), (2, 0))
        for move in back.move_ids:
            move.product_uom_qty = qty.get(move.product_id.name.split()[0], 0)
        return back

    def test_one_of_two_goods_and_its_replacement(self):
        for kind in ('out_type_id', 'in_type_id'):
            with self.subTest(kind=kind):
                back = self._back(self._done(kind), Kabel=1)
                self.assertIs(back.action_confirm(), True, 'tidak ada jendela baris nol')
                self.assertEqual([(m.product_id, m.product_uom_qty) for m in back.move_ids], [(self.goods[0], 1)])
                self.assertIs(back.button_validate(), True)
                self.assertEqual(back.state, 'done')
                action = back.action_exchange()
                new = back.browse(action['res_id'])
                self.assertEqual((action['name'], new.move_ids.product_id, new.move_ids.product_uom_qty), ('Pengganti', self.goods[0], 1))
                self.assertIs(new.button_validate(), True)
                self.assertEqual((new.state, new.move_ids.quantity), ('done', 1))

    def test_validate_straight_from_the_draft(self):
        back = self._back(self._done(), Adaptor=2)
        self.assertIs(back.button_validate(), True)
        self.assertEqual((back.state, back.move_ids.product_id, back.move_ids.quantity), ('done', self.goods[1], 2))

    def test_old_return_with_empty_lines_gets_a_clean_replacement(self):
        """Retur lama yang baris nolnya telanjur dipertahankan."""
        back = self._back(self._done(), Kabel=1)
        back.move_ids._action_confirm(merge=False)
        self.assertEqual(len(back.move_ids), 2)
        back.move_ids.filtered(lambda m: m.product_uom_qty).write({'quantity': 1, 'picked': True})
        back.button_validate()
        new = back.browse(back.action_exchange()['res_id'])
        self.assertEqual(new.move_ids.product_id, self.goods[0])
        self.assertIs(new.button_validate(), True)

    def test_full_return_keeps_everything(self):
        back = self._back(self._done())
        back.action_return_all()
        back.button_validate()
        self.assertEqual((back.state, back.move_ids.mapped('quantity')), ('done', [2, 2]))
        new = back.browse(back.action_exchange()['res_id'])
        new.button_validate()
        self.assertEqual((new.state, len(new.move_ids)), ('done', 2))
        third = new.browse(new.action_return()['res_id'])      # pengganti pun bisa diretur, dengan semua barisnya tampil
        self.assertEqual(len(third.move_ids), 2)

    def test_nothing_filled_asks_for_the_quantity(self):
        back = self._back(self._done(), Kabel=1)
        back.action_clear_return()
        for method in ('action_confirm', 'button_validate'):
            with self.assertRaisesRegex(UserError, 'Kembalikan Semua'):
                getattr(back, method)()
        self.assertEqual((back.state, len(back.move_ids)), ('draft', 2), 'barisnya masih ada untuk diisi')
        back.action_cancel()
        self.assertEqual(back.state, 'cancel')

    def test_replacement_needs_something_returned(self):
        back = self._back(self._done(), Kabel=1)
        back.action_confirm()
        back.move_ids.quantity = 0
        with self.assertRaisesRegex(UserError, 'Belum ada barang yang kembali'):
            back.action_exchange()

    def test_ordinary_transfer_keeps_the_core_question(self):
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.warehouse.out_type_id.id, 'location_id': self.warehouse.lot_stock_id.id, 'location_dest_id': self.env.ref('stock.stock_location_customers').id,
            'move_ids': [(0, 0, {'product_id': p.id, 'product_uom_qty': qty, 'location_id': self.warehouse.lot_stock_id.id,
                                 'location_dest_id': self.env.ref('stock.stock_location_customers').id}) for p, qty in zip(self.goods, (1, 0))]})
        picking.action_confirm()
        self.assertEqual(len(picking.move_ids), 2)

    def test_button_is_indonesian(self):
        arch = etree.fromstring(self.env['stock.picking'].with_user(self.keeper).with_context(lang='id_ID').get_view(view_type='form')['arch'])
        self.assertEqual([b.get('string') for b in arch.iter('button') if b.get('name') == 'action_exchange'], ['Kirim Pengganti', 'Terima Pengganti'])
