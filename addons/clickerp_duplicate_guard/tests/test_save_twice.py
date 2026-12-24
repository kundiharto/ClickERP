from base64 import b64encode

from psycopg2.errors import SerializationFailure

from odoo import sql_db
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import GuardCommon


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestSaveTwice(GuardCommon):
    """Klien mengirim ulang simpanan yang jawabannya hilang di jalan; kuncinya sama."""

    def setUp(self):
        super().setUp()
        self.Lead = self.env['crm.lead'].with_context(clickerp_save_key='kunci-uji')

    def count(self):
        return self.env['crm.lead'].search_count([('name', '=', 'Simpan Dua Kali Uji')])

    def test_resent_save_returns_the_first_record(self):
        vals = {'name': 'Simpan Dua Kali Uji', 'tag_ids': [(0, 'virtual_1', {'name': 'Label uji ganda'})]}
        first = self.Lead.web_save(dict(vals), {'name': {}})
        again = self.Lead.web_save(dict(vals), {'name': {}})
        self.assertEqual(first, again)
        self.assertEqual(self.count(), 1)

    def test_offline_queue_replay(self):
        vals = {'name': 'Simpan Dua Kali Uji'}
        self.Lead.web_save(dict(vals), {})
        self.Lead.web_save_offline(dict(vals), [], {}, {}, ['name'], ['name'])
        self.assertEqual(self.count(), 1)

    def test_changed_content_is_not_lost_silently(self):
        self.Lead.web_save({'name': 'Simpan Dua Kali Uji'}, {})
        with self.assertRaisesRegex(UserError, 'Simpan Dua Kali Uji'):
            self.Lead.web_save({'name': 'Simpan Dua Kali Uji', 'description': 'tambahan'}, {})
        self.assertEqual(self.count(), 1)

    def test_deleted_record_can_be_saved_again(self):
        first = self.Lead.web_save({'name': 'Simpan Dua Kali Uji'}, {})
        self.env['crm.lead'].browse(first[0]['id']).unlink()
        self.Lead.web_save({'name': 'Simpan Dua Kali Uji'}, {})
        self.assertEqual(self.count(), 1)

    def test_other_key_other_user_or_no_key(self):
        vals = {'name': 'Simpan Dua Kali Uji'}
        self.Lead.web_save(dict(vals), {})
        self.Lead.with_context(clickerp_save_key='kunci-lain').web_save(dict(vals), {})
        self.Lead.with_user(self.new_user('sales_ganda', 'sales_team.group_sale_manager')).web_save(dict(vals), {})
        self.env['crm.lead'].web_save(dict(vals), {})
        self.assertEqual(self.count(), 4)

    def test_same_moment(self):
        """Dua permintaan pada saat yang sama: yang kedua gagal serialisasi, lalu Odoo mengulangnya dan melihat simpanan pertama."""
        Key = self.env['clickerp.duplicate.key']
        db = sql_db.db_connect(self.env.cr.dbname)
        with db.cursor() as one, db.cursor() as two:
            two.execute('SELECT 1')   # transaksi kedua sudah berjalan sebelum yang pertama selesai
            Key.with_env(self.env(cr=one))._touch('uji|bersamaan')
            one.commit()
            try:
                with self.assertRaises(SerializationFailure), self.assertLogs('odoo.sql_db', 'ERROR'):
                    Key.with_env(self.env(cr=two))._touch('uji|bersamaan')
            finally:
                two.rollback()
                one.execute('DELETE FROM clickerp_duplicate_key WHERE name = %s', [Key._digest('uji|bersamaan')])
                one.commit()


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestImportTwice(GuardCommon):

    OPTIONS = {'has_headers': True, 'separator': ',', 'quoting': '"', 'encoding': 'utf-8', 'date_format': '', 'datetime_format': '',
               'float_thousand_separator': ',', 'float_decimal_separator': '.', 'advanced': False, 'keep_matches': False, 'skip': 0}

    def load(self, rows, fields=('name', 'contact_name'), model='crm.lead', dryrun=False, **options):
        text = '\n'.join([','.join(fields), *(','.join(r) for r in rows)])
        wizard = self.env['base_import.import'].create({'res_model': model, 'file': b64encode(text.encode()).decode(), 'file_name': 'uji.csv', 'file_type': 'text/csv'})
        return wizard.execute_import(list(fields), list(fields), {**self.OPTIONS, **options}, dryrun=dryrun)

    def count(self):
        return self.env['crm.lead'].search_count([('name', '=like', 'Impor Uji%')])

    ROWS = [('Impor Uji 1', 'Ani'), ('Impor Uji 2', 'Budi')]

    def test_same_file_is_held(self):
        self.assertEqual(len(self.load(self.ROWS)['ids']), 2)
        again = self.load(self.ROWS)
        self.assertFalse(again.get('ids'))
        self.assertIn('sudah', again['messages'][0]['message'])
        self.assertEqual(self.count(), 2)

    def test_dry_run_reports_it_and_is_not_recorded(self):
        self.assertFalse(self.load(self.ROWS, dryrun=True)['messages'])
        self.assertTrue(self.load(self.ROWS)['ids'])
        self.assertTrue(self.load(self.ROWS, dryrun=True)['messages'])

    def test_allowed_after_the_data_is_deleted(self):
        ids = self.load(self.ROWS)['ids']
        self.env['crm.lead'].browse(ids).unlink()
        self.assertTrue(self.load(self.ROWS)['ids'])

    def test_other_rows_or_failed_import(self):
        self.assertTrue(self.load(self.ROWS)['ids'])
        self.assertTrue(self.load([('Impor Uji 3', 'Cici')])['ids'])
        bad = [('Impor Uji 4', 'bukan-angka')]
        self.assertFalse(self.load(bad, fields=('name', 'color'))['ids'])
        self.assertIn('bukan-angka', str(self.load(bad, fields=('name', 'color'))['messages']))

    def test_second_batch_of_one_file(self):
        first = self.load(self.ROWS, limit=1)
        self.assertEqual(first['nextrow'], 1)
        self.assertTrue(self.load(self.ROWS, limit=1, skip=1)['ids'])
        self.assertEqual(self.count(), 2)

    def test_updating_by_external_id_may_repeat(self):
        rows = [('uji_ganda.lead_1', 'Impor Uji 1')]
        self.assertTrue(self.load(rows, fields=('id', 'name'))['ids'])
        self.assertTrue(self.load(rows, fields=('id', 'name'))['ids'])
        self.assertEqual(self.count(), 1)

    def test_official_number_is_held_in_import(self):
        self.env['hr.employee'].create({'name': 'Rina Uji', 'identification_id': '3174012305900001'})
        result = self.load([('Rina Dua', '3174012305900001')], fields=('name', 'identification_id'), model='hr.employee')
        self.assertFalse(result['ids'])
        self.assertIn('Rina Uji', result['messages'][0]['message'])
