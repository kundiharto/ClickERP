"""Server hidup lagi sendiri setelah komputernya mati: susunan layanannya, dan alat pemasangnya di server Linux."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

AKAR = Path(__file__).resolve().parents[2]
ALAT = AKAR / 'tools/mulai_sendiri.sh'


def layanan():
    """{nama: teksnya}. Dibaca tanpa pustaka YAML, supaya tes ini jalan di mana saja."""
    isi = (AKAR / 'docker-compose.yml').read_text(encoding='utf-8').split('\nservices:\n')[-1].split('\nvolumes:\n')[0]
    isi = isi.removeprefix('services:\n')
    potongan = re.split(r'^  (\w+):\n', isi, flags=re.M)
    return dict(zip(potongan[1::2], potongan[2::2]))


class TestSusunan(unittest.TestCase):

    def test_semua_layanan_mulai_ulang_sendiri(self):
        semua = layanan()
        self.assertEqual(set(semua), {'db', 'web', 'cadangan'})
        for nama, isi in semua.items():
            self.assertIn('restart: unless-stopped', isi, nama)

    def test_aplikasi_menunggu_databasenya_siap(self):
        semua = layanan()
        self.assertIn('pg_isready', semua['db'])
        self.assertRegex(semua['web'], r'depends_on:\n\s+db:\n\s+condition: service_healthy')
        self.assertIn('/web/health', semua['web'])


class TestAlat(unittest.TestCase):

    def siapkan(self, sistem='Linux', docker='enabled', akar=False, tidur='static'):
        rumah = Path(tempfile.mkdtemp())
        self.catatan = rumah / 'dipanggil'
        self.catatan.touch()
        for nama, isi in {'uname': f'echo {sistem}', 'id': f'echo {0 if akar else 1000}', 'sudo': 'exit 1',
                          'systemctl': f'case "$1 $2" in "is-enabled docker") echo {docker};; "is-enabled sleep.target") echo {tidur};; esac',
                          'docker': 'case "$1" in ps) echo clickerp-odoo-db-1; echo clickerp-odoo-web-1; echo web-lain-1;; inspect) echo "no healthy";; esac'}.items():
            berkas = rumah / nama
            berkas.write_text(f'#!/bin/sh\necho "{nama} $*" >> "{self.catatan}"\n{isi}\n')
            berkas.chmod(0o755)
        self.lingkungan = {**os.environ, 'PATH': f'{rumah}:/usr/bin:/bin'}

    def jalankan(self, *perintah):
        return subprocess.run(['sh', str(ALAT), *perintah], env=self.lingkungan, capture_output=True, text=True, timeout=20)

    def test_memeriksa_tidak_mengubah_apa_pun(self):
        self.siapkan(docker='disabled')
        hasil = self.jalankan('periksa')
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertNotRegex(self.catatan.read_text(), r'docker update|systemctl (enable|mask)')
        self.assertIn('sudo systemctl enable --now docker', hasil.stdout)
        self.assertIn('BIOS', hasil.stdout, 'komputernya sendiri juga harus menyala')

    def test_memasang_tanpa_hak_administrator(self):
        self.siapkan(docker='disabled')
        hasil = self.jalankan('pasang')
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        panggilan = self.catatan.read_text()
        self.assertIn('docker update --restart unless-stopped clickerp-odoo-db-1 clickerp-odoo-web-1\n', panggilan, 'layanan milik aplikasi lain tidak disentuh')
        self.assertNotRegex(panggilan, r'^sudo|systemctl enable', 'yang butuh sandi hanya ditulis, tidak dijalankan')
        self.assertIn('sudo systemctl enable --now docker', hasil.stdout)

    def test_memasang_sebagai_administrator(self):
        self.siapkan(docker='disabled', akar=True)
        self.assertEqual(self.jalankan('pasang').returncode, 0)
        self.assertIn('systemctl enable --now docker', self.catatan.read_text())

    def test_yang_sudah_benar_tidak_disuruh_lagi(self):
        self.siapkan(tidur='masked')
        hasil = self.jalankan('periksa')
        self.assertNotIn('sudo', hasil.stdout)

    def test_komputer_yang_bisa_tidur_disebut(self):
        self.siapkan()
        self.assertIn('sudo systemctl mask sleep.target suspend.target hibernate.target', self.jalankan('periksa').stdout)

    def test_bukan_linux(self):
        self.siapkan(sistem='Darwin')
        hasil = self.jalankan('periksa')
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertIn('server Linux', hasil.stdout)
        self.assertNotIn('systemctl', self.catatan.read_text())

    def test_perintah_salah_dijelaskan(self):
        self.siapkan()
        hasil = self.jalankan('apa')
        self.assertEqual(hasil.returncode, 2)
        self.assertIn('periksa', hasil.stderr)


if __name__ == '__main__':
    unittest.main()
