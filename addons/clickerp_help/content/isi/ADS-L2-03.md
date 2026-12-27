## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Agen Layanan Pelanggan |
| **Dibantu oleh** | Teknisi yang berangkat dan Sales yang memegang pelanggannya |
| **Dipakai saat** | Keluhan tidak bisa diselesaikan lewat telepon atau chat |
| **Yang harus sudah ada** | Tiket dengan nama pelanggan yang benar |
| **Hasil akhir** | Pekerjaan selesai, ditandatangani pelanggan, dan tiketnya ditutup |

## 2. Skenario Lapangan

Pelanggan mengeluh alat ukurnya menampilkan angka yang loncat-loncat. Teknisi berangkat hanya dengan pesan "tolong cek alat di pabrik A".

Sampai di sana ia tidak tahu alat yang mana, dan kabel penggantinya tertinggal. Pelanggan harus menunggu kunjungan kedua.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu tiket di **Helpdesk ▸ Tiket ▸ Tiket Saya**. Lihat letak tombol **Buat Tugas Lapangan**.
2. Buka **Layanan Lapangan ▸ Tugas**, lalu pilih satu tugas yang sudah selesai.
3. Di tab **Layanan Lapangan**, lihat lembar kerja, material, dan tanda tangan pelanggannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka tiketnya. Lengkapi deskripsinya: nama alat, nomor seri, gejala, dan apa yang sudah dicoba.
2. Klik **Buat Tugas Lapangan**. Jendela kecil terbuka.
3. Pilih **Teknisi** yang berangkat dan isi **Jadwal Mulai**. Teknisi yang terakhir menangani pelanggan itu sudah terpilih; ganti bila perlu. Lalu klik **Buat Tugas**.
4. Tugasnya terbuka dengan nomor tiket di judulnya. Periksa **Alamat** di tab **Layanan Lapangan**.
5. Teknisi mengklik **Mulai Timer** saat mulai bekerja, lalu mengisi barang yang terpakai dan **Lembar Kerja**. Pilihan dan ya/tidak tinggal diketuk.
6. Teknisi meminta tanda tangan pelanggan di layar dan mengisi nama penandatangannya.
7. Teknisi mengklik **Tandai Selesai**. Anda mendapat aktivitas, dan laporan PDF-nya terlampir di tiket.
8. Anda membuka tiketnya, mengklik **Kirim Laporan Kerja**, memeriksa isi emailnya, lalu mengirim. Setelah itu klik **Tutup Tiket**.

> **Estafet ke Teknisi:** ia mendapat satu aktivitas pada tanggal kunjungannya, dan tugasnya ada di **Layanan Lapangan ▸ Tugas**. Tombol **Navigasi** membuka peta ke alamat pelanggan.

> **Estafet kembali ke Agen Layanan:** setelah tugasnya selesai, baca saran untuk pelanggan di lembar kerja. Bila ada biaya, teruskan ke Sales.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak bisa ditandai selesai tanpa tanda tangan pelanggan**, dan isian wajib di lembar kerja harus lengkap.
- **Laporan kerja dan tiket diselesaikan oleh orang, bukan otomatis.** Itu memberi kesempatan memastikan pelanggannya puas.
- **Isian lembar kerja diperiksa jenisnya.** Angka harus angka, dan pilihan hanya yang tersedia.
- **Lembar kerja terkunci setelah tugasnya selesai,** supaya sama dengan yang ditandatangani pelanggan.
- **Tiket dan tugasnya tetap terhubung.** Dari tugasnya, tiket asalnya bisa dibuka lagi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Teknisi tidak melihat tugasnya | **Teknisi** dikosongkan saat tugasnya dibuat | Isi **Petugas** di tugasnya |
| **Tandai Selesai** ditolak | Tanda tangan atau lembar kerja belum lengkap | Lengkapi yang disebut di pesannya |
| Lembar kerja tidak bisa diubah | Tugasnya sudah ditandai selesai | Buka lagi tugasnya, perbaiki, lalu selesaikan lagi. Laporan di tiket ikut diperbarui |
| Pelanggan tidak ada di tempat | Jadwal tidak dikonfirmasi | Telepon sehari sebelumnya, lalu ubah jadwalnya di tugas yang sama |
| Alatnya harus dibawa pulang | Tidak bisa diperbaiki di lokasi | Tulis di lembar kerja, lalu klik **Minta Perbaikan** di tiketnya |
| Tiket tidak bisa dibuka | Akun Anda bukan Agen Layanan Pelanggan | Minta agen layanan membuat tugasnya |

## 7. Checklist Selesai dengan Benar

- [ ] Nama alat, nomor seri, dan gejalanya ada di deskripsi.
- [ ] **Petugas** dan jadwalnya sudah terisi sebelum hari kunjungan.
- [ ] Tugasnya selesai dan ditandatangani pelanggan.
- [ ] Laporan kerjanya sudah dikirim ke pelanggan, dan tiketnya ditutup.
