## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Admin Layanan | Mengisi barangnya, membaca riwayatnya, dan mengabari pelanggan |
| Teknisi | Memperbaiki dan mencatat suku cadangnya |
| Manajer Layanan | Memutuskan klaim yang ragu dan mengatur ketentuannya |

**Dipakai saat** pelanggan mengeluhkan alat yang pernah diservis, atau meminta garansi yang mungkin tidak ditanggung. **Hasil akhirnya** keputusannya sama siapa pun yang melayani, dan alasannya bisa dibaca lagi.

## 2. Skenario Lapangan

Sebuah refraktometer masuk servis ketiga kalinya dalam setahun. Tiap tiket ditangani orang berbeda, jadi tidak ada yang sadar alatnya sama.

Pemasoknya sebenarnya mau mengganti unit. Klaimnya tidak pernah diajukan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu alat di **Kartu Garansi**, lalu baca masa garansi dan dasarnya.
2. Buka tiket yang barangnya sudah diisi dan lihat bagian **Barang dan Garansi**.
3. Buka **Riwayat Klaim Garansi** dan kelompokkan menurut produk.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka tiketnya, lalu isi nomor seri. Belum tahu nomornya? Klik **Pilih dari Pengiriman**.
2. Baca masa garansi, keluhan sebelumnya, dan ketentuannya di bagian **Barang dan Garansi**.
3. Ada tanda **Kerusakan Berulang**? Beri tahu Manajer Layanan dan Pembelian sebelum memperbaikinya lagi.
4. Klik **Minta Perbaikan**. Bila kerusakannya tidak ditanggung, minta Manajer Layanan mengklik **Ubah Garansi Perbaikan** dan memilih alasannya dari daftar.
5. Ada ongkos di luar stok, misalnya ongkos kirim? Klik **Catat Ongkos Garansi**, lalu isi untuk apa dan berapa. Catatan Anda tampil di tiketnya, dan salah ketik dibetulkan dari sana.

> **Estafet ke Pembelian:** alat yang masih bergaransi pemasok bisa diklaim ke pemasoknya. Penggantiannya mengurangi **Biaya Garansi**.

## 5. Aturan & Guardrail di Balik Layar

- **Dua klaim dalam 12 bulan ditandai berulang.** Klaim yang ditolak tidak dihitung, dan angkanya bisa diubah.
- **Ketentuan yang paling khusus yang dipakai:** produk, merek, kategori, lalu ketentuan umum.
- **Alasan penolakan tidak tampil ke pelanggan.** Di portal hanya tertulis bahwa keputusannya disampaikan oleh tim.
- **Biaya yang belum tercatat ditulis belum diketahui,** bukan nol. Laporannya hanya dibuka yang berhak melihat harga pokok. Agen melihat ongkos yang ia catat sendiri.
- **Portal pelanggan mati sejak awal.** Manajer menyalakannya setelah isi Kartu Garansi diperiksa.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kartu Garansi masih kosong | Pengisian pertamanya berjalan malam hari | Manajer mengklik **Isi dari Pengiriman Sekarang** di Aturan Garansi |
| Tidak ditandai berulang | Barangnya tanpa nomor seri dan jumlahnya lebih dari satu | Isi nomor serinya di Kartu Garansi |
| Tombol **Catat Ongkos Garansi** tidak tampil | Garansinya habis atau belum diputuskan, atau pencatatan oleh agen dimatikan | Klik **Minta Perbaikan** dulu, atau minta Manajer Layanan memeriksanya di Aturan Garansi |
| Garansinya tertulis belum diketahui | Barangnya belum dihubungkan ke pengirimannya | Klik **Pilih dari Pengiriman** |
| Pelanggan tidak melihat alatnya di portal | Pengaturannya mati, atau alatnya atas nama perusahaan lain | Periksa Aturan Garansi dan pelanggan di kartunya |

## 7. Checklist Selesai dengan Benar

- [ ] Barang di tiketnya sudah terisi, bukan hanya judul keluhannya.
- [ ] Penolakannya memakai alasan dari daftar.
- [ ] Ongkos di luar stok sudah dicatat.
