import re
import time
from datetime import date, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools.misc import file_open

from ..models.ready import SOURCES
from .common import COST, JUNE, SalesReportCommon
from .test_access import PERIOD


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestReady(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mine = cls.full()

    def setUp(self):
        super().setUp()
        self.enterContext(self.registry_test_mode())
        # Catatan perubahan PostgreSQL baru bergerak setelah transaksi disimpan, jadi di tes nilainya diatur.
        self.mark = 'awal'
        self.Ready = self.env['clickerp.sales.report.ready']
        self.startPatcher(patch.object(type(self.Ready), '_stamp', lambda _self: self.mark))
        self.startPatcher(patch.object(self.env.registry['ir.cron'], '_commit_progress', lambda *args, **kwargs: 60.0))

    def view(self, user, page='team', fresh=False, **params):
        return self.env['clickerp.sales.report.page'].with_user(user).with_context(allowed_company_ids=self.company.ids).view_page(page, {**PERIOD, **params}, fresh)

    def direct(self, user, page='team', **params):
        return self.env['clickerp.sales.report.page'].with_user(user).with_context(allowed_company_ids=self.company.ids).get_page(page, {**PERIOD, **params})

    def quiet(self):
        """Membaca dokumen selama blok ini dianggap kesalahan."""
        return patch.object(type(self.env['clickerp.sales.report.facts']), '_load', side_effect=AssertionError('tidak boleh menghitung ulang'))

    def rows(self, **values):
        return self.Ready.sudo().search([('company_id', '=', self.company.id), *((k, '=', v) for k, v in values.items())])

    def age(self, **delta):
        self.rows().at = fields.Datetime.now() - timedelta(**delta)

    def prepare(self):
        return self.Ready.sudo().with_context(allowed_company_ids=self.company.ids)._prepare(time.monotonic() + 60)

    # ------------------------------------------------------------------ membuka
    def test_01_same_numbers_as_direct(self):
        """Yang tampil dari rekapan sama persis dengan yang dihitung langsung, di semua halaman dan cakupan."""
        self.boss.sudo().group_ids += self.env.ref(COST)
        for page, params in (('team', {}), ('executive', {}), ('team', {'scope': f'team:{self.north.id}'}), ('user', {'scope': f'user:{self.ani.id}'}), ('documents', {'metric': 'net_sales', 'scope': 'org:0'}),
                             ('documents', {'metric': 'queue_sq', 'scope': 'org:0'}), ('team', {'kind': 'year', 'number': 1})):
            with self.subTest(page=page, params=params):
                first = self.view(self.boss, page, **params)
                with self.quiet():
                    again = self.view(self.boss, page, **params)
                self.assertEqual(first, again)
                self.assertFalse(again.pop('stale'))
                again.pop('updated_at')
                self.assertEqual(again, self.direct(self.boss, page, **params))

    def test_02_shared_between_people_but_never_across_rights(self):
        self.view(self.boss)
        self.view(self.boss, 'user', scope=f'user:{self.ani.id}')
        other = self.person('direktur_dua', 'base.group_user', 'clickerp_sales_marketing_report.group_org', COST)
        with self.quiet():
            self.assertNotIn('Perlu hak lihat biaya', str(self.view(other)))
            self.assertIn('Perlu hak lihat biaya', str(self.view(self.boss)), 'angka laba tetap tertutup walau rekapannya sama')
            self.view(self.ani, 'user', scope=f'user:{self.ani.id}')
            for user, page, params in ((self.ani, 'team', {'scope': 'org:0'}), (self.budi, 'user', {'scope': f'user:{self.ani.id}'}), (self.leader, 'team', {'scope': f'team:{self.south.id}'})):
                with self.assertRaises(AccessError):
                    self.view(user, page, **params)
        self.assertFalse(self.Ready.with_user(self.boss).has_access('read'), 'isinya tidak bisa dibaca di luar layar laporan')
        badge = self.env['hr.employee'].sudo().create({'name': 'Ani Uji', 'user_id': self.ani.id, 'company_id': self.company.id, 'barcode': 'RAHASIA77'})
        self.view(self.ani, 'user', fresh=True, scope=f'user:{self.ani.id}')
        with self.quiet():
            self.assertIn(badge.barcode, str(self.view(self.ani, 'user', scope=f'user:{self.ani.id}')))
            self.assertNotIn(badge.barcode, str(self.view(self.boss, 'user', scope=f'user:{self.ani.id}')))

    def test_03_shown_first_then_renewed_only_when_something_changed(self):
        before = self.view(self.boss)
        self.age(hours=9)
        with self.quiet():
            self.assertFalse(self.view(self.boss)['stale'], 'tidak ada yang berubah, jadi tidak perlu dihitung ulang')
        self.full(lines=[(self.tool, 7, 1000)])
        self.mark = 'berubah'
        with self.quiet():
            old = self.view(self.boss)
        self.assertTrue(old['stale'])
        self.assertEqual(old['sections'], before['sections'])
        new = self.view(self.boss, fresh=True)
        self.assertFalse(new['stale'])
        self.assertNotEqual(new['sections'], before['sections'])
        self.assertGreater(new['updated_at'], old['updated_at'])
        self.mark = 'berubah lagi'
        self.assertFalse(self.view(self.boss)['stale'], 'baru saja dihitung')

    def test_04_settings_and_day_make_it_stale(self):
        policy = self.env['clickerp.sales.report.policy']._for(self.company)
        self.env.flush_all()
        # jam ubah dalam satu transaksi selalu sama, jadi pengaturan awalnya dimundurkan dulu
        self.env.cr.execute("UPDATE clickerp_sales_report_policy SET write_date = write_date - interval '1 day' WHERE id = %s", [policy.id])
        self.env.invalidate_all()
        self.assertFalse(self.view(self.boss)['stale'])
        policy.retention_months = 6
        self.assertTrue(self.view(self.boss)['stale'])
        self.assertFalse(self.view(self.boss, fresh=True)['stale'])
        self.assertFalse(self.view(self.boss)['stale'])
        with patch.object(type(self.env['clickerp.sales.report.facts']), '_today', lambda _self: date(2026, 7, 21)):
            self.assertTrue(self.view(self.boss)['stale'], 'umur piutang dan antrean berubah setiap hari')

    def test_05_locked_and_future_are_not_stored(self):
        self.view(self.boss, year=2027)
        self.assertFalse(self.rows())
        admin = self.env.user
        report = self.env['clickerp.sales.report']._prepare(JUNE)
        report.company_code = 'UJI'
        report.action_lock()
        with self.quiet():
            page = self.view(admin, scope='org:0')
        self.assertTrue(page['locked'])
        self.assertFalse(page['stale'])
        self.assertFalse(self.rows())

    # ------------------------------------------------------------------ menyiapkan
    def test_06_prepared_before_anyone_opens(self):
        self.assertTrue(self.prepare())
        with self.quiet():
            for page, params in (('team', {}), ('executive', {'number': 7}), ('team', {'kind': 'quarter', 'number': 3}), ('executive', {'kind': 'year', 'number': 1}), ('team', {'scope': f'team:{self.north.id}'}),
                                 ('user', {'scope': f'user:{self.ani.id}', 'number': 7})):
                self.assertFalse(self.view(self.boss, page, **params)['stale'])
        ready = self.view(self.boss)
        self.assertEqual(ready['sections'], self.direct(self.boss)['sections'])

    def test_07_only_what_changed_is_prepared_again(self):
        self.prepare()
        with self.quiet():
            self.prepare()
        self.age(days=1)
        self.assertFalse(self.rows(kind='month', year=2026, part=5), 'belum ada dokumen pada bulan itu')
        self.mark = 'berubah'
        self.prepare()
        now = fields.Datetime.now() - timedelta(hours=1)
        self.assertGreater(self.rows(kind='month', year=2026, part=7, scope_type='org').at, now)
        self.assertGreater(self.rows(kind='year', year=2026, scope_type='org').at, now)
        quarter = self.rows(kind='quarter', year=2026, part=2, scope_type='org')
        self.assertLess(quarter.at, now, 'periode lama diperbarui saat dibuka, bukan setiap putaran')

    def test_08_stops_when_time_is_up(self):
        self.assertFalse(self.Ready.sudo().with_context(allowed_company_ids=self.company.ids)._prepare(time.monotonic() - 1))
        self.assertEqual(len(self.rows(scope_type='org')), 1)
        self.prepare()
        self.assertGreater(len(self.rows(scope_type='org')), 3)

    def test_09_every_source_is_watched(self):
        """Tabel baru di facts.py harus ikut diawasi. Bila tidak, perubahannya tidak memicu hitungan ulang."""
        with file_open('clickerp_sales_marketing_report/models/facts.py') as source:
            tables = set(re.findall(r'\b(?:FROM|JOIN)\s+([a-z][a-z_]{3,})', source.read()))
        self.assertGreater(len(tables), 20)
        self.assertFalse(tables - set(SOURCES))

    def test_10_document_list_keeps_the_full_count(self):
        with patch('odoo.addons.clickerp_sales_marketing_report.models.ready.LIMIT', 1):
            self.full(date(2026, 6, 11))
            self.view(self.boss)
        model, rows, count = self.rows(scope_type='org').sudo().documents['so_count']
        self.assertEqual((model, len(rows), count), ('sale.order', 1, 2))
