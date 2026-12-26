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
2. Klik **Buat Tugas Lapangan**. Tugasnya terbuka dengan nomor tiket di judulnya.
3. Ganti **Petugas** menjadi teknisi yang berangkat. Awalnya yang tertulis adalah nama Anda.
4. Di tab **Layanan Lapangan**, isi **Jadwal Mulai** dan **Jadwal Selesai**, lalu periksa **Alamat**.
5. Teknisi mengklik **Mulai Timer** saat mulai bekerja, lalu mengisi barang yang terpakai dan **Lembar Kerja**.
6. Teknisi meminta tanda tangan pelanggan di layar dan mengisi nama penandatangannya.
7. Teknisi mengklik **Tandai Selesai**.
8. Anda membuka tiketnya lagi, mengabari pelanggan, lalu mengklik **Tutup Tiket**.

> **Estafet ke Teknisi:** tugasnya ada di **Layanan Lapangan ▸ Tugas**. Tombol **Navigasi** membuka peta ke alamat pelanggan.

> **Estafet kembali ke Agen Layanan:** setelah tugasnya selesai, baca saran untuk pelanggan di lembar kerja. Bila ada biaya, teruskan ke Sales.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak bisa ditandai selesai tanpa tanda tangan pelanggan**, dan isian wajib di lembar kerja harus lengkap.
- **Tiket ditutup oleh orang, bukan otomatis.** Itu memberi kesempatan memastikan pelanggannya puas.
- **Jawaban berpilihan harus sama persis** dengan pilihan yang tertulis di lembar kerja.
- **Tiket dan tugasnya tetap terhubung.** Dari tugasnya, tiket asalnya bisa dibuka lagi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Teknisi tidak melihat tugasnya | **Petugas** masih nama Anda | Ganti ke nama teknisinya |
| **Tandai Selesai** ditolak | Tanda tangan atau lembar kerja belum lengkap | Lengkapi yang disebut di pesannya |
| "Pilihan tidak valid" | Jawabannya diketik berbeda dari pilihannya | Ketik persis seperti pilihan yang tertulis |
| Pelanggan tidak ada di tempat | Jadwal tidak dikonfirmasi | Telepon sehari sebelumnya, lalu ubah jadwalnya di tugas yang sama |
| Alatnya harus dibawa pulang | Tidak bisa diperbaiki di lokasi | Tulis di lembar kerja, lalu lanjutkan sebagai perbaikan di bengkel |
| Tiket tidak bisa dibuka | Akun Anda bukan Agen Layanan Pelanggan | Minta agen layanan membuat tugasnya |

## 7. Checklist Selesai dengan Benar

- [ ] Nama alat, nomor seri, dan gejalanya ada di deskripsi.
- [ ] **Petugas** dan jadwalnya sudah terisi sebelum hari kunjungan.
- [ ] Tugasnya selesai dan ditandatangani pelanggan.
- [ ] Tiketnya sudah ditutup setelah pelanggan dikabari.
