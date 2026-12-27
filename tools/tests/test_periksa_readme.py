"""Tes pemeriksa README: python3 -m unittest discover -s tools/tests -p 'test_periksa_readme.py'"""
import importlib.util
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location('periksa_readme', ROOT / 'tools/periksa_readme.py')
alat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alat)

SEKARANG = datetime(2026, 12, 27, 16, 0)
RIWAYAT = '## 27 Desember 2026\n\n## 26 Desember 2026\n'


def readme(*waktu):
    return '## Pembaruan Terbaru\n\n| Waktu | Yang baru |\n|:---|:---|\n' + ''.join(f'| {w} | **Judul.** Isi. |\n' for w in waktu) + '\n## Lain\n'


class Pembaruan(unittest.TestCase):
    def periksa(self, *waktu):
        return '\n'.join(alat.periksa_pembaruan(readme(*waktu), RIWAYAT, SEKARANG))

    def test_benar(self):
        self.assertEqual(self.periksa('27 Desember 2026, 14.45 WIB', '27 Desember 2026, 14.45 WIB', '26 Desember 2026, 07.52 WIB'), '')

    def test_tulisan_waktu_salah(self):
        for salah in ('27 Desember 2026', '27 Desember 2026, 14:45 WIB', '27 Desember 2026, 14.45', '27 Des 2026, 14.45 WIB', '31 November 2026, 10.00 WIB', '27 Desember 2026, 24.10 WIB'):
            with self.subTest(salah):
                self.assertIn('waktu', self.periksa(salah))

    def test_urutan_masa_depan_dan_riwayat(self):
        self.assertIn('terbaru di atas', self.periksa('26 Desember 2026, 07.52 WIB', '27 Desember 2026, 14.45 WIB'))
        self.assertIn('belum terjadi', self.periksa('27 Desember 2026, 16.01 WIB'))
        self.assertIn('CHANGELOG', self.periksa('25 Desember 2026, 10.00 WIB'))

    def test_jumlah_dan_bagian(self):
        self.assertIn('paling banyak', self.periksa(*['27 Desember 2026, 14.45 WIB'] * 11))
        self.assertIn('kosong', self.periksa())
        self.assertIn('tidak ada', '\n'.join(alat.periksa_pembaruan('# README', RIWAYAT, SEKARANG)))


class Gambar(unittest.TestCase):
    def setUp(self):
        self.akar = Path(tempfile.mkdtemp(prefix='readme-'))
        self.addCleanup(shutil.rmtree, self.akar)
        self.folder = self.akar / 'docs/assets/layar'
        self.folder.mkdir(parents=True)
        (self.folder / 'a.webp').write_bytes(b'x')

    def periksa(self, teks):
        return '\n'.join(alat.periksa_gambar(self.akar, teks))

    def test_benar(self):
        self.assertEqual(self.periksa('<img src="docs/assets/layar/a.webp" alt="Layar A">'), '')

    def test_tidak_ada_atau_beda_huruf(self):
        self.assertIn('gambar tidak ada', self.periksa('<img src="docs/assets/layar/b.webp" alt="B">'))
        self.assertIn('gambar tidak ada', self.periksa('<img src="docs/assets/layar/A.webp" alt="A">'))
        self.assertIn('gambar tidak ada', self.periksa('<source srcset="docs/assets/layar/a.gelap.webp"><img src="docs/assets/layar/a.webp" alt="A">'))
        self.assertIn('gambar tidak ada', self.periksa('![B](docs/assets/layar/b.webp)'))

    def test_tanpa_teks_pengganti(self):
        self.assertIn('teks pengganti', self.periksa('<img src="docs/assets/layar/a.webp">'))
        self.assertIn('teks pengganti', self.periksa('<img src="docs/assets/layar/a.webp" alt="">'))

    def test_terlalu_besar_dan_tidak_dipakai(self):
        (self.folder / 'a.webp').write_bytes(b'x' * 301 * 1024)
        self.assertIn('300 KB', self.periksa('<img src="docs/assets/layar/a.webp" alt="A">'))
        self.assertIn('tidak dipakai', self.periksa('tanpa gambar'))


if __name__ == '__main__':
    unittest.main()
