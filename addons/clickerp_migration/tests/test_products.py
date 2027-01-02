import base64
from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import BinaryBytes

from .common import PIXEL, MigrationCase, partner, product


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestProducts(MigrationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.keeper = new_test_user(cls.env, 'pindah_gudang', 'base.group_user,stock.group_stock_manager', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.picker = new_test_user(cls.env, 'pindah_petugas', 'base.group_user,stock.group_stock_user', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        when = {'write_date': '2026-01-01 00:00:00'}
        line = {'state': 'sale', 'product_id': [100, 'x']}
        cls.tables.update({
            'product.brand': [{'id': 5, 'name': 'Kvartal', **when}, {'id': 6, 'name': 'KVARTAL', **when}, {'id': 7, 'name': ' - ', **when}],
            'product.category': [{'id': 1, 'name': 'Zirkon', 'parent_id': False}, {'id': 2, 'name': 'Dagangan Lama', 'parent_id': [1, 'Zirkon']}, {'id': 3, 'name': 'Jasa Lama', 'parent_id': False}],
            'uom.uom': [{'id': 1, 'name': 'Units'}, {'id': 2, 'name': 'Hours'}], 'product.tag': [{'id': 9, 'name': 'Laboratorium'}], 'product.template.attribute.value': [{'id': 4, 'name': 'Merah'}],
            'res.currency.rate': [{'id': 1, 'name': '2025-01-01', 'rate': 0.00007, 'currency_id': [3, 'THB']}, {'id': 2, 'name': '2026-01-01', 'rate': 0.00002, 'currency_id': [3, 'THB']}],
            'product.product': [
                product(100, 'Refraktometer Zx'), product(101, 'Tali Ukur', tracking='none', brand_id=[6, 'KVARTAL'], sale_ok=True, validity_date=False, moq=5, taxes_id=[], under_warranty=False),
                product(102, 'Jasa Setel', detailed_type='service', categ_id=[3, 'Jasa Lama'], uom_id=[2, 'Hours'], tracking='none', brand_id=False), product(103, 'Alat Usang', active=False, product_template_attribute_value_ids=[4]),
            ],
            'sale.order.line': [{'id': 1, **line}], 'purchase.order.line': [],
            'product.supplierinfo': [
                {'id': 1, 'name': [20, 'CV Kopi Sudut'], 'product_tmpl_id': [1100, 'x'], 'product_id': False, 'price': 50.0, 'currency_id': [3, 'THB'], 'discount': 10.0, 'discount_type': 'percent', 'min_qty': 2.0, 'delay': 42, 'product_code': 'ZX-1',
                 'product_name': False, 'date_start': False, 'date_end': '2026-12-31', 'sequence': 1, **when},
                {'id': 2, 'name': [20, 'CV Kopi Sudut'], 'product_tmpl_id': [1101, 'x'], 'product_id': False, 'price': 1000.0, 'currency_id': [13, 'IDR'], 'discount': 250.0, 'discount_type': 'nominal', 'min_qty': 0.0, 'delay': 1, 'product_code': False,
                 'product_name': False, 'date_start': '2026-05-01', 'date_end': '2026-04-01', 'sequence': 2, **when},
                {'id': 3, 'name': [30, 'Rumah Dimas'], 'product_tmpl_id': [1100, 'x'], 'product_id': False, 'price': 1.0, 'currency_id': [13, 'IDR'], 'discount': 0.0, 'discount_type': 'percent', 'min_qty': 0.0, 'delay': 1, 'product_code': False,
                 'product_name': False, 'date_start': False, 'date_end': False, 'sequence': 1, **when},
            ],
            'stock.warehouse': [{'id': 1, 'name': 'Pusat Lama', 'code': 'PSL', 'lot_stock_id': [8, 'x'], 'view_location_id': [7, 'x'], 'active': True}, {'id': 2, 'name': 'Rusak Lama', 'code': 'RSL', 'lot_stock_id': [18, 'x'], 'view_location_id': [17, 'x'], 'active': True}],
            'stock.location': [
                {'id': 4, 'name': 'Customers', 'usage': 'customer', 'active': True, 'location_id': False, **when}, {'id': 7, 'name': 'PSL', 'usage': 'view', 'active': True, 'location_id': False, **when}, {'id': 17, 'name': 'RSL', 'usage': 'view', 'active': True, 'location_id': False, **when},
                {'id': 8, 'name': 'Center', 'usage': 'internal', 'active': True, 'location_id': [7, 'PSL'], **when}, {'id': 18, 'name': 'Rusak', 'usage': 'internal', 'active': True, 'location_id': [17, 'RSL'], **when},
                {'id': 11, 'name': 'Karantina', 'usage': 'internal', 'active': True, 'location_id': [7, 'PSL'], **when}, {'id': 12, 'name': 'Rak Kosong', 'usage': 'internal', 'active': True, 'location_id': [8, 'Center'], **when},
            ],
            'stock.production.lot': [{'id': number, 'name': name, 'product_id': [100, 'x'], 'ref': False, 'note': note, 'create_date': '2023-01-02 03:04:05', **when} for number, name, note in ((1, '2301-A', '<p>Pernah diservis</p>'), (2, '2301-B', False), (3, '2301-C', False))],
            'stock.quant': [cls.quant(1, 100, 8, 1), cls.quant(2, 100, 18, 1, lot=2), cls.quant(3, 101, 8, 12, lot=False), cls.quant(4, 101, 11, -1, lot=False), cls.quant(5, 100, 4, 1, lot=3, usage='customer')],
            'ir.attachment': [
                {'id': 1, 'name': 'galeri.txt', 'mimetype': 'text/plain', 'file_size': 4, 'type': 'binary', 'url': False, 'res_model': 'product.template', 'res_field': False, 'res_id': 1100, 'datas': 'aGFsbw==', **when},
                {'id': 2, 'name': 'besar.mp4', 'mimetype': 'video/mp4', 'file_size': 30 * 1024 * 1024, 'type': 'binary', 'url': False, 'res_model': 'product.template', 'res_field': False, 'res_id': 1100, 'datas': 'eA==', **when},
            ],
        })

    @staticmethod
    def quant(number, item, place, quantity, lot=1, usage='internal'):
        return {'id': number, 'product_id': [item, 'x'], 'location_id': [place, 'x'], 'location_id.usage': usage, 'lot_id': [lot, f'2301-{"ABC"[lot - 1]}'] if lot else False, 'quantity': quantity, 'in_date': '2024-02-03 04:05:06', 'write_date': '2026-01-01 00:00:00'}

    def loaded(self):
        mine = self.ready()
        self.work(mine)
        return mine

    def sheet(self, user=None):
        return self.api(user or self.keeper, 'clickerp.migration.count')

    def count_all(self, **other):
        for row in self.sheet().sheet()['rows']:
            self.sheet(self.picker).count(row['id'], other.get(row['serial'] or row['place'].rpartition('/')[2].strip(), max(row['expected'], 0)))

    # ------------------------------------------------------------------ produk
    def test_every_field_arrives_as_it_was(self):
        with self.source():
            mine = self.loaded()
        zx, tali, jasa, usang = (self.here(mine, number, 'product').with_company(self.company) for number in (100, 101, 102, 103))
        self.assertEqual((zx.name, zx.list_price, zx.sale_price_floor, zx.standard_price, zx.weight, zx.sale_delay, zx.quote_warranty_months), ('Refraktometer Zx', 1000.0, 800.0, 500.0, 1.5, 30, 12))
        self.assertEqual((zx.type, zx.is_storable, zx.tracking, jasa.type, tali.tracking), ('consu', True, 'serial', 'service', False))
        self.assertEqual((zx.product_tag_ids.name, zx.categ_id.name, zx.categ_id.parent_id.name, jasa.uom_id), ('Laboratorium', 'Dagangan Lama', 'Zirkon', self.env.ref('uom.product_uom_hour')))
        self.assertEqual((zx.sale_moq, tali.sale_moq, tali.quote_warranty_months, tali.taxes_id.filtered(lambda tax: tax.company_id == self.company).ids), (0, 5, 0, []))
        self.assertFalse(zx.description)
        self.assertEqual(str(zx.create_date)[:10], '2022-03-04')
        self.assertEqual((bool(zx.image_1920), bool(tali.image_1920)), (True, False))
        self.assertEqual((usang.active, usang.name), (False, 'Alat Usang (Merah)'))
        row = self.report(mine, 'product')
        self.assertEqual((row['total'], row['loaded'], row['failed'], row['settled']), (4, 4, 0, True), row)

    def test_sale_mark_and_price_date_are_copied_not_judged(self):
        """Keputusan pemilik: yang harganya lewat masa berlaku tetap berhenti dijual, lalu diperpanjang orang."""
        with self.source():
            mine = self.loaded()
        zx, tali = self.here(mine, 100, 'product'), self.here(mine, 101, 'product')
        self.assertEqual((zx.sale_ok, zx.price_valid_until, tali.sale_ok, tali.price_valid_until), (False, date(2026, 3, 31), True, False))

    def test_brand_spellings_become_one(self):
        with self.source():
            mine = self.loaded()
        self.assertEqual(self.here(mine, 100, 'product').pi_brand_id, self.here(mine, 101, 'product').pi_brand_id)
        self.assertEqual(self.here(mine, 5, 'brand').state, 'active')
        row = self.report(mine, 'brand')
        self.assertEqual((row['loaded'], row['merged'], row['skipped'], row['settled']), (1, 1, 1, True), row)

    def test_running_again_changes_nothing_and_keeps_what_people_changed(self):
        models = ('product.template', 'product.product', 'pi.brand', 'product.supplierinfo', 'stock.lot', 'stock.location', 'stock.warehouse', 'product.category', 'product.tag', 'ir.attachment')
        with self.source():
            mine = self.loaded()
            zx = self.here(mine, 100, 'product')
            zx.write({'sale_ok': True, 'price_valid_until': '2027-06-30'})
            before = [self.env[model].with_context(active_test=False).search_count([]) for model in models]
            row = next(row for row in self.tables['product.product'] if row['id'] == 100)
            self.addCleanup(row.update, dict(row))
            row.update({'list_price': 1200.0, 'product_tmpl_id.write_date': '2026-06-01 00:00:00'})
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual([self.env[model].with_context(active_test=False).search_count([]) for model in models], before)
        self.assertEqual((zx.list_price, zx.sale_ok, str(zx.price_valid_until)), (1200.0, True, '2027-06-30'), 'perpanjangan di sini tidak ditimpa')

    def test_what_was_deleted_over_there_does_not_block(self):
        extra = product(104, 'Salah Ketik')
        self.tables['product.product'].append(extra)
        with self.source():
            mine = self.loaded()
            self.tables['product.product'].remove(extra)
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        row = self.report(mine, 'product')
        self.assertEqual((row['total'], row['loaded'], row['gap'], row['settled']), (4, 4, 0, True), row)
        self.assertTrue(self.here(mine, 104, 'product').exists())

    def test_used_twins_are_asked_and_merged(self):
        twin = product(104, 'refraktometer zx', brand_id=[6, 'KVARTAL'], list_price=900.0)
        self.tables['product.product'].append(twin)
        self.tables['purchase.order.line'].append({'id': 1, 'state': 'purchase', 'product_id': [104, 'x']})
        self.tables['product.supplierinfo'].append({**self.tables['product.supplierinfo'][1], 'id': 9, 'product_tmpl_id': [1104, 'x']})
        for name in ('product.product', 'purchase.order.line', 'product.supplierinfo'):
            self.addCleanup(self.tables[name].pop)
        with self.source():
            mine = self.loaded()
            question = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)])
            self.assertEqual((question.kind, [row['id'] for row in question.rows]), ('product', [100, 104]))
            self.assertEqual((self.report(mine, 'product')['asking'], self.report(mine, 'lot')['waiting']), (2, 3), 'nomor serinya menunggu')
            question.with_user(self.admin).with_company(self.company).answer_same([104])
            self.work(mine)
        self.assertEqual(self.here(mine, 100, 'product'), self.here(mine, 104, 'product'))
        self.assertEqual(self.here(mine, 9, 'supplier').product_tmpl_id, self.here(mine, 100, 'product').product_tmpl_id)
        self.assertTrue(self.report(mine, 'product')['settled'])

    # ------------------------------------------------------------------ pemasok dan berkas
    def test_supplier_prices(self):
        with self.source():
            mine = self.loaded()
        first, second = self.here(mine, 1, 'supplier'), self.here(mine, 2, 'supplier')
        self.assertEqual((first.partner_id, first.product_tmpl_id, first.price, first.discount, first.currency_id.name, first.delay, first.min_qty, first.product_code),
                         (self.here(mine, 20), self.here(mine, 100, 'product').product_tmpl_id, 50.0, 10.0, 'THB', 42, 2.0, 'ZX-1'))
        self.assertEqual((second.price, second.discount), (750.0, 0.0), 'potongan nominal menjadi harga bersih')
        self.assertEqual((second.date_start, str(second.date_end)), (False, '2026-04-01'), 'tanggal yang terbalik tidak menggagalkannya')
        rate = first.currency_id.rate_ids.filtered(lambda rate: rate.company_id == self.company).sorted('name')[-1:]
        self.assertEqual((first.currency_id.active, str(rate.name), rate.rate), (True, '2026-01-01', 0.00002))
        row = self.report(mine, 'supplier')
        self.assertEqual((row['loaded'], row['skipped'], row['settled']), (2, 1, True), row)

    def test_the_buying_basis_comes_along(self):
        """Ongkir, asal barang, garansi, dan bukti penawaran: dasar orang menetapkan harga jual."""
        first, second = self.tables['product.supplierinfo'][:2]
        before = dict(first), dict(second), list(self.tables['ir.attachment'])
        self.addCleanup(lambda: (first.clear(), first.update(before[0]), second.clear(), second.update(before[1]), self.tables['ir.attachment'].__setitem__(slice(None), before[2])))
        first.update(shipping_cost=120.0, delivery_courier_id=[4, 'DHL  Uji'], street='Jalan Satu 5', street2=False, city='Guangzhou', state_id=False, zip='510000', country_id=[100, 'Indonesia'], under_warranty=True, warranty_period=12, warranty_period_type='months',
                     allow_replace=False, warranty_replace_period=12, warranty_replace_period_type='months', supplier_offering=[77],
                     supplier_offering_description=f'<p><img class="x" src="data:image/png;base64,{PIXEL}"></p><p>Minimal dua unit</p>')
        second.update(currency_id=[3, 'THB'], shipping_cost=50000.0, delivery_courier_id=[5, 'dhl uji'], supplier_offering=[], supplier_offering_description='<p><br></p>')
        self.tables['ir.attachment'].append({'id': 77, 'name': 'daftar harga.pdf', 'mimetype': 'application/pdf', 'file_size': 4, 'type': 'binary', 'url': False, 'res_model': 'product.supplierinfo', 'res_id': 1, 'res_field': False, 'datas': 'JVBERg==', 'write_date': '2026-01-01 00:00:00'})
        with self.source():
            mine = self.loaded()
            price, local = self.here(mine, 1, 'supplier'), self.here(mine, 2, 'supplier')
            self.assertEqual((price.ship_cost, price.ship_currency_id.name, price.ship_by_id.name, price.origin_country_id.code, price.origin_street, price.origin_city, price.origin_zip), (120, 'THB', 'DHL Uji', 'ID', 'Jalan Satu 5', 'Guangzhou', '510000'))
            self.assertEqual((price.warranty_label, price.replace_period, price.buy_note), ('servis 12 bulan', 0, 'Minimal dua unit'), 'garansi ganti yang tidak dicentang tidak ada')
            self.assertEqual((local.ship_cost, local.ship_currency_id, local.ship_by_id), (50000, self.company.currency_id, price.ship_by_id), 'ongkir lokal dalam rupiah, dan kurirnya tidak kembar')
            self.assertEqual([(proof.name, proof.mimetype, proof.file.content) for proof in price.evidence_ids], [('Bukti penawaran 1.png', 'image/png', base64.b64decode(PIXEL)), ('daftar harga.pdf', 'application/pdf', b'%PDF')])
            row = self.report(mine, 'offer')
            self.assertEqual((row['loaded'], row['skipped'], row['settled']), (1, 1, True), row)
            # diambil ulang: tidak berganda, dan yang sudah diubah orang tetap
            price.write({'ship_cost': 99, 'evidence_ids': [(0, 0, {'name': 'baru.txt', 'mimetype': 'text/plain', 'file': BinaryBytes(b'x', 'baru.txt')})]})
            first.update(supplier_offering=[], delay=50, write_date='2026-02-02 00:00:00')
            mine._fetch_again('supplier')
            self.env['clickerp.migration'].with_user(self.admin).with_company(self.company).start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual((price.ship_cost, price.delay, sorted(price.evidence_ids.mapped('name'))), (99, 50, ['Bukti penawaran 1.png', 'baru.txt']))

    def test_files_come_along_unless_too_large(self):
        with self.source():
            mine = self.loaded()
        file = self.here(mine, 1, 'file')
        self.assertEqual((file.name, file.raw.content if hasattr(file.raw, 'content') else file.raw, file.res_id), ('galeri.txt', b'halo', self.here(mine, 100, 'product').product_tmpl_id.id))
        row = self.report(mine, 'file')
        self.assertEqual((row['loaded'], [why['label'] for why in row['reasons']], row['settled']), (1, ['Lebih dari 20 MB'], True), row)

    # ------------------------------------------------------------------ gudang, nomor seri, stok
    def test_places_and_serial_numbers(self):
        with self.source():
            mine = self.loaded()
        houses = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)])
        self.assertEqual(set(houses.mapped('name')), {'Pusat Lama', 'Rusak Lama'})
        pusat = houses.filtered(lambda house: house.name == 'Pusat Lama')
        self.assertEqual((self.here(mine, 8, 'place'), self.here(mine, 11, 'place').location_id), (pusat.lot_stock_id, pusat.view_location_id))
        self.assertEqual((self.report(mine, 'place')['loaded'], self.report(mine, 'place')['skipped']), (3, 4))
        lot = self.here(mine, 1, 'lot')
        self.assertEqual((lot.name, lot.product_id, 'diservis' in (lot.note or ''), str(lot.create_date)[:10]), ('2301-A', self.here(mine, 100, 'product'), True, '2023-01-02'))
        self.assertTrue(self.report(mine, 'lot')['settled'])

    def test_a_warehouse_already_named_keeps_its_name(self):
        """Nama gudang dari profil perusahaan lebih baru daripada nama di sistem lama."""
        house = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        house.write({'name': 'Gudang Utama Baru', 'code': 'PSL'})
        with self.source():
            self.loaded()
        self.assertEqual((house.name, house.code), ('Gudang Utama Baru', 'PSL'))

    def test_nothing_is_in_stock_until_someone_counted_it(self):
        with self.source():
            mine = self.loaded()
            self.assertFalse(self.env['stock.quant'].search([('company_id', '=', self.company.id)]))
            self.assertFalse(self.report(mine, 'stock')['settled'])
            rows = self.sheet().sheet()['rows']
            self.assertEqual(len(rows), 4)
            self.here(mine, 101, 'product').with_company(self.company).standard_price = 0
            self.assertEqual(self.sheet().sheet()['free'], self.here(mine, 101, 'product').ids, 'tanpa harga pokok, nilainya nol')
            self.assertFalse(self.sheet(self.picker).sheet()['free'])
            with self.assertRaisesRegex(UserError, 'belum dihitung'):
                self.sheet().post()
            self.count_all(**{'2301-B': 0, 'Karantina': 2})
            with self.assertRaises(AccessError):
                self.sheet(self.picker).post()
            entries = self.env['account.move'].search_count([])
            self.sheet().post()
        zx, tali = self.here(mine, 100, 'product'), self.here(mine, 101, 'product')
        quants = self.env['stock.quant'].search([('company_id', '=', self.company.id), ('location_id.usage', '=', 'internal')])
        self.assertEqual(sorted((quant.product_id.id, quant.location_id.id, quant.lot_id.name or '', quant.quantity) for quant in quants),
                         sorted([(zx.id, self.here(mine, 8, 'place').id, '2301-A', 1.0), (tali.id, self.here(mine, 8, 'place').id, '', 12.0), (tali.id, self.here(mine, 11, 'place').id, '', 2.0)]))
        self.assertEqual({str(quant.in_date)[:10] for quant in quants}, {'2024-02-03'})
        self.assertEqual(self.env['account.move'].search_count([]), entries, 'stok awal tidak membuat jurnal')
        row = self.report(mine, 'stock')
        self.assertEqual((row['loaded'], row['skipped'], row['settled']), (3, 1, True), row)

    def test_posted_stock_is_never_taken_again(self):
        with self.source():
            mine = self.loaded()
            self.count_all()
            self.sheet().post()
            self.tables['stock.quant'].append(self.quant(6, 101, 8, 99, lot=False))
            self.addCleanup(self.tables['stock.quant'].pop)
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
            with self.assertRaises(UserError):
                self.sheet().post()
        self.assertEqual(self.here(mine, 101, 'product').with_company(self.company).qty_available, 12.0)
        self.assertTrue(self.report(mine, 'stock')['settled'])

    def test_a_change_after_counting_must_be_counted_again(self):
        with self.source():
            mine = self.loaded()
            self.count_all()
            row = self.tables['stock.quant'][2]
            self.addCleanup(row.update, dict(row))
            row['quantity'] = 11
            sold = self.tables['stock.quant'].pop(1)
            self.addCleanup(self.tables['stock.quant'].insert, 1, sold)
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
            rows = self.sheet().sheet()['rows']
        self.assertEqual([(row['expected'], row['counted']) for row in rows if not row['counted']], [(11, False)])
        self.assertEqual(len(rows), 3, 'yang terjual sebelum dipasang tidak perlu dihitung')

    def test_the_sheet_is_for_the_warehouse(self):
        with self.source():
            self.loaded()
        with self.assertRaises(AccessError):
            self.sheet(self.staff).sheet()
        Menu, menu = self.env['ir.ui.menu'], self.env.ref('clickerp_migration.menu_count').id
        self.assertIn(menu, Menu.with_user(self.staff).with_company(self.company)._load_menus_blacklist())
        self.assertNotIn(menu, Menu.with_user(self.picker).with_company(self.company)._load_menus_blacklist())
        row = next(row for row in self.sheet().sheet()['rows'] if row['serial'] == '2301-A')
        for wrong in (2, -1, 'x', True):
            with self.assertRaises(UserError):
                self.sheet().count(row['id'], wrong)
        self.assertEqual(self.sheet().count(row['id'], 1)['who'], self.keeper.name)
        self.assertFalse(self.sheet().count(row['id'], None)['counted'])
