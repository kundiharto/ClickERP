## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Direksi atau Manajer Penjualan |
| **Dibantu oleh** | Keuangan, yang tahu berapa lama piutang sanggup ditunggu |
| **Penyetujunya ditunjuk oleh** | Administrator, atas keputusan Direksi |
| **Dipakai saat** | Awal pemakaian, dan setiap kali kebijakan pembayaran berubah |
| **Hasil akhir** | Penawaran yang sesuai standar berjalan sendiri, sisanya menunggu keputusan |

## 2. Skenario Lapangan

Satu sales memberi tempo 30 hari, rekannya memberi 90 hari kepada pelanggan yang mirip. Keuangan baru tahu saat uangnya tidak kunjung masuk.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Konfigurasi ▸ Kendali Penjualan** dan baca standar yang berlaku.
2. Dengan akun sales, buat penawaran dan ganti terminnya menjadi lebih lama. Baca pesan yang muncul.
3. Kembalikan terminnya. Pesannya hilang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sepakati dengan Keuangan: berapa lama pelunasan, berapa persen uang muka, dan siapa yang boleh memutuskan pengecualian. Tunjuk sedikitnya dua orang.
2. Buka **Penjualan ▸ Konfigurasi ▸ Kendali Penjualan**. Isi **Termin Standar** dan **DP Standar**.
3. Minta Administrator mengisi **Penyetuju**.
4. Untuk pelanggan yang syaratnya memang berbeda, buka kontaknya di tab **Sales & Purchase**. Isi **Termin Pembayaran**, tandai **DP Khusus Pelanggan Ini**, lalu isi **DP Standar Pelanggan**.
5. Di bagian **Termin Bertahap**, pilih arti barang siap dan apakah pengiriman ditahan sampai lunas. Di **Barang Indent**, pilih sejak kapan hari indent dihitung.
6. Beri tahu semua sales standar barunya dan tanggal berlakunya.

> **Estafet ke Sales:** penawaran di luar standar menampilkan **Ajukan Persetujuan**. Sales menulis alasannya, dan penyetuju memutuskan di **Pengajuan Syarat Khusus**. Ia boleh menetapkan termin, DP, atau minimum lain sebelum menyetujui, dan angka itu yang mengikat.

## 5. Aturan & Guardrail di Balik Layar

- **Yang ditahan hanya syarat yang lebih longgar:** pelunasan lebih lama, uang muka lebih kecil, atau jumlah di bawah minimum pesanan. Syarat yang lebih ketat langsung jalan.
- **Standar pelanggan mengalahkan standar umum.** Hanya penyetuju yang ditunjuk dan Administrator yang bisa mengubahnya.
- **Penawaran draf langsung mengikuti standar baru.** Penawaran yang sudah dikirim tetap memakai syarat saat dikirim.
- **Perubahan di Kendali Penjualan tercatat** di riwayat halamannya: nilai lama, nilai baru, dan siapa yang mengubah.
- **Minimum pesanan** diisi di produknya, bukan di halaman ini.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Hanya Administrator yang dapat menunjuk penyetuju." | Penyetuju tidak boleh menunjuk dirinya atau rekannya | Minta Administrator menambahkannya |
| Banyak penawaran draf mendadak perlu persetujuan | Standarnya baru saja diperketat | Beri tahu sales sebelum mengubahnya, lalu putuskan pengajuannya bersama-sama |
| Semua pengajuan disetujui | Standarnya terlalu ketat untuk pelanggan umumnya | Longgarkan standarnya, atau isi standar khusus untuk pelanggan yang memang layak |
| Alasan standar khusus seorang pelanggan tidak diketahui | Riwayat kontak mencatat nilai dan pengubahnya, tetapi bukan alasannya | Lihat siapa yang mengubah di riwayat kontak, lalu tanyakan. Saat mengubah sendiri, tulis alasannya di catatan kontak |

## 7. Checklist Selesai dengan Benar

- [ ] Penawaran baru otomatis memakai termin dan uang muka standar.
- [ ] Penyetujunya sedikitnya dua orang, dan keduanya tahu tugasnya.
- [ ] Setiap standar khusus punya alasan yang tertulis di kontaknya.
