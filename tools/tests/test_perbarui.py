"""Memperbarui ClickERP yang sudah terpasang: hanya modul yang tertinggal, selalu dicadangkan dulu, dan servernya selalu dinyalakan lagi."""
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
    "compose version") exit 0;;
    *psql*) if [ -f "$SELESAI" ]; then cat "$SESUDAH"; else cat "$TERPASANG"; fi;;
    *"cadangan sekali"*) exit "${CADANGAN:-0}";;
    *stop-after-init*) [ "${GAGAL:-0}" = 0 ] && touch "$SELESAI"; exit "${GAGAL:-0}";;
esac
'''


class TestPerbarui(unittest.TestCase):

    def setUp(self):
        self.rumah = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.rumah)
        (self.rumah / 'tools').mkdir()
        shutil.copy(AKAR / 'tools/perbarui.sh', self.rumah / 'tools')
        for modul, versi in (('clickerp_a', '20.0.0.2.0'), ('clickerp_b', '20.0.0.1.0')):
            (self.rumah / 'addons' / modul).mkdir(parents=True)
            (self.rumah / 'addons' / modul / '__manifest__.py').write_text(f"{{\n    'name': 'X',\n    'version': '{versi}',\n}}\n")
        (self.rumah / '.env').write_text('POSTGRES_PASSWORD=rahasia\n')
        bin_ = self.rumah / 'bin'
        bin_.mkdir()
        for nama, isi in (('docker', DOCKER), ('git', '#!/bin/sh\necho "git $*" >> "$CATATAN"\n')):
            (bin_ / nama).write_text(isi)
            (bin_ / nama).chmod(0o755)
        (self.rumah / 'terpasang').write_text('clickerp_a 20.0.0.1.0\nclickerp_b 20.0.0.1.0\nclickerp_hilang 20.0.0.1.0\n')
        (self.rumah / 'sesudah').write_text('clickerp_a 20.0.0.2.0\nclickerp_b 20.0.0.1.0\n')

    def jalan(self, *isi, **lain):
        env = {**os.environ, 'PATH': f"{self.rumah / 'bin'}:{os.environ['PATH']}", 'CATATAN': str(self.rumah / 'catatan'), 'TERPASANG': str(self.rumah / 'terpasang'), 'SESUDAH': str(self.rumah / 'sesudah'), 'SELESAI': str(self.rumah / 'selesai'), **lain}
        hasil = subprocess.run([str(self.rumah / 'tools/perbarui.sh'), *isi], env=env, capture_output=True, text=True)
        catatan = self.rumah / 'catatan'
        return hasil, catatan.read_text() if catatan.exists() else ''

    def test_hanya_yang_tertinggal(self):
        hasil, panggilan = self.jalan()
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertIn('-u clickerp_a --stop-after-init', panggilan)
        self.assertLess(panggilan.index('cadangan sekali'), panggilan.index('stop web'))
        self.assertLess(panggilan.index('stop web'), panggilan.index('-u clickerp_a'))
        self.assertGreater(panggilan.index('up -d web'), panggilan.index('-u clickerp_a'))
        self.assertNotIn('rahasia', hasil.stdout + hasil.stderr)

    def test_periksa_tidak_mengubah_apa_pun(self):
        hasil, panggilan = self.jalan('periksa')
        self.assertIn('clickerp_a: 20.0.0.1.0 menjadi 20.0.0.2.0', hasil.stdout)
        self.assertNotIn('stop', panggilan)
        self.assertNotIn('cadangan', panggilan)

    def test_sudah_terbaru(self):
        (self.rumah / 'terpasang').write_text('clickerp_a 20.0.0.2.0\n')
        hasil, panggilan = self.jalan()
        self.assertIn('sudah versi terbaru', hasil.stdout)
        self.assertNotIn('stop web', panggilan)

    def test_cadangan_gagal_berarti_batal(self):
        hasil, panggilan = self.jalan(CADANGAN='1')
        self.assertEqual(hasil.returncode, 1)
        self.assertNotIn('stop web', panggilan)

    def test_gagal_pun_servernya_dinyalakan_lagi(self):
        hasil, panggilan = self.jalan(GAGAL='1')
        self.assertEqual(hasil.returncode, 1)
        self.assertIn('up -d web', panggilan)


if __name__ == '__main__':
    unittest.main()
