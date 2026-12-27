## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Agen Layanan | Mencatat keluhan sebagai tiket dan membaca garansinya |
| Admin Penjualan | Menawarkan perbaikan di luar garansi |
| Staf Gudang | Menerima alat dan membuat order perbaikan |
| Akuntan | Menagih perbaikan di luar garansi |

**Dipakai saat** pelanggan melaporkan alat rusak dan meminta garansi. **Hasil akhirnya** ada satu order perbaikan dengan keputusan garansi yang punya bukti.

## 2. Skenario Lapangan

Pelanggan menelepon: alatnya mati dan menurutnya masih garansi. Ia hanya menyebut nama barang dan perkiraan bulan beli.

Admin mencari faktur satu per satu. Karena lama, garansinya diiyakan saja, padahal alat itu dibeli dua tahun lalu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Minta Gudang menyiapkan satu produk berseri yang sudah dikirim ke pelanggan contoh.
2. Cari nomor serinya di **Inventaris ▸ Produk ▸ Nomor Seri / Lot**.
3. Lanjutkan dengan akun sesuai perannya. Satu akun tidak bisa mengerjakan seluruh alur ini.

Menu nomor seri hanya tampil bila administrator sudah menyalakan **Nomor Lot & Seri** di pengaturan Inventaris.

## 4. Langkah Penyelesaian & Titik Estafet

**Agen Layanan**

1. Buat tiket dan ketik **Nomor Seri** di labelnya. Tulis gejalanya dan sejak kapan. Bila serinya tidak terbaca, klik **Pilih dari Pengiriman**.
2. Baca **Garansi** dan **Garansi Sampai**. **Dasar Hitungan** menyebut tanggal kirim dan sumber masa garansinya.

> **Estafet ke Gudang:** sampaikan nomor tiket, nomor seri, pelanggan, dan garansinya.

**Staf Gudang**

3. Saat alatnya tiba, buka **Perbaikan ▸ Order**, lalu buat order baru. Isi pelanggan, produk, dan nomor serinya.
4. Centang **Bergaransi** hanya bila tiketnya menulis **Masih Garansi**. Klik **Konfirmasi Perbaikan**.
5. Setelah selesai, catat suku cadang yang dipakai, lalu klik **Selesaikan Perbaikan**.

**Admin Penjualan**

6. Untuk perbaikan di luar garansi, buat penawaran biasa berisi jasa dan suku cadangnya. Mintalah persetujuan pelanggan sebelum alatnya dikerjakan.

> **Estafet ke Keuangan:** penawaran yang disetujui ditagih seperti pesanan biasa.

**Agen Layanan**

7. Kabari pelanggan, lalu klik **Tutup Tiket**.

## 5. Aturan & Guardrail di Balik Layar

- **Garansi di tiket dihitung sampai tanggal tiketnya dibuat,** jadi tidak berubah selama dikerjakan. Centang **Bergaransi** di order perbaikan tetap diisi orang.
- **Tiket dan order perbaikan tidak saling terhubung.** Tulis nomor yang satu di yang lain.
- **Gudang tidak bisa membuat penawaran.** Harga adalah urusan Penjualan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomor serinya tidak ditemukan | Barang dikirim tanpa mencatat serinya | Klik **Pilih dari Pengiriman**, lalu cocokkan tanggalnya dengan pelanggan |
| **Garansi** tertulis **Belum Diketahui** | Masa garansinya tidak tercatat di pesanan maupun data produk | Tanyakan ke Admin Penjualan, lalu isi **Garansi (bulan)** |
| **Quote** atau **Invoice** di order perbaikan ditolak | Tombolnya tampil, tetapi perannya tidak berhak | Minta Admin Penjualan membuat penawarannya |
| Jendela peringatan saat menyelesaikan perbaikan | Suku cadangnya belum tercatat terpakai | Periksa jumlah yang dipakai, lalu selesaikan lagi |
| Alat dibeli dari tempat lain | Tidak ada pesanan atas nomor seri itu | Perlakukan sebagai perbaikan berbayar |

## 7. Checklist Selesai dengan Benar

- [ ] Tiket menulis garansinya beserta dasar hitungannya.
- [ ] Order perbaikan memuat nomor seri yang sama dengan label alat.
- [ ] Perbaikan berbayar punya penawaran yang disetujui pelanggan.
