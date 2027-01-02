"""Memuat daftar wilayah Indonesia: satu perintah, hasilnya dihitung ulang, dan kegagalan unduhan tidak dianggap berhasil."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

AKAR = Path(__file__).resolve().parents[2]

DOCKER = '''#!/bin/sh
echo "$*" >> "$CATATAN"
case "$*" in
    *psql*) cat "$JUMLAH";;
    *seed_addresses*) echo "$SESUDAH" > "$JUMLAH"; exit "${GAGAL:-0}";;
esac
'''


class TestWilayah(unittest.TestCase):

    def setUp(self):
        self.rumah = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.rumah)
        (self.rumah / 'tools').mkdir()
        shutil.copy(AKAR / 'tools/wilayah.sh', self.rumah / 'tools')
        (self.rumah / '.env').write_text('POSTGRES_PASSWORD=rahasia\n')
        (self.rumah / 'bin').mkdir()
        (self.rumah / 'bin/docker').write_text(DOCKER)
        (self.rumah / 'bin/docker').chmod(0o755)
        (self.rumah / 'jumlah').write_text('0 0 0\n')

    def jalan(self, *isi, **lain):
        env = {**os.environ, 'PATH': f"{self.rumah / 'bin'}:{os.environ['PATH']}", 'CATATAN': str(self.rumah / 'catatan'), 'JUMLAH': str(self.rumah / 'jumlah'), 'SESUDAH': '514 7285 83762', **lain}
        hasil = subprocess.run([str(self.rumah / 'tools/wilayah.sh'), *isi], env=env, capture_output=True, text=True)
        return hasil, (self.rumah / 'catatan').read_text()

    def test_dimuat_tanpa_menghentikan_server(self):
        hasil, panggilan = self.jalan('uji')
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertIn('-d uji', panggilan)
        self.assertIn('--countries ID --only kemendagri --download', panggilan)
        self.assertNotIn('stop', panggilan)
        self.assertIn('514 kota dan kabupaten', hasil.stdout)
        self.assertNotIn('rahasia', hasil.stdout + hasil.stderr)

    def test_unduhan_gagal_disebut_gagal(self):
        hasil, _panggilan = self.jalan(SESUDAH='0 0 0')
        self.assertEqual(hasil.returncode, 1)
        self.assertIn('internet', hasil.stderr)

    def test_perintah_gagal(self):
        hasil, _panggilan = self.jalan(GAGAL='3', SESUDAH='0 0 0')
        self.assertEqual(hasil.returncode, 1)


if __name__ == '__main__':
    unittest.main()
