from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_barcode import BarcodeCommon

BUTTONS = ("//button[@name='action_apply_all']", "//header/button[contains(@name, 'inventory_adjustement_name')]", "//list/button[@name='action_apply_inventory']")


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestCountApply(BarcodeCommon):
    """Staf mengisi hitungan, manajer inventaris yang menerapkannya. Berlaku di semua layar, bukan hanya di Barcode."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = cls.env['res.users'].create({
            'name': 'Manajer Uji', 'login': 'manajer_stok_uji', 'email': 'm@example.com',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.env.ref('stock.group_stock_manager').id])]})
        cls.env['stock.quant']._update_available_quantity(cls.p1, cls.stock_loc, 10)
        cls.quant = cls.env['stock.quant'].search([('product_id', '=', cls.p1.id), ('location_id', '=', cls.stock_loc.id)])

    def _as(self, user, record=None):
        return (self.quant if record is None else record).with_user(user).with_context(inventory_mode=True)

    def _counted(self, qty=8):
        quant = self._as(self.plain_user)
        quant.write({'inventory_quantity': qty, 'inventory_quantity_set': True})
        self.env.flush_all()   # hitungan tersimpan lebih dulu, seperti di layar
        return quant

    def _assert_held(self, action):
        with self.assertRaisesRegex(UserError, 'diterapkan manajer gudang'), self.cr.savepoint():
            action()
        self.quant.invalidate_recordset()
        self.assertEqual(self.quant.quantity, 10)

    def test_01_staff_counts_and_manager_applies(self):
        self._assert_held(self._counted().action_apply_inventory)
        self.assertEqual((self.quant.inventory_quantity, self.quant.inventory_quantity_set), (8, True), 'hitungannya tetap tersimpan')
        self._as(self.manager).action_apply_inventory()
        self.assertEqual(self.quant.quantity, 8)

    def test_02_apply_all_window(self):
        quant = self._counted()
        wizard = self.env['stock.inventory.adjustment.name'].with_user(self.plain_user).create({'quant_ids': [(6, 0, quant.ids)]})
        self._assert_held(wizard.action_apply)

    def test_03_quantity_applied_while_typing(self):
        self._assert_held(lambda: self._as(self.plain_user).write({'inventory_quantity_auto_apply': 3}))
        self._assert_held(lambda: self._as(self.plain_user, self.env['stock.quant']).create(
            {'product_id': self.p1.id, 'location_id': self.stock_loc.id, 'inventory_quantity_auto_apply': 30}))

    def test_04_set_to_zero_from_the_report(self):
        self._assert_held(self._as(self.plain_user).with_context(inventory_report_mode=True).action_set_inventory_quantity_zero)

    def test_05_manager_settles_a_conflict(self):
        """Stok bergerak sesudah dihitung: jendela konfliknya tetap bisa diselesaikan manajer."""
        self._counted()
        self.env['stock.quant']._update_available_quantity(self.p1, self.stock_loc, 1)
        self.env.invalidate_all()
        self.assertEqual(self._as(self.manager).action_apply_inventory()['res_model'], 'stock.inventory.conflict')
        self.env.invalidate_all()   # jendela itu dibuka pada permintaan berikutnya
        self.env['stock.inventory.conflict'].with_user(self.manager).create({
            'quant_ids': [(6, 0, self.quant.ids)], 'quant_to_fix_ids': [(6, 0, self.quant.ids)]}).action_keep_counted_quantity()
        self.assertEqual(self.quant.quantity, 8)

    def test_06_new_counted_row_waits_for_the_manager(self):
        quant = self._as(self.plain_user, self.env['stock.quant']).create(
            {'product_id': self.p1.id, 'location_id': self.bin_a.id, 'inventory_quantity': 4})
        self.assertEqual((quant.quantity, quant.inventory_quantity), (0, 4))
        self._as(self.manager, quant).action_apply_inventory()
        self.assertEqual(quant.quantity, 4)

    def test_07_barcode_manager_still_applies(self):
        boss = self.env['res.users'].create({
            'name': 'Kepala Barcode', 'login': 'kepala_barcode_uji', 'email': 'k@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('clickerp_barcode.group_barcode_manager').id])]})
        self._counted()
        self.svc.with_user(boss).count_apply(self.quant.ids)
        self.assertEqual(self.quant.quantity, 8)

    def test_08_daily_work_is_not_affected(self):
        """Mengirim barang dan menyalakan pelacakan stok bukan penyesuaian hasil hitungan."""
        picking = self._picking(self.deliveries, [(self.p1, 2)])
        picking.move_ids.write({'quantity': 2, 'picked': True})
        picking.with_user(self.plain_user).button_validate()
        self.assertEqual((picking.state, self.quant.quantity), ('done', 8))
        loose = self.env['product.product'].create({'name': 'Belum Dilacak', 'type': 'consu', 'is_storable': False})
        receipt = self._picking(self.receipts, [(loose, 5)])
        receipt.move_ids.write({'quantity': 5, 'picked': True})
        receipt.button_validate()
        editor = self.env['res.users'].create({
            'name': 'Editor Produk', 'login': 'editor_produk_uji', 'email': 'e@example.com',
            'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'stock.group_stock_user', 'product.group_product_manager')])]})
        loose.product_tmpl_id.with_user(editor).is_storable = True
        self.assertTrue(self.env['stock.move'].search_count([('product_id', '=', loose.id), ('is_inventory', '=', True), ('state', '=', 'done')]))

    def test_10_quantity_on_the_product_form(self):
        """Formulir produk ikut mengirim stoknya walau tidak diubah; angka yang berubah tetap diterapkan manajer."""
        editor = self.env['res.users'].create({
            'name': 'Pengubah Produk', 'login': 'pengubah_produk_uji', 'email': 'pp@example.com',
            'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'stock.group_stock_user', 'product.group_product_manager')])]})
        product = self.p1.with_user(editor)
        product.write({'qty_available': 10})
        self._assert_held(lambda: product.write({'qty_available': 50}))
        self.assertEqual(self.p1.qty_available, 10)

    def test_09_buttons_only_for_those_who_may_apply(self):
        Quant = self.env['stock.quant']
        view = self.env.ref('stock.view_stock_quant_tree_inventory_editable')
        for user, shown in ((self.plain_user, False), (self.manager, True)):
            arch = etree.fromstring(Quant.with_user(user).get_view(view.id, 'list')['arch'])
            for path in BUTTONS:
                with self.subTest(user=user.name, button=path):
                    self.assertEqual(bool(arch.xpath(path)), shown)
            self.assertEqual(bool(arch.xpath("//list/button[@name='action_count_waiting']")), not shown, 'staf melihat hitungannya menunggu siapa')
        told = self._counted().action_count_waiting()
        self.assertIn('diterapkan manajer gudang', told['params']['message'])
        self.assertEqual(self.quant.quantity, 10)
        editable = self.env.ref('stock.view_stock_quant_tree_editable').id
        self.assertNotEqual(Quant.with_user(self.plain_user).action_view_quants()['views'][0][0], editable, 'jumlahnya dibaca saja')
        self.assertEqual(Quant.with_user(self.manager).action_view_quants()['views'][0][0], editable)

    # ------------------------------------------------------------------ siapa yang menghitung
    def _people(self):
        group = self.env.ref('clickerp_barcode.group_barcode_user')
        return [self.env['res.users'].create({'name': n, 'login': n.lower() + '_hitung', 'email': f'{n.lower()}@example.com', 'group_ids': [
            (6, 0, [self.env.ref('base.group_user').id, group.id])]}) for n in ('Budi', 'Sari')]

    def test_20_counter_is_kept_until_the_movement(self):
        self._counted()
        self.assertEqual(self.quant.counted_by_id, self.plain_user)
        self.assertTrue(self.quant.counted_at)
        self._as(self.manager).action_apply_inventory()
        self.assertEqual((self.quant.counted_by_id.id, self.quant.counted_at), (False, False), 'hitungan berikutnya mulai dari kosong')
        move = self.env['stock.move'].search([('product_id', '=', self.p1.id), ('is_inventory', '=', True)], order='id desc', limit=1)
        self.assertEqual((move.counted_by_id, move.create_uid, move.move_line_ids.counted_by_id), (self.plain_user, self.manager, self.plain_user))

    def test_21_name_cannot_be_typed(self):
        self._as(self.plain_user).write({'inventory_quantity': 5, 'counted_by_id': self.manager.id})
        self.assertEqual(self.quant.counted_by_id, self.plain_user)
        self._as(self.manager).write({'counted_by_id': self.manager.id})
        self.assertEqual(self.quant.counted_by_id, self.plain_user)

    def test_22_scanning_an_existing_row_records_the_person(self):
        budi, sari = self._people()
        self._stock(self.p1, 10, self.bin_a)
        svc = self.svc.with_user(budi)
        ctx = svc.count_scan('LOC-A')['ctx']
        row = svc.count_scan('8991001', ctx)['rows'][0]
        self.assertEqual(row['by'], 'Anda')
        self.assertEqual(self.env['stock.quant'].browse(row['id']).counted_by_id, budi)
        self.assertEqual(self.svc.with_user(sari).count_get()['rows'][0]['by'], 'Budi')
        self.svc.with_user(sari).count_set(row['id'], 9)
        self.assertEqual(self.env['stock.quant'].browse(row['id']).counted_by_id, sari, 'yang memperbaiki kini yang menjawab')

    def test_23_discard_leaves_the_counts_of_others(self):
        budi, sari = self._people()
        for user, place, code in ((budi, 'LOC-A', '8991001'), (sari, 'LOC-B', '8991001')):
            svc = self.svc.with_user(user)
            svc.count_scan(code, svc.count_scan(place)['ctx'])
        rows = self.svc.with_user(budi).count_get()['rows']
        ids = [r['id'] for r in rows]
        self.assertEqual(len(ids), 2)
        res = self.svc.with_user(budi).count_discard(ids)
        self.assertEqual((res['status'], [r['by'] for r in res['rows']]), ('warning', ['Sari']))
        self.assertIn('Sari', res['message'])
        res = self.svc.with_user(budi).count_discard([r['id'] for r in res['rows']])
        self.assertIn('Tidak ada yang dibuang', res['message'])
        left = self.env['stock.quant'].browse(res['rows'][0]['id'])
        with self.assertRaisesRegex(UserError, 'Sari'), self.cr.savepoint():
            self._as(budi, left).action_clear_inventory_quantity()
        self._as(self.manager, left).action_clear_inventory_quantity()
        self.assertFalse(left.inventory_quantity_set)

    def test_24_counter_is_shown_in_the_list(self):
        arch = self.env['stock.quant'].get_view(self.env.ref('stock.view_stock_quant_tree_inventory_editable').id, 'list')['arch']
        self.assertTrue(etree.fromstring(arch).xpath("//field[@name='counted_by_id']"))
