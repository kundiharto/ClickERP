import os

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures')


@tagged('post_install', '-at_install', 'clickerp_address')
class TestAddressEngine(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # DB dev bisa sudah berisi data wilayah nyata: kosongkan DI DALAM transaksi tes (di-rollback) agar fixture deterministik
        cls.env.cr.execute('DELETE FROM clickerp_address_postal_code')
        cls.env.cr.execute('DELETE FROM clickerp_address_subdistrict')
        cls.env.cr.execute('DELETE FROM clickerp_address_district')
        cls.env.cr.execute('DELETE FROM res_city')
        cls.env.invalidate_all()
        cls.seeder = cls.env['clickerp.address.seeder']
        cls.svc = cls.env['clickerp.address.service']
        cls.ID = cls.env.ref('base.id')
        cls.SG = cls.env.ref('base.sg')
        cls.US = cls.env.ref('base.us')
        cls.stats = cls.seeder.run(FIXTURES, countries=['ID', 'SG', 'US'], only=['dr5hn', 'kemendagri', 'geonames'])

    CODES = {'Kota Bandung': '32.73', 'Kota Jakarta Selatan': '31.74', 'Kabupaten Banyumas': '33.02', 'Kota Semarang': '33.74'}

    def _city(self, name):
        # DB dev mungkin sudah berisi data wilayah nyata: cari lewat kode kemendagri, bukan nama
        return self.env['res.city'].search([('country_id', '=', self.ID.id), ('external_ref', '=', self.CODES[name])], limit=1)

    # ------------------------------------------------------------ seed
    def test_01_seed_counts_and_idempotent(self):
        s = self.stats
        for key, n in (('cities', 5), ('districts', 5), ('subdistricts', 6)):
            self.assertEqual(sum(s[key][k] for k in ('inserted', 'updated', 'skipped')), n, key)
        self.assertEqual(s['postal_codes']['rejected'] >= 2, True)  # kode kabupaten fiktif + zip ID salah format
        again = self.seeder.run(FIXTURES, countries=['ID', 'SG', 'US'], only=['dr5hn', 'kemendagri', 'geonames'])
        self.assertEqual(again['summary']['inserted'], 0, again)
        self.assertEqual(again['summary']['updated'], 0, again)
        self.assertEqual(self.env['res.city'].search_count([('external_ref', '=', '32.73')]), 1)

    def test_02_dry_run_changes_nothing(self):
        before = self.env['clickerp.address.postal.code'].search_count([])
        res = self.seeder.run(FIXTURES, countries=['SG'], only=['geonames'], dry_run=True)
        self.assertTrue(res['dry_run'])
        self.assertEqual(self.env['clickerp.address.postal.code'].search_count([]), before)

    def test_03_dr5hn_skips_indonesia_when_kemendagri_present(self):
        self.assertFalse(self.env['res.city'].search([('name', '=', 'Kota Fiktif DR5HN')]))
        self.assertTrue(self.env['res.city'].search([('name', '=', 'Los Angeles'), ('country_id', '=', self.US.id)]))

    def test_04_kemendagri_beats_geonames(self):
        P = self.env['clickerp.address.postal.code']
        rows = P.search([('country_id', '=', self.ID.id), ('zip', '=', '12920')])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.source, 'kemendagri')
        self.assertTrue(rows.subdistrict_id)
        self.assertTrue(P.search([('zip', '=', '12950'), ('source', '=', 'geonames')]))
        # geonames tidak boleh menimpa lagi pada seed ulang
        self.seeder.run(FIXTURES, countries=['ID'], only=['geonames'])
        self.assertEqual(P.search([('zip', '=', '12920')]).source, 'kemendagri')

    def test_05_dedupe_key_null_safe(self):
        P = self.env['clickerp.address.postal.code']
        k = P.make_dedupe_key('ID', None, None)
        self.assertEqual(k, 'ID||')
        self.assertEqual(P.make_dedupe_key('id', ' 12 920 ', 'Karet'), P.make_dedupe_key('ID', '12920', 'KARET'))
        a = P.create({'zip': '99999', 'country_id': self.ID.id})
        self.assertTrue(a.dedupe_key)
        with self.assertRaises(Exception), self.cr.savepoint():
            P.create({'zip': '99999', 'country_id': self.ID.id})

    # ------------------------------------------------------------ validasi & format
    def test_10_zip_regex_per_country(self):
        ok = {'ID': '12920', 'SG': '079903', 'US': '90001-1234', 'GB': 'SW1A 1AA', 'NL': '1011 AB', 'JP': '100-0001', 'DE': '10115', 'AU': '2000', 'CN': '100000', 'MY': '50450'}
        bad = {'ID': '1292', 'SG': '7990', 'US': '9000', 'GB': '12345', 'NL': '1011', 'JP': '1000001x', 'DE': '1011', 'AU': '20000', 'CN': '1000', 'MY': '5045'}
        for cc, z in ok.items():
            c = self.env['res.country'].search([('code', '=', cc)])
            self.assertTrue(self.svc.validate({'country_id': c.id, 'zip': z})['ok'], (cc, z))
        for cc, z in bad.items():
            c = self.env['res.country'].search([('code', '=', cc)])
            res = self.svc.validate({'country_id': c.id, 'zip': z})
            self.assertFalse(res['ok'], (cc, z))
            self.assertEqual(res['errors'][0]['code'], 'zip_format')

    def test_11_hierarchy_conflict(self):
        bandung, jaksel = self._city('Kota Bandung'), self._city('Kota Jakarta Selatan')
        jabar = bandung.state_id
        res = self.svc.validate({'country_id': self.ID.id, 'state_id': jaksel.state_id.id, 'city_id': bandung.id})
        self.assertIn('city_state_conflict', [e['code'] for e in res['errors']])
        d = self.env['clickerp.address.district'].search([('external_ref', '=', '31.74.04')])
        res = self.svc.validate({'country_id': self.ID.id, 'state_id': jabar.id, 'city_id': bandung.id, 'district_id': d.id})
        self.assertIn('district_city_conflict', [e['code'] for e in res['errors']])
        res = self.svc.validate({'country_id': self.SG.id, 'state_id': jabar.id})
        self.assertIn('state_country_conflict', [e['code'] for e in res['errors']])

    def test_12_format_address(self):
        jaksel = self._city('Kota Jakarta Selatan')
        d = self.env['clickerp.address.district'].search([('external_ref', '=', '31.74.04')])
        sub = self.env['clickerp.address.subdistrict'].search([('external_ref', '=', '31.74.04.1001')])
        text = self.svc.format_address({'country_id': self.ID.id, 'street': 'Jl. Sudirman No. 1', 'rt': '03', 'rw': '05', 'subdistrict_id': sub.id,
                                        'district_id': d.id, 'city_id': jaksel.id, 'state_id': jaksel.state_id.id, 'zip': '12920'})
        self.assertEqual(text, 'Jl. Sudirman No. 1, RT 03/RW 05\nKel. Karet, Kec. Setiabudi\nKota Jakarta Selatan, %s 12920\nIndonesia' % jaksel.state_id.name)
        us = self.svc.format_address({'country_id': self.US.id, 'street': '1 Main St', 'city': 'Los Angeles', 'state_text': 'CA', 'zip': '90001'})
        self.assertEqual(us, '1 Main St\nLos Angeles, CA 90001\nUnited States')
        sg = self.svc.format_address({'country_id': self.SG.id, 'street': '10 Anson Road', 'zip': '079903'})
        self.assertEqual(sg, '10 Anson Road\nSingapore 079903')

    # ------------------------------------------------------------ pencarian
    def test_20_typo_search(self):
        top = lambda lv, q, **kw: self.svc.lookup(lv, q, country_id=self.ID.id, **kw)[0]  # noqa: E731
        self.assertIn('Jakarta', top('city', 'jakrta')['name'])
        self.assertEqual(self.env['res.city'].browse(top('city', 'bandng')['id']).name_norm, 'bandung')
        self.assertEqual(top('city', 'pwokerto')['id'], self._city('Kabupaten Banyumas').id)

    def test_21_ranking_exact_alias_prefix(self):
        r = self.svc.lookup('city', 'bandung', country_id=self.ID.id)
        self.assertEqual((r[0]['matched_by'], r[0]['rank']), ('exact', 1))
        self.assertEqual(self.env['res.city'].browse(r[0]['id']).name_norm, 'bandung')
        r = self.svc.lookup('city', 'jaksel', country_id=self.ID.id)
        self.assertEqual((r[0]['id'], r[0]['matched_by']), (self._city('Kota Jakarta Selatan').id, 'alias'))
        r = self.svc.lookup('city', 'sema', country_id=self.ID.id)
        self.assertEqual(r[0]['matched_by'], 'prefix')
        self.assertIn('semarang', self.env['res.city'].browse(r[0]['id']).name_norm)
        r = self.svc.lookup('city', 'smg', country_id=self.ID.id)
        self.assertEqual(r[0]['id'], self._city('Kota Semarang').id)
        self.assertTrue(self.svc.lookup('state', 'jogja', country_id=self.ID.id) is not None)

    def test_21b_subdistrict_hit_has_zip(self):
        r = self.svc.lookup('subdistrict', 'karet', country_id=self.ID.id)
        self.assertEqual(r[0]['zip'], '12920')

    def test_22_cascade_filters_by_parent(self):
        bandung = self._city('Kota Bandung')
        r = self.svc.lookup('district', '', city_id=bandung.id)
        self.assertEqual([x['name'] for x in r], ['Sukasari'])
        self.assertEqual(self.svc.lookup('district', 'setiabudi', city_id=bandung.id), [])

    def test_23_threshold_configurable(self):
        self.env['ir.config_parameter'].sudo().set_float('clickerp_address.trgm_threshold', 0.9)
        self.assertEqual(self.svc.threshold(), 0.9)
        self.assertFalse([h for h in self.svc.lookup('city', 'bandng', country_id=self.ID.id) if h['matched_by'] == 'fuzzy'])
        self.env['ir.config_parameter'].sudo().set_float('clickerp_address.trgm_threshold', 0.0)
        self.assertEqual(self.svc.threshold(), 0.3)

    # ------------------------------------------------------------ reverse lookup
    def test_30_reverse_id_sg_us(self):
        r = self.svc.reverse_lookup_by_postal_code(self.ID.id, '12920')
        self.assertTrue(r['found'])
        self.assertEqual((r['city']['name'], r['district']['name'], r['subdistrict']['name'], r['source']),
                         ('Kota Jakarta Selatan', 'Setiabudi', 'Karet', 'kemendagri'))
        sg = self.svc.reverse_lookup_by_postal_code(self.SG.id, '079903')
        self.assertTrue(sg['found'])
        self.assertEqual((sg['place_name'], sg['district'], sg['source']), ('Anson Road', None, 'geonames'))
        us = self.svc.reverse_lookup_by_postal_code(self.US.id, '90001-1234')
        self.assertTrue(us['found'])
        self.assertEqual(us['state']['name'], 'California')
        self.assertFalse(self.svc.reverse_lookup_by_postal_code(self.US.id, '00000')['found'])

    # ------------------------------------------------------------ parser
    def test_40_parse_jaksel(self):
        raw = 'Jl. Sudirman No. 12, RT 03/RW 05, Kel. Karet, Kec. Setiabudi, Kota Jakarta Selatan, Prov. DKI Jakarta 12920'
        r = self.svc.parse_raw_address(raw)
        v = r['values']
        self.assertEqual(self._city('Kota Jakarta Selatan').id, v['city_id'])
        self.assertTrue(v['district_id'] and v['subdistrict_id'] and v['state_id'])
        self.assertEqual((v['rt'], v['rw'], v['zip']), ('3', '5', '12920'))
        self.assertGreaterEqual(r['confidence'], 0.75)
        self.assertEqual(r['unmatched'], [])

    def test_40b_parsed_fields_state_source_and_confidence(self):
        """Kontrak SmartFill: tiap kolom hasil urai membawa asal dan tingkat keyakinannya (ZF-003/010)."""
        res = self.svc.parse_raw_address('Jl. Sudirman No. 12, RT 03/RW 05, Kel. Karet, Kec. Setiabudi, Kota Jakarta Selatan, Prov. DKI Jakarta 12920')
        got = res['fields']
        self.assertEqual({k: v['value'] for k, v in got.items()}, {k: v for k, v in res['values'].items() if k != 'raw_input'})
        self.assertEqual((got['city_id']['source'], got['city_id']['confidence']), ('lookup', 'high'))
        self.assertEqual((got['street']['source'], got['street']['confidence']), ('rule', 'high'))
        vague = self.svc.parse_raw_address('Kota Antahberantah')['fields']
        self.assertNotEqual((vague.get('city') or {'confidence': 'low'})['confidence'], 'high')

    def test_41_parse_purwokerto(self):
        raw = 'Jl. Gatot Subroto No 5 RT 02 RW 04, Kel. Kranji, Kec. Purwokerto Timur, Kab. Banyumas, Jawa Tengah 53116'
        r = self.svc.parse_raw_address(raw)
        self.assertEqual(r['values']['city_id'], self._city('Kabupaten Banyumas').id)
        self.assertEqual(self.env['clickerp.address.district'].browse(r['values']['district_id']).name, 'Purwokerto Timur')

    def test_42_parse_singapore(self):
        r = self.svc.parse_raw_address('10 Anson Road, #20-01 International Plaza, Singapore 079903')
        self.assertEqual(r['values']['country_id'], self.SG.id)
        self.assertEqual(r['values']['zip'], '079903')
        self.assertIn('kodepos:sg6', r['matched_by'])

    def test_43_parse_wa_complete_and_incomplete(self):
        full = 'Nama: Budi\nHP: 081234567890\nAlamat: Jl. Kebon Jeruk 5 RT 1 RW 2, Kel. Gegerkalong, Kec. Sukasari, Kota Bandung 40153'
        r = self.svc.parse_raw_address(full)
        self.assertEqual(r['values']['city_id'], self._city('Kota Bandung').id)
        self.assertNotIn('081234567890', r['values'].get('street', ''))
        inc = self.svc.parse_raw_address('rumah dekat pasar pwokerto')
        self.assertLess(inc['confidence'], 0.5)
        self.assertEqual(inc['level'], 'low')
        self.assertTrue(inc['warnings'])
        empty = self.svc.parse_raw_address('   ')
        self.assertEqual(empty['confidence'], 0)

    def test_44_parse_province_without_comma(self):
        """Nama provinsi yang menempel di belakang kota tanpa koma dipisahkan; nama kota utuh tidak dipecah."""
        bandung = self._city('Kota Bandung')
        for text in ('Jl. Riau No. 5 Kota Bandung Jawa Barat 40114', 'Jl. Riau No. 5, Kota Bandung Jawa Barat', 'Jl. Riau No. 5, Kota Bandung Prov. Jawa Barat'):
            r = self.svc.parse_raw_address(text)
            self.assertEqual((r['values'].get('city_id'), r['values'].get('state_id')), (bandung.id, bandung.state_id.id), text)
        self.assertEqual(self.svc._split_city_state('Bandung Jawa Barat', self.ID), ('Bandung', 'Jawa Barat'))
        for whole in ('Bandung', 'Jakarta Selatan', 'Bandung Wetan', 'Kota Tak Dikenal Jawa Barat'):
            self.assertIsNone(self.svc._split_city_state(whole, self.ID), whole)

    # ------------------------------------------------------------ duplikat & partner
    def test_50_soft_duplicates_and_sync(self):
        p1 = self.env['res.partner'].create({'name': 'A', 'street': 'Jl. Sudirman No. 1', 'zip': '12920', 'country_id': self.ID.id})
        p2 = self.env['res.partner'].create({'name': 'B', 'street': 'Jl Sudirman No 1', 'zip': '12920', 'country_id': self.ID.id})
        a1 = p1.clickerp_address_ids
        self.assertEqual(len(a1), 1)
        dups = self.svc.detect_duplicate_addresses(p2.clickerp_address_ids._address_vals(), exclude_id=p2.clickerp_address_ids.id)
        self.assertEqual([d['address_id'] for d in dups], [a1.id])
        self.assertTrue(p2.clickerp_address_ids)  # lunak: tidak memblokir

    def test_51_address_row_pushes_to_partner(self):
        bandung = self._city('Kota Bandung')
        p = self.env['res.partner'].create({'name': 'C'})
        a = self.env['clickerp.partner.address'].create({
            'partner_id': p.id, 'type': 'contact', 'is_default': True, 'street': 'Jl. Braga 1', 'country_id': self.ID.id,
            'state_id': bandung.state_id.id, 'city_id': bandung.id, 'zip': '40153'})
        self.assertEqual((p.street, p.city_id), ('Jl. Braga 1', bandung))
        self.assertEqual(a.city, 'Kota Bandung')
        self.assertEqual(a.status, 'needs_review')  # kecamatan/kelurahan belum ada

    def test_52_verified_when_complete(self):
        sub = self.env['clickerp.address.subdistrict'].search([('external_ref', '=', '32.73.01.1001')])
        p = self.env['res.partner'].create({'name': 'D'})
        a = self.env['clickerp.partner.address'].create({
            'partner_id': p.id, 'street': 'Jl. X', 'country_id': self.ID.id, 'state_id': sub.state_id.id, 'city_id': sub.city_id.id,
            'district_id': sub.district_id.id, 'subdistrict_id': sub.id, 'zip': '40153'})
        self.assertEqual(a.status, 'verified')

    def test_53_backfill_idempotent_legacy(self):
        p = self.env['res.partner'].with_context(clickerp_addr_sync=True).create({'name': 'Lama', 'street': 'Jl. Lama', 'city': 'Bandung'})
        self.assertFalse(p.clickerp_address_ids)
        A = self.env['clickerp.partner.address']
        self.assertGreaterEqual(A._backfill_from_partners(), 1)
        a = p.clickerp_address_ids
        self.assertEqual((a.status, a.legacy_source), ('legacy', f'res.partner:{p.id}'))
        self.assertEqual(A._backfill_from_partners(), 0)
        self.assertEqual(p.street, 'Jl. Lama')  # data lama tidak disentuh
        a.street = 'Jl. Baru'
        self.assertEqual(a.status, 'needs_review')

    # ------------------------------------------------------------ snapshot
    def test_60_snapshot_immutable_on_confirm(self):
        partner = self.env['res.partner'].create({'name': 'Pelanggan Snap', 'street': 'Jl. Awal 1', 'zip': '12920', 'country_id': self.ID.id})
        prod = self.env['product.product'].create({'name': 'Barang', 'type': 'consu', 'list_price': 10})
        so = self.env['sale.order'].create({'partner_id': partner.id, 'order_line': [(0, 0, {'product_id': prod.id, 'product_uom_qty': 1})]})
        self.assertFalse(so.address_snapshot_json)
        so.action_confirm()
        self.assertIn('Jl. Awal 1', so.address_formatted_snapshot)
        frozen = so.address_formatted_snapshot
        partner.write({'street': 'Jl. Berubah 99'})
        partner.clickerp_address_ids.write({'street': 'Jl. Berubah 99'})
        self.assertEqual(so.address_formatted_snapshot, frozen)
        with self.assertRaises(UserError):
            so.write({'address_formatted_snapshot': 'curang'})
        # pengiriman yang dibuat dari SO ikut membeku saat dikonfirmasi
        self.assertTrue(so.picking_ids)
        for pick in so.picking_ids:
            self.assertIn('Jl. Awal 1', pick.address_formatted_snapshot)

    def test_60b_confirmed_order_quantity_can_grow(self):
        """Pindahan tambahan digabung ke pindahan lama, jadi rekamannya sudah hilang saat potret alamat diambil."""
        product = self.env['product.product'].create({'name': 'Barang Tambah', 'type': 'consu', 'is_storable': True})
        order = self.env['sale.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Pembeli Tambah'}).id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_uom_qty': 1, 'price_unit': 1000})]})
        order.action_confirm()
        order.order_line.product_uom_qty = 3
        self.assertEqual(sum(order.picking_ids.move_ids.mapped('product_uom_qty')), 3)

    def test_61_snapshot_purchase_and_invoice(self):
        vendor = self.env['res.partner'].create({'name': 'Vendor Snap', 'street': 'Jl. Vendor 7', 'zip': '40153', 'country_id': self.ID.id})
        prod = self.env['product.product'].create({'name': 'Bahan', 'type': 'consu', 'standard_price': 5})
        po = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [(0, 0, {'product_id': prod.id, 'product_qty': 1, 'price_unit': 5})]})
        po.button_confirm()
        self.assertIn('Jl. Vendor 7', po.address_formatted_snapshot)
        inv = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': vendor.id,
                                               'invoice_line_ids': [(0, 0, {'name': 'Jasa', 'quantity': 1, 'price_unit': 100})]})
        self.assertFalse(inv.address_snapshot_json)
        inv.action_post()
        self.assertIn('Jl. Vendor 7', inv.address_formatted_snapshot)
        vendor.street = 'Jl. Lain'
        self.assertIn('Jl. Vendor 7', inv.address_formatted_snapshot)

    # ------------------------------------------------------------ RBAC
    def test_70_private_address_rbac(self):
        Users = self.env['res.users'].with_context(no_reset_password=True)
        hr = Users.create({'name': 'HR', 'login': 'hr_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('hr.group_hr_user').id])]})
        u1 = Users.create({'name': 'U1', 'login': 'u1_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        u2 = Users.create({'name': 'U2', 'login': 'u2_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        e1 = self.env['hr.employee'].create({'name': 'E1', 'user_id': u1.id})
        e2 = self.env['hr.employee'].create({'name': 'E2', 'user_id': u2.id})
        a1 = e1._clickerp_add_private_address(street='Rumah E1', country_id=self.ID.id)
        a2 = e2._clickerp_add_private_address(street='Rumah E2', country_id=self.ID.id)
        A = self.env['clickerp.partner.address']
        self.assertEqual(A.with_user(hr).search([('id', 'in', (a1 | a2).ids)]), a1 | a2)
        self.assertEqual(A.with_user(u1).search([('id', 'in', (a1 | a2).ids)]), a1)
        with self.assertRaises(AccessError):
            a2.with_user(u1).read(['street'])
        with self.assertRaises(AccessError):
            a1.with_user(u1).write({'street': 'ubah sendiri'})  # tanpa ACL tulis
        general = self.env['clickerp.partner.address'].create({'partner_id': self.env['res.partner'].create({'name': 'Z'}).id, 'street': 'Umum'})
        self.assertEqual(general.with_user(u2).street, 'Umum')

    def test_72_my_profile_private_address(self):
        Users = self.env['res.users'].with_context(no_reset_password=True)
        u = Users.create({'name': 'Profil', 'login': 'profil_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        emp = self.env['hr.employee'].create({'name': 'Profil', 'user_id': u.id})
        city = self._city('Kota Bandung')
        u.with_user(u).write({'private_street': 'Jl. Pribadi 1', 'clickerp_private_city_id': city.id, 'clickerp_private_address_status': 'needs_review'})
        self.assertEqual((emp.private_street, emp.clickerp_private_city_id), ('Jl. Pribadi 1', city))
        other = Users.create({'name': 'Lain', 'login': 'lain_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            emp.with_user(other).read(['clickerp_private_city_id'])

    def test_71_hygiene_admin_only_and_parser_hook(self):
        u = self.env['res.users'].with_context(no_reset_password=True).create({'name': 'Biasa', 'login': 'biasa_addr', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['clickerp.address.service'].with_user(u).hygiene_summary()
        summary = self.svc.hygiene_summary()
        self.assertIn('needs_review', summary['by_status'])
        self.assertFalse(self.svc.external_parser_enabled())
        self.assertEqual(self.svc.external_parse('x'), {'enabled': False, 'message': 'Pengurai AI belum aktif. Nyalakan di Pengaturan ▸ Mesin Alamat ▸ Pengaturan Alamat, lalu isi kunci AI.'})

    def test_44_state_after_city_when_district_shares_its_name(self):
        """"Kec. Bandung Wetan" memuat kata Bandung; provinsi tetap segmen sesudah "Kota Bandung" (bukan "Kota Bandung" itu sendiri)."""
        jabar = self._city('Kota Bandung').state_id
        for raw in ('Kec. Bandung Wetan, Kota Bandung, Jawa Barat 40114', 'Jl. Riau No. 5, Kel. Citarum, Kec. Bandung Wetan, Kota Bandung, Jawa Barat 40114',
                    'Jl. Bandung No. 5, Kota Bandung, Jawa Barat 40114', 'Jl. Riau 5\nKec. Coblong\nKota Bandung 40114\nJawa Barat'):
            r = self.svc.parse_raw_address(raw)
            self.assertEqual(r['text_fields']['state'], 'Jawa Barat', raw)
            self.assertEqual((r['values']['state_id'], r['values']['city_id']), (jabar.id, self._city('Kota Bandung').id), raw)

    # ------------------------------------------------------------ satu format di semua cetakan
    def test_80_every_printed_address_uses_the_same_format(self):
        """Kartu kontak, faktur, surat jalan, dan portal membaca `_display_address`: RT/RW, kelurahan, dan kecamatan tidak boleh hilang."""
        village = self.env['clickerp.address.subdistrict'].search([('district_id.city_id', '=', self._city('Kota Bandung').id)], limit=1)
        district, city = village.district_id, village.district_id.city_id
        company = self.env['res.partner'].create({'name': 'PT Uji Format', 'is_company': True})
        person = self.env['res.partner'].create({
            'name': 'Budi Uji', 'parent_id': company.id, 'type': 'delivery', 'street': 'Jl. Uji No. 1', 'clickerp_rt': '01', 'clickerp_rw': '02', 'clickerp_subdistrict_id': village.id,
            'clickerp_district_id': district.id, 'city_id': city.id, 'city': city.name, 'state_id': city.state_id.id, 'zip': '40114', 'country_id': self.ID.id})
        body = ['Jl. Uji No. 1, RT 01/RW 02', f'Kel. {village.name}, Kec. {district.name}', f'{city.name}, {city.state_id.name} 40114', self.ID.name]
        self.assertEqual(person.address.split('\n'), body)
        self.assertEqual(person.contact_address.split('\n'), ['PT Uji Format', *body])
        self.assertEqual(person.address_inline, ', '.join(body))
        person.clickerp_rt = '09'
        self.assertIn('RT 09/RW 02', person.address, 'ikut berubah')

    def test_81_country_without_a_format_keeps_its_own(self):
        land = self.env.ref('base.fr')
        land.clickerp_address_format = False
        partner = self.env['res.partner'].create({'name': 'Uji Prancis', 'street': '1 rue Uji', 'zip': '75001', 'city': 'Paris', 'country_id': land.id})
        self.assertIn('75001 Paris', partner.address)
