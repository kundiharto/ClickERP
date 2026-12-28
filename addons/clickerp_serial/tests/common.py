from odoo import Command
from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase


class SerialCommon(TransactionCase):
    """Satu gudang, kategori alat yang dilacak, dan aksesori yang tidak. Stok awalnya belum bernomor."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.company = env.company
        cls.keeper = new_test_user(env, 'seri_gudang', 'base.group_user,stock.group_stock_user,clickerp_barcode.group_barcode_user', name='Petugas Gudang')
        cls.manager = new_test_user(env, 'seri_manajer', 'base.group_user,stock.group_stock_manager,clickerp_barcode.group_barcode_user', name='Manajer Gudang')
        cls.warehouse = env['stock.warehouse'].create({'name': 'Gudang Seri', 'code': 'GSR'})
        cls.stock = cls.warehouse.lot_stock_id
        cls.suppliers, cls.customers = env.ref('stock.stock_location_suppliers'), env.ref('stock.stock_location_customers')
        cls.root = env['product.category'].create({'name': 'Alat Seri Uji'})
        cls.categ = env['product.category'].create({'name': 'Anemometer Seri Uji', 'parent_id': cls.root.id})
        cls.parts = env['product.category'].create({'name': 'Aksesori Seri Uji', 'parent_id': cls.root.id})
        goods = {'type': 'consu', 'is_storable': True}
        cls.device = env['product.product'].create({**goods, 'name': 'Anemometer Uji', 'categ_id': cls.categ.id, 'barcode': 'SN-ALAT', 'standard_price': 100})
        cls.other = env['product.product'].create({**goods, 'name': 'Higrometer Uji', 'categ_id': cls.categ.id, 'barcode': 'SN-ALAT-2'})
        cls.cable = env['product.product'].create({**goods, 'name': 'Kabel Uji', 'categ_id': cls.parts.id, 'barcode': 'SN-KABEL'})
        for product in cls.device | cls.other | cls.cable:
            env['stock.quant']._update_available_quantity(product, cls.stock, 10)
        cls.partner, cls.rival = env['res.partner'].create([{'name': 'PT Pelanggan Seri'}, {'name': 'PT Pelanggan Lain'}])
        cls.policy = env['clickerp.serial.policy']._for(cls.company)
        cls.root.serial_rule, cls.parts.serial_rule = 'serial', 'none'

    @classmethod
    def begin(cls, **modes):
        """begin(outgoing='reason'): nyalakan dengan pilihan itu; jenis operasi lain tidak meminta nomor."""
        for stage in cls.policy.stage_ids:
            stage.mode = modes.get(stage.picking_type_id.code, 'off')
        cls.policy.action_start()

    def transfer(self, lines, kind='out_type_id', partner=None):
        operation = self.warehouse[kind]
        source = self.suppliers if kind == 'in_type_id' else self.stock
        dest = self.stock if kind == 'in_type_id' else self.customers
        picking = self.env['stock.picking'].create({
            'picking_type_id': operation.id, 'partner_id': (partner or self.partner).id, 'location_id': source.id, 'location_dest_id': dest.id,
            'move_ids': [Command.create({'product_id': p.id, 'product_uom_qty': q, 'location_id': source.id, 'location_dest_id': dest.id}) for p, q in lines]})
        picking.action_confirm()
        picking.action_assign()
        return picking.with_user(self.keeper)

    def ask(self, picking):
        """Validasi yang membuka jendela isian."""
        action = picking.button_validate()
        self.assertIsInstance(action, dict)
        self.assertEqual(action['res_model'], 'clickerp.serial.entry')
        return self.env['clickerp.serial.entry'].with_user(self.keeper).with_context(action.get('context') or {}).browse(action['res_id'])

    def send(self, lines, names, partner=None):
        picking = self.transfer(lines, partner=partner)
        entry = self.ask(picking)
        entry.line_ids.serials = names
        entry.action_confirm()
        return picking
