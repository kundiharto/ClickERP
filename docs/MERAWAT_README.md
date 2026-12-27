# Merawat README

[← Kembali ke README](../README.md) · [Semua dokumen](README.md)

README adalah halaman depan ClickERP. Setiap fitur penting ditambahkan ke sana dan ke [CHANGELOG](../CHANGELOG.md) dalam commit yang sama.

## Menambah pembaruan

1. Tulis entrinya di `CHANGELOG.md`, di bawah tanggal hari itu.
2. Ambil waktunya:

   ```bash
   TZ=Asia/Jakarta date '+%d/%m/%Y %H.%M'
   ```

3. Tambahkan satu baris di paling atas tabel **Pembaruan Terbaru** di `README.md`:

   ```text
   | 27 Desember 2026, 14.45 WIB | **Judul singkat.** Satu kalimat manfaatnya. [Panduan](docs/...) |
   ```

4. Hapus baris terbawah bila isinya sudah lebih dari sepuluh.

Untuk pembaruan yang sudah di-commit, pakai waktu commit-nya, jangan dikira-kira:

```bash
TZ=Asia/Jakarta git log -5 --date=format-local:'%d/%m/%Y %H.%M' --format='%ad  %s'
```

Tulis hanya yang terasa oleh pengguna. Perbaikan kecil cukup di riwayat commit.

## Mengganti gambar

- Gambar khusus README ada di `docs/assets/layar/`. Gambar lain dipakai langsung dari `tutorial/src/assets/layar/`, jadi ikut berubah saat tutorial dipotret ulang.
- Pakai WebP dengan lebar sekitar 1.366 piksel dan ukuran paling besar 300 KB. Bila ada versi gelapnya, namanya berakhiran `.gelap.webp` dan dipasang lewat `<picture>`.
- Repo ini publik. Tutup nama dan logo perusahaan asli, nomor rekening, dan email pribadi, termasuk nama perusahaan di pojok kanan atas. Buka gambarnya sekali lagi sebelum commit.

## Memeriksa

```bash
python3 tools/periksa_readme.py
python3 -m unittest discover -s tools/tests -p 'test_periksa_readme.py'
```

Alatnya memeriksa daftar modul, tautan, tulisan dan urutan waktu pembaruan, serta keberadaan, ukuran, dan teks pengganti gambar.
