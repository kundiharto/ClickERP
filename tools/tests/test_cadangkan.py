"""Bagian pencadangan yang tidak membutuhkan database: memilih yang disimpan, menyalin lampiran, dan merapikan.

Pencadangan dan pemulihan database diuji lewat tools/uji_cadangan.sh, yang menyalakan PostgreSQL percobaannya sendiri."""
import gzip
import hashlib
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'cadangkan.sh'


def run(*args, stdin='', **env):
    return subprocess.run(['sh', str(SCRIPT), *map(str, args)], input=stdin, capture_output=True, text=True, env={**os.environ, **env})


class Pilih(unittest.TestCase):
    """Tujuh harian, empat mingguan, enam bulanan."""

    def pick(self, names, daily=7, weekly=4, monthly=6):
        done = run('pilih', daily, weekly, monthly, stdin='\n'.join(names) + '\n')
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.split()

    def nightly(self, days, last=datetime(2026, 12, 28, 1, 0)):
        return [(last - timedelta(days=d)).strftime('clickerp-%Y%m%d-%H%M') for d in range(days)]

    def test_everything_is_kept_while_there_are_few(self):
        names = self.nightly(5)
        self.assertEqual(sorted(self.pick(names)), sorted(names))

    def test_a_year_of_nights(self):
        names = self.nightly(400)
        kept = self.pick(names)
        self.assertEqual(kept[:7], names[:7])
        self.assertLessEqual(len(kept), 17)
        months = {name[9:15] for name in kept}
        self.assertTrue({'202612', '202611', '202610', '202609', '202608', '202607'} <= months)
        self.assertNotIn('202606', months)

    def test_every_backup_of_the_last_two_days_stays(self):
        """Yang dibuat sebelum impor besar tidak boleh tergusur oleh yang dibuat sesudahnya."""
        recent = ['clickerp-20261228-1530', 'clickerp-20261228-0955', 'clickerp-20261228-0100', 'clickerp-20261227-1400', 'clickerp-20261227-0100']
        older = ['clickerp-20261226-1700', 'clickerp-20261226-0100']
        self.assertEqual(self.pick(recent + older, 3, 0, 0), recent + older[:1], 'hari yang lebih lama cukup yang terakhir')
        self.assertEqual(self.pick(recent + older, 1, 0, 0), recent)

    def test_two_days_across_the_new_year(self):
        self.assertEqual(self.pick(['clickerp-20270101-0100', 'clickerp-20261231-0900', 'clickerp-20261231-0100'], 1, 0, 0),
                         ['clickerp-20270101-0100', 'clickerp-20261231-0900', 'clickerp-20261231-0100'])

    def test_a_gap_does_not_empty_the_shelf(self):
        """Server mati sebulan: yang tersisa tetap yang terbaru, bukan yang masih muda."""
        names = self.nightly(10, datetime(2026, 11, 1, 1, 0))
        self.assertEqual(self.pick(names)[:7], names[:7])

    def test_other_files_are_never_chosen(self):
        self.assertEqual(self.pick(['clickerp-20261228-0100', 'clickerp-20261228-0911-sebelum-rilis', 'gaji.xlsx']), ['clickerp-20261228-0100'])


class Berkas(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.live, self.shelf = self.root / 'filestore', self.root / 'rak folder'
        self.live.mkdir()
        (self.shelf / 'harian').mkdir(parents=True)

    def put(self, content, name=None):
        digest = name or hashlib.sha1(content).hexdigest()
        path = self.live / digest[:2] / digest
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(content)
        return f'{digest[:2]}/{digest}'

    def copy(self):
        return run('berkas', self.live, self.shelf / 'berkas', self.root / 'daftar')

    def kept(self):
        return sorted(str(p.relative_to(self.shelf / 'berkas')) for p in (self.shelf / 'berkas').rglob('*') if p.is_file())

    def test_only_new_files_are_copied(self):
        first = self.put(b'faktur')
        self.assertEqual(self.copy().stdout.split(), ['1', '0'])
        before = (self.shelf / 'berkas' / first).stat().st_ino
        second = self.put(b'bon')
        (self.live / 'checklist' / 'ab').mkdir(parents=True)
        (self.live / 'checklist' / 'ab' / ('ab' + '0' * 38)).write_bytes(b'')
        self.assertEqual(self.copy().stdout.split(), ['1', '0'])
        self.assertEqual(self.kept(), sorted([first, second]))
        self.assertEqual((self.shelf / 'berkas' / first).stat().st_ino, before)
        self.assertEqual((self.root / 'daftar').read_text().split(), sorted([first, second]))

    def test_a_damaged_file_is_reported_and_not_shelved(self):
        good = self.put(b'utuh')
        self.put(b'rusak', name='ab' + '1' * 38)
        self.assertEqual(self.copy().stdout.split(), ['1', '1'])
        self.assertEqual(self.kept(), [good])

    def test_missing_folder_is_an_error(self):
        self.live.rmdir()
        self.assertNotEqual(self.copy().returncode, 0)

    # ------------------------------------------------------------------ merapikan
    def backup(self, name, files):
        (self.shelf / 'harian' / f'{name}.dump').write_bytes(b'isi')
        (self.shelf / 'harian' / f'{name}.info').write_text('tabel=1\n')
        with gzip.open(self.shelf / 'harian' / f'{name}.daftar.gz', 'wt') as handle:
            handle.write(''.join(f'{f}\n' for f in files))

    def test_old_backups_go_together_with_files_nobody_needs(self):
        old, shared, new = self.put(b'lama'), self.put(b'bersama'), self.put(b'baru')
        self.copy()
        self.backup('clickerp-20261101-0100', [old, shared])
        self.backup('clickerp-20261228-0100', [shared, new])
        stranger = self.shelf / 'harian' / 'clickerp-20261228-0911-sebelum-rilis.dump'
        stranger.write_bytes(b'milik orang')
        done = run('rapikan', self.shelf, 1, 0, 0)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.kept(), sorted([shared, new]))
        self.assertEqual(sorted(p.name for p in (self.shelf / 'harian').iterdir()),
                         ['clickerp-20261228-0100.daftar.gz', 'clickerp-20261228-0100.dump', 'clickerp-20261228-0100.info', stranger.name])

    def test_files_stay_when_a_list_cannot_be_read(self):
        """Daftar yang rusak berarti tidak ada yang tahu lampiran mana yang masih dibutuhkan."""
        first, second = self.put(b'satu'), self.put(b'dua')
        self.copy()
        self.backup('clickerp-20261228-0100', [first])
        (self.shelf / 'harian' / 'clickerp-20261228-0100.daftar.gz').write_bytes(b'bukan gzip')
        self.assertNotEqual(run('rapikan', self.shelf, 7, 4, 6).returncode, 0)
        self.assertEqual(self.kept(), sorted([first, second]))


class TempatKedua(unittest.TestCase):

    def test_an_unmarked_folder_is_not_used(self):
        """Disk luar yang tercabut meninggalkan folder kosong. Menulis ke sana hanya memenuhi disk yang sama."""
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotEqual(run('tersambung', folder).returncode, 0)
            (Path(folder) / '.clickerp-cadangan').touch()
            self.assertEqual(run('tersambung', folder).returncode, 0)


if __name__ == '__main__':
    unittest.main()
