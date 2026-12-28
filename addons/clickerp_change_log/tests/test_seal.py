import os
import tempfile
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import LogCommon


@tagged('post_install', '-at_install', 'clickerp_change_log')
class TestSeal(LogCommon):

    def setUp(self):
        super().setUp()
        self.Seal = self.env['clickerp.change.seal']
        folder = tempfile.mkdtemp()
        self.path = os.path.join(folder, 'log.jsonl')
        self.patch(type(self.Seal), '_file', lambda _self: self.path)
        for name in ('A', 'B', 'C'):
            self.env['res.partner.bank'].with_user(self.staff).create({'account_number': f'55{name}', 'partner_id': self.staff.partner_id.id})
        self.logs()

    def seal(self, copy=True):
        while self.Seal._seal():
            pass
        if copy:
            self.Seal._sync_file()

    def damage(self, query, *params):
        for table in ('clickerp_change_log', 'clickerp_change_seal'):
            self.env.cr.execute(f'ALTER TABLE {table} DISABLE TRIGGER USER')
        self.env.cr.execute(query, params)
        for table in ('clickerp_change_log', 'clickerp_change_seal'):
            self.env.cr.execute(f'ALTER TABLE {table} ENABLE TRIGGER USER')
        self.env.invalidate_all()

    def test_40_intact(self):
        self.seal()
        self.assertFalse(self.Log.search([('seal_id', '=', False)]))
        self.assertEqual(self.Seal._verify(), '')
        self.env['res.partner.bank'].search([('account_number', '=', '55A')]).account_number = '56A'
        self.logs()
        self.assertEqual(self.Seal._verify(), '', 'yang belum disegel tidak dianggap rusak')
        self.seal()
        self.assertEqual(self.Seal._verify(), '')
        self.assertTrue(os.path.getsize(self.path))

    def test_41_changed_in_the_database(self):
        self.seal()
        log = self.Log.search([], limit=1)
        self.damage("UPDATE clickerp_change_log SET user_name = 'Orang Lain' WHERE id = %s", log.id)
        self.assertIn('berubah', self.Seal._verify())

    def test_42_removed_from_the_database(self):
        self.seal()
        self.damage('DELETE FROM clickerp_change_log WHERE id = %s', self.Log.search([], limit=1).id)
        self.assertIn('yang tersisa', self.Seal._verify())

    def test_43_everything_rewritten(self):
        """Pemilik database menghapus segel terakhir beserta catatannya. Database-nya terlihat utuh, tetapi salinannya tidak cocok."""
        self.seal()
        last = self.Seal.search([], limit=1)
        self.damage('DELETE FROM clickerp_change_log WHERE seal_id = %s', last.id)
        self.damage('DELETE FROM clickerp_change_seal WHERE id = %s', last.id)
        self.assertIn('Salinan di luar database', self.Seal._verify())

    def old(self):
        """Seolah-olah segelnya sudah lama, jadi salinannya seharusnya ada."""
        self.damage("UPDATE clickerp_change_seal SET date = date - interval '2 hours'")

    def test_49_readable_name(self):
        self.seal()
        self.assertIn('Nomor', self.Seal.search([], limit=1).display_name)

    def test_44_failed_copy_is_repeated(self):
        with patch('builtins.open', side_effect=PermissionError(13, 'ditolak')), self.assertLogs('odoo.addons.clickerp_change_log.models.seal', 'ERROR'):
            self.seal()
        self.old()
        self.assertIn('belum ada', self.Seal._verify())
        self.Seal._sync_file()
        self.assertEqual(self.Seal._verify(), '')

    def test_46_file_removed_or_damaged(self):
        self.seal()
        self.old()
        os.remove(self.path)
        self.assertIn('belum ada atau sudah dihapus', self.Seal._verify())
        self.Seal._sync_file()
        with open(self.path, 'a') as handle:
            handle.write('{"seal": 1, "ha')
        self.assertIn('rusak di baris', self.Seal._verify())

    def test_47_forged_second_hash(self):
        """Log dan rantainya ditulis ulang, lalu sidik barunya ditambahkan ke berkas."""
        self.seal()
        last = self.Seal.search([], limit=1)
        with open(self.path, 'a') as handle:
            handle.write('{"seal": %s, "hash": "palsu"}\n' % last.id)
        self.assertIn('dua kali', self.Seal._verify())

    def test_48_after_a_restore(self):
        self.seal()
        self.env['res.partner.bank'].search([('account_number', '=', '55A')]).account_number = '57A'
        self.logs()
        self.seal()
        last = self.Seal.search([], limit=1)
        self.damage('DELETE FROM clickerp_change_log WHERE seal_id = %s', last.id)
        self.damage('DELETE FROM clickerp_change_seal WHERE id = %s', last.id)
        self.assertIn('Mulai Salinan Baru', self.Seal._verify())
        with self.assertRaises(AccessError):
            self.Seal.with_user(self.staff).action_restart_copy()
        self.Seal.with_user(self.admin).action_restart_copy()
        self.assertEqual(self.Seal._verify(), '')
        self.assertEqual(len(os.listdir(os.path.dirname(self.path))), 2, 'salinan lama tetap ada')
        self.assertEqual(self.Log.search([], limit=1).action, 'restart')

    def test_45_who_may_check(self):
        with self.assertRaises(AccessError):
            self.Seal.with_user(self.staff).action_verify()
        self.assertEqual(self.Seal.with_user(self.admin).action_verify()['params']['type'], 'success')
