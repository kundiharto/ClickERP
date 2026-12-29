## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Mengisi peran orang dan hubungan perusahaannya |
| Admin Penjualan | Mengirim dokumennya ke orang yang diusulkan |
| Manajer Penjualan | Menyalakan Penerima Dokumen dan mengatur daftar perannya |

**Dipakai saat** satu perusahaan punya beberapa orang, atau barangnya dibeli kontraktor untuk perusahaan lain. **Hasil akhirnya** penawaran sampai ke Pembelian, faktur sampai ke Keuangan, dan pengguna akhirnya diketahui.

## 2. Skenario Lapangan

Faktur dikirim ke email umum perusahaan dan tidak pernah sampai ke bagian Keuangan. Baru ketahuan saat jatuh temponya lewat.

Di pelanggan lain, kontraktor membeli alat untuk sebuah pabrik. Setahun kemudian pabrik itu minta kalibrasi, dan tidak ada yang tahu alatnya dari kita.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu perusahaan pelanggan, lalu buka tab **Profil**.
2. Buka satu orang di tab Kontak dan pilih perannya.
3. Di daftar Kontak, ketik "Keuangan", lalu pilih pencarian **Peran Kontak**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka kontak perusahaannya, lalu buka kartu orangnya di tab Kontak.
2. Pilih perannya, misalnya Pembelian atau Keuangan / Penagihan.
3. Di tab **Profil** perusahaannya, tambahkan hubungan, misalnya "Kontraktor untuk", lalu pilih kontak satunya.
4. Usahanya lebih dari satu? Isi **Industri Tambahan** di tab **Sales & Purchase**.
5. Kirim penawaran atau faktur seperti biasa. Periksa penerimanya sebelum mengirim.

> **Estafet ke Manajer Penjualan:** penerima dokumen baru mengikuti peran setelah dinyalakan di **Kontak ▸ Pengaturan Profil ▸ Penerima Dokumen**.

## 5. Aturan & Guardrail di Balik Layar

- **Hubungan dicatat sekali dan terbaca dari kedua sisi.**
- **Penanggung jawab dan piutangnya tidak berubah.** Hubungan hanya informasi.
- **Penerimanya diusulkan, bukan dikunci.** Penawaran dan faktur masih bisa diganti sebelum dikirim.
- **Pemberitahuan pengiriman langsung memakai aturannya,** karena dikirim sendiri oleh sistem.
- **Laporan penjualan tetap memakai industri utama.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Penerimanya masih email umum | Penerima Dokumen masih mati, atau orangnya tidak punya email | Minta dinyalakan, lalu lengkapi emailnya |
| Yang diusulkan orang yang salah | Dua orang punya peran yang sama | Pilih orangnya di dokumennya. Orang itu yang didahulukan |
| Hubungannya ditolak | Sudah tercatat dari kontak satunya | Buka kontak satunya dan perbarui di sana |
| Pengaturan Profil tidak tampil | Hanya untuk Manajer Penjualan | Minta manajer mengaturnya |

## 7. Checklist Selesai dengan Benar

- [ ] Orang Pembelian dan Keuangan punya peran dan email.
- [ ] Pengguna akhirnya tercatat bila pembelinya kontraktor.
- [ ] Penerima dokumennya sudah diperiksa sebelum dikirim.
