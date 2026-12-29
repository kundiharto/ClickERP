## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Agen Layanan | Mencatat keluhan sebagai tiket, membaca garansinya, dan meminta perbaikan |
| Manajer Layanan | Mengubah garansi bila ada alasan khusus |
| Admin Penjualan | Menawarkan perbaikan di luar garansi |
| Staf Gudang | Menerima alat dan mengerjakan perbaikannya |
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

3. Klik **Minta Perbaikan**. Periksa alat, garansi, dan keluhannya, lalu klik **Kirim ke Gudang**. Bila tertulis berbayar, kabari pelanggan sebelum alatnya dikirim.

> **Estafet ke Gudang:** order perbaikannya sudah ada di daftar Gudang, lengkap dengan nomor tiket, keluhan, dan lampirannya.

**Staf Gudang**

4. Saat alatnya tiba, buka ordernya di **Perbaikan ▸ Order**. Cocokkan nomor serinya dengan label alat, lalu klik **Konfirmasi Perbaikan**.
5. Setelah selesai, catat suku cadang yang dipakai, lalu klik **Selesaikan Perbaikan**.

**Sales pelanggan atau Admin Penjualan**

6. Untuk perbaikan di luar garansi, Gudang mengklik **Minta Penawaran** di order perbaikannya. Drafnya masuk ke sales pelanggan sebagai aktivitas, sudah berisi suku cadang dan jasanya. Periksa harganya, kirim, dan mintalah persetujuan pelanggan sebelum alatnya dikerjakan.

> **Estafet ke Keuangan:** penawaran yang disetujui ditagih seperti pesanan biasa.

**Agen Layanan**

7. Saat perbaikannya selesai, Anda mendapat aktivitas di tiketnya. Kabari pelanggan, lalu klik **Tutup Tiket**.

## 5. Aturan & Guardrail di Balik Layar

- **Garansi di tiket dihitung sampai tanggal tiketnya dibuat,** jadi tidak berubah selama dikerjakan. Order perbaikannya mengikuti hasil itu.
- **Mengirim kembali alat yang selesai diservis tidak mengulang garansinya.** Hitungannya tetap dari penjualannya.
- **Garansi di order perbaikan tidak bisa diganti Gudang maupun agen.** Manajer Layanan mengubahnya lewat **Ubah Garansi Perbaikan** di tiket, dan alasannya wajib ditulis.
- **Garansi yang diketik sendiri menunggu Manajer Layanan.** Bila tanggal atau lamanya berbeda dari data pengiriman, perbaikannya tercatat berbayar sampai manajer memutuskannya.
- **Perpanjangan yang sudah dibeli ikut terbaca di tiket.** Lihat [Garansi pelanggan hampir habis: tawarkan perpanjangannya](/help/SLB-L2-06).
- **Keluhan sebelumnya atas alat yang sama tampil di tiketnya.** Lihat [Alat yang sama rusak lagi: cek klaim dan ketentuan garansinya](/help/ADS-L2-05).
- **Satu barang di satu tiket hanya punya satu perbaikan yang berjalan.** Mengklik **Minta Perbaikan** dua kali tidak membuat order kedua.
- **Gudang hanya meminta penawaran, tidak mengisi harganya.** Pelanggan yang belum punya sales diteruskan ke Admin Penjualan.
- **Selama penawarannya masih draf atau baru dikirim, isinya mengikuti order perbaikan.** Suku cadang yang ditambah Gudang ikut masuk.
- **Setelah disetujui, pesanannya tidak diubah oleh Gudang.** Bila yang dipakai berbeda, sales mendapat aktivitas berisi selisihnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomor serinya tidak ditemukan | Barang dikirim tanpa mencatat serinya | Klik **Pilih dari Pengiriman**, lalu cocokkan tanggalnya dengan pelanggan |
| **Garansi** tertulis **Belum Diketahui** | Masa garansinya tidak tercatat di pesanan maupun data produk | Tanyakan ke Admin Penjualan, lalu isi **Garansi (bulan)** |
| **Minta Penawaran** ditolak | Pelanggannya belum diisi, atau belum ada yang bisa menerimanya | Isi pelanggannya, lalu isi **Salesperson** di kontaknya |
| Jendela peringatan saat menyelesaikan perbaikan | Suku cadangnya belum tercatat terpakai | Periksa jumlah yang dipakai, lalu selesaikan lagi |
| Garansinya **Belum Diketahui**, tetapi alatnya harus segera dikerjakan | Datanya belum lengkap | Perbaikan dibuat berbayar. Minta Manajer Layanan mengubahnya setelah buktinya ada |
| Alat dibeli dari tempat lain | Tidak ada pesanan atas nomor seri itu | Perlakukan sebagai perbaikan berbayar |

## 7. Checklist Selesai dengan Benar

- [ ] Tiket menulis garansinya beserta dasar hitungannya.
- [ ] Order perbaikan dibuat dari tiketnya, dan nomor serinya sama dengan label alat.
- [ ] Perbaikan berbayar punya penawaran yang disetujui pelanggan.
