import time
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import MigrationCase, partner


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestPartners(MigrationCase):

    def test_everything_arrives_and_adds_up(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
        klinik, laras, kopi = (self.here(mine, number) for number in (10, 11, 20))
        self.assertEqual((klinik.name, klinik.email, klinik.phone), ('PT Klinik Sehat', 'halo@klinik.example.com', '022-5550417'))
        self.assertEqual({(alias.kind, alias.value) for alias in klinik.partner_alias_ids}, {('email', 'tagihan@klinik.example.com'), ('phone', '0812 3456 7890')})
        self.assertEqual((klinik.state_id.name, klinik.country_id.code, klinik.customer_rank), ('Jawa Barat', 'ID', 1))
        self.assertFalse(klinik.comment)
        self.assertEqual(str(klinik.create_date)[:10], '2022-03-04')
        self.assertEqual(laras.parent_id, klinik)
        self.assertEqual((klinik.never_used, laras.never_used, kopi.never_used), (False, False, True))
        self.assertEqual(self.here(mine, 2), self.company.partner_id)
        self.assertEqual(self.here(mine, 70), self.here(mine, 7, 'user').partner_id)
        row = self.report(mine)
        self.assertEqual((row['total'], row['loaded'], row['skipped'], row['gap'], row['settled']), (8, 6, 2, 0, True), row)

    def test_a_foreign_vendor_is_paid_in_its_own_currency(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
            vendor, local = (self.here(mine, number).with_company(self.company) for number in (20, 10))
            self.assertEqual((vendor.property_purchase_currency_id.name, vendor.property_purchase_currency_id.active, bool(local.property_purchase_currency_id)), ('JPY', True, False))
            vendor.property_purchase_currency_id = self.env.ref('base.EUR')
            self.work(mine)
            self.assertEqual(vendor.property_purchase_currency_id.name, 'EUR', 'yang dipilih orang tidak ditimpa')
            # harga yang sudah ada tetap dengan mata uangnya: Rp11 juta tidak boleh menjadi 11 juta yen
            vendor.property_purchase_currency_id = False
            price = self.env['product.supplierinfo'].with_company(self.company).create({'partner_id': vendor.id, 'product_tmpl_id': self.env['product.template'].create({'name': 'Barang Campur'}).id, 'price': 11193086, 'currency_id': self.env.ref('base.THB').id, 'company_id': self.company.id})
            self.env.flush_all()
            mine._again('partner')
            self.work(mine)
            self.env.invalidate_all()
        self.assertEqual((vendor.property_purchase_currency_id.name, price.currency_id.name), ('JPY', 'THB'))

    def test_who_served_the_customer_is_kept(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
        klinik = self.here(mine, 10)
        self.assertEqual((klinik.user_id.name, klinik.user_id.active), ('Sari', False), 'sales terakhir tetap terbaca walau sudah keluar')
        lines = self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', klinik.id)], order='changed_at')
        self.assertEqual([(line.summary, str(line.changed_at)[:10], line.changed_by_user_id.name) for line in lines], [('kosong → Dimas', '2023-02-01', 'Dimas'), ('Dimas → Sari', '2024-05-06', 'Sari')])
        row = self.report(mine, 'owner')
        self.assertEqual((row['total'], row['loaded'], row['skipped'], row['settled']), (3, 2, 1, True))

    def test_a_turn_ends_well_before_the_servers_limit(self):
        """Giliran yang melewati dua menit membuat server memulai ulang, dan semua orang terputus."""
        Cron = type(self.env['ir.cron'])
        with self.source():
            mine = self.ready()
            steps = []
            with patch.object(Cron, '_commit_progress', lambda cron, processed=0, **kw: steps.append(processed) or 40):
                progress = mine.with_context(ir_cron_progress_id=1, cron_end_time=time.monotonic() + 120)
                progress._cron_work()
                self.assertEqual(len(steps), 1, 'berhenti begitu sisanya tinggal sedikit')
                with patch.object(type(mine), '_work', lambda mine: self.fail('gilirannya sudah habis')):
                    mine.with_context(ir_cron_progress_id=1, cron_end_time=time.monotonic() + 40)._cron_work()

    def test_running_again_changes_nothing(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
            before = [self.env[model].with_context(active_test=False).search_count([]) for model in ('res.partner', 'res.users', 'partner.alias', 'clickerp.ownership.history')]
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual([self.env[model].with_context(active_test=False).search_count([]) for model in ('res.partner', 'res.users', 'partner.alias', 'clickerp.ownership.history')], before)

    def test_updates_follow_but_never_over_a_person(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
            kopi = self.here(mine, 20)
            kopi.city = 'Cimahi'
            row = next(row for row in self.tables['res.partner'] if row['id'] == 20)
            self.addCleanup(row.update, dict(row))
            row.update(city='Bandung', street='Jl. Baru 9', write_date='2026-06-01 00:00:00')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual((kopi.city, kopi.street), ('Cimahi', 'Jl. Baru 9'))
        self.assertEqual(self.env['clickerp.migration.item']._find(mine, 'partner', ('source_id', '=', 20)).kept, 1)

    def test_a_new_company_address_leaves_its_people_alone(self):
        rows = {row['id']: row for row in self.tables['res.partner'] if row['id'] in (10, 11)}
        for row in rows.values():
            self.addCleanup(row.update, dict(row))
        rows[10].update(street='Jl. Pusat 1', city='Bandung')
        rows[11].update(street='Jl. Rumah Laras', city='Cimahi')
        with self.source():
            mine = self.ready()
            self.work(mine)
            self.assertEqual((self.here(mine, 11).street, self.here(mine, 11).city), ('Jl. Rumah Laras', 'Cimahi'))
            rows[10].update(street='Jl. Pusat 99', write_date='2026-06-01 00:00:00')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual((self.here(mine, 10).street, self.here(mine, 11).street), ('Jl. Pusat 99', 'Jl. Rumah Laras'))

    def test_people_and_companies_stay_what_they_were(self):
        rows = self.tables['res.partner']
        rows += [partner(46, 'Toko Tanpa NPWP'), partner(47, 'Bapak Ber-NPWP', is_company=False, vat='0012345678901000'), partner(48, 'Cabang Toko', parent_id=[46, 'Toko Tanpa NPWP'])]
        self.addCleanup(rows.__delitem__, slice(-3, None))
        with self.source():
            mine = self.ready()
            self.work(mine)
            self.env.flush_all()
            self.assertEqual([self.here(mine, number).is_company for number in (46, 47, 48)], [True, False, True])
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual([self.here(mine, number).is_company for number in (46, 47, 48)], [True, False, True])

    def test_addresses_do_not_travel_between_company_and_people(self):
        rows = self.tables['res.partner']
        rows += [partner(46, 'PT Tanpa Alamat', vat='0012345678901000'), partner(47, 'Rina', is_company=False, parent_id=[46, 'PT Tanpa Alamat'], street='Jl. Rumah Rina', city='Cimahi'),
                 partner(48, 'PT Beralamat', street='Jl. Pusat 1', city='Bandung'), partner(49, 'Tono', is_company=False, parent_id=[48, 'PT Beralamat'], street='Jl. Rumah Tono', city='Garut'),
                 partner(50, 'Wati', is_company=False, parent_id=[48, 'PT Beralamat'])]
        self.addCleanup(rows.__delitem__, slice(-5, None))
        with self.source():
            mine = self.ready()
            for _turn in range(2):
                self.api().start(self.admin.id, self.admin.id)
                self.work(mine)
        bare, rina, office, tono, wati = (self.here(mine, number) for number in range(46, 51))
        self.assertEqual((bare.street, rina.street, office.street, tono.street, wati.street), (False, 'Jl. Rumah Rina', 'Jl. Pusat 1', 'Jl. Rumah Tono', False))
        self.assertEqual((rina.type, tono.type, wati.type), ('contact', 'other', 'contact'), 'alamat Tono berbeda: kalau tidak, menyuntingnya mengubah alamat perusahaan')
        self.assertTrue(bare.vat)
        self.assertEqual(rina.vat, bare.vat, 'NPWP perusahaan tetap berlaku untuk orangnya')

    def test_a_new_tax_number_follows_later(self):
        row = next(row for row in self.tables['res.partner'] if row['id'] == 20)
        self.addCleanup(row.update, dict(row))
        with self.source():
            mine = self.ready()
            self.work(mine)
            row.update(vat='0012345678901000', write_date='2026-06-01 00:00:00')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
            kopi = self.here(mine, 20)
            self.assertIn('12345678901000', kopi.vat or '')
            kopi.vat = '0098765432101000'
            row.update(vat='0011111111111000', write_date='2026-07-01 00:00:00')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual(kopi.vat, '0098765432101000', 'yang diganti orang tidak ditimpa')

    def test_a_lost_connection_continues_where_it_stopped(self):
        with self.source():
            mine = self.ready()
        with self.source(fail_after=3), self.assertLogs('odoo.addons.clickerp_migration', 'WARNING'):
            mine.sudo()._work()
        self.assertTrue(mine.error)
        self.assertEqual(mine.tries, 1)
        with self.source():
            self.work(mine)
        self.assertFalse(mine.error)
        self.assertTrue(self.report(mine)['settled'])

    def test_one_broken_contact_does_not_hold_the_rest(self):
        self.tables['res.partner'].append(partner(40, 'PT Rusak', vat='bukan-npwp', website='x'))
        self.addCleanup(self.tables['res.partner'].pop)
        with self.source():
            mine = self.ready()
            self.work(mine)
        rusak = self.here(mine, 40)
        self.assertTrue(rusak.exists())
        self.assertTrue(rusak.vat == 'bukan-npwp' or 'bukan-npwp' in str(rusak.comment), 'NPWP yang ditolak tetap terbaca di catatannya')

    def test_odd_numbers_are_kept_but_recognise_nobody(self):
        self.tables['res.partner'].append(partner(41, 'PT Nomor Aneh', phone='0812 3456 0001', mobile='12345', phone2='+62 812-3456-0001', mobile2='98765'))
        self.addCleanup(self.tables['res.partner'].pop)
        with self.source():
            mine = self.ready()
            self.work(mine)
        aneh = self.here(mine, 41)
        self.assertEqual(aneh.phone, '0812 3456 0001')
        self.assertEqual({(alias.kind, alias.value) for alias in aneh.partner_alias_ids}, {('name', '12345'), ('name', '98765')})

    def test_a_foreign_region_is_not_lost(self):
        self.tables['res.country'].append({'id': 200, 'code': 'CN'})
        self.tables['res.country.state'] += [{'id': 700, 'code': 'GDG', 'name': 'Guangdong', 'country_id': [200, 'China']}, {'id': 701, 'code': 'DKI', 'name': 'DKI Jakarta', 'country_id': [100, 'Indonesia']}]
        self.tables['res.partner'] += [partner(42, 'Shenzhen Co', country_id=[200, 'China'], state_id=[700, 'Guangdong (CN)']), partner(43, 'PT Ibu Kota', country_id=[100, 'Indonesia'], state_id=[701, 'DKI Jakarta (ID)'])]
        for model, count in (('res.country', 1), ('res.country.state', 2), ('res.partner', 2)):
            self.addCleanup(self.tables[model].__delitem__, slice(-count, None))
        with self.source():
            mine = self.ready()
            self.work(mine)
        self.assertEqual((self.here(mine, 42).state_id.name, self.here(mine, 42).state_id.country_id.code), ('Guangdong', 'CN'))
        self.assertEqual(self.here(mine, 43).state_id.code, 'JK')

    def test_a_dash_is_not_a_name(self):
        self.tables['res.partner'] += [partner(44, '-', email='bekasi@contoh.example.com'), partner(45, '.')]
        self.addCleanup(self.tables['res.partner'].__delitem__, slice(-2, None))
        with self.source():
            mine = self.ready()
            self.work(mine)
        self.assertEqual((self.here(mine, 44).name, self.here(mine, 45).name), ('bekasi@contoh.example.com', 'Tanpa nama 45'))

    def test_what_failed_is_tried_again(self):
        with self.source():
            mine = self.ready()
            with patch.object(type(self.env['clickerp.migration.partner']), '_tax_number', side_effect=ValueError('rusak')), self.assertLogs('odoo.addons.clickerp_migration', 'WARNING'):
                self.work(mine)
            self.assertEqual((self.report(mine)['failed'], self.report(mine)['settled']), (3, False))
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertEqual((self.report(mine)['failed'], self.report(mine)['settled']), (0, True))

    def test_a_circle_of_parents_is_broken_up(self):
        extra = [partner(50, 'A', parent_id=[51, 'B'], commercial_partner_id=[50, 'A']), partner(51, 'B', parent_id=[50, 'A'], commercial_partner_id=[50, 'A'])]
        self.tables['res.partner'] += extra
        self.addCleanup(self.tables['res.partner'].__delitem__, slice(-2, None))
        with self.source():
            mine = self.ready()
            self.work(mine)
        self.assertEqual(self.here(mine, 51).parent_id, self.here(mine, 50))
        self.assertTrue(self.report(mine)['settled'])

    def test_unused_contacts_leave_the_list_until_used(self):
        with self.source():
            mine = self.ready()
            self.work(mine)
        action = self.env.ref('contacts.action_contacts')._get_action_dict()
        self.assertIn('search_default_hide_never_used', action['context'])
        kopi = self.here(mine, 20)
        self.env['sale.order'].create({'partner_id': kopi.id, 'company_id': self.company.id})
        self.assertFalse(kopi.never_used)

    def test_finishing_locks_and_forgets(self):
        with self.source():
            mine = self.ready()
            with self.assertRaisesRegex(UserError, 'Belum bisa disahkan'):
                self.api().finish()
            self.work(mine)
            self.api().finish()
            self.assertEqual((mine.state, mine.key_token), ('done', False))
            item = self.env['clickerp.migration.item']._find(mine, 'partner', ('source_id', '=', 10))
            self.assertTrue(item.res_id)
            self.assertFalse(item.payload or item.keys or item.written)
            with self.assertRaisesRegex(UserError, 'disahkan'):
                self.api().start(self.admin.id, self.admin.id)
            with self.assertRaisesRegex(UserError, 'disahkan'):
                self.linked()
