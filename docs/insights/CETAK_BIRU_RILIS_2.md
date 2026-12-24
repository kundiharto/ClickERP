# Cetak biru Rilis 2: operasional

[← Insights](README.md) · [Cetak biru utama](CETAK_BIRU_ACTION_CENTER.md) · [Rujukan teknis](TEKNIS.md)

**Status:** disetujui 24 Desember 2026 dan sudah dibangun. Diaudit pada `7ca52e4`.

## 1. Tujuan

Pekerjaan operasional yang tertahan muncul per dokumen, sampai ke orang yang bisa menyelesaikannya, dan bisa ditindak dari sana. Gerbang, status, riwayat, dan layar Rilis 1 dipakai apa adanya.

**Bukan tujuan:** otomasi (Rilis 3), pembayaran atau perpindahan stok yang berjalan dari Insights, dan pengelolaan tugas.

## 2. Hasil audit

| Bidang | Yang sudah ada | Celah |
|---|---|---|
| Inquiry, sourcing, harga, produk, persetujuan | 10 aturan per dokumen | Cukup; tidak ditambah |
| Pembelian | Terlambat datang, harga janggal, pemasok belum disetujui | Permintaan harga tanpa jawaban; aturan "terlambat datang" belum bisa mengirim email ke pemasok |
| Prospek | Hanya ringkasan 14 hari | Belum ada rekomendasi per prospek |
| Pesanan terkonfirmasi | Tidak ada | Yang sudah boleh ditagih tetapi belum difakturkan |
| Pengiriman | Tidak ada | Terlambat dikirim, dan barangnya belum cukup |
| Stok | Hanya ringkasan | Titik pesan ulang belum bisa ditindak |
| Tagihan pemasok | Hanya ringkasan | Jatuh tempo, dan pembayaran yang ditahan |
| Tiket layanan | Hanya ringkasan | Tanpa petugas, dan hampir melewati target |

## 3. Rekomendasi baru

| No | Rekomendasi | Kondisi bawaan | Untuk | Tindakan utama | Pendukung |
|---|---|---|---|---|---|
| 1 | Prospek belum dihubungi | 2 hari tanpa kontak dan tanpa aktivitas terjadwal | Pemilik prospek | Siapkan pesan | Aktivitas, alihkan, buka |
| 2 | Peluang tidak bergerak | 14 hari di tahap yang sama, tanpa aktivitas terjadwal | Pemilik prospek | Buat aktivitas | Pesan, buka, eskalasi |
| 3 | Permintaan harga belum dijawab | 5 hari sejak dikirim ke pemasok | Pembeli | Siapkan email ke pemasok | Aktivitas, buka |
| 4 | Pesanan siap ditagih | 2 hari sejak boleh difakturkan | Penjual pesanannya, yang memang berhak membuat fakturnya | Buat Faktur (layar pilihan faktur) | Buka, aktivitas |
| 5 | Pengiriman terlambat | Lewat jadwal, belum dikirim | Gudang; penjual pesanannya | Gudang: buka. Penjual: siapkan pesan | Aktivitas, eskalasi |
| 6 | Barang belum cukup untuk dikirim | Dikirim dalam 3 hari, stok belum tersedia | Gudang | Cek Ketersediaan | Aktivitas untuk Pembelian, buka |
| 7 | Stok perlu dipesan ulang | Titik pesan ulang sudah waktunya | Pembelian | Buat Permintaan Pembelian (draf, dengan konfirmasi) | Buka, aktivitas |
| 8 | Tagihan pemasok jatuh tempo | 3 hari lagi atau sudah lewat, tidak ditahan | Akuntan | Catat Pembayaran (membuka layarnya) | Buka, aktivitas |
| 9 | Pembayaran ditahan | Tidak cocok dengan pesanan, jatuh tempo dalam 7 hari | Pembeli pesanannya | Buka tagihan | Aktivitas, eskalasi |
| 10 | Tiket tanpa petugas | 1 hari sejak masuk | Kepala layanan | Tugaskan | Buka |
| 11 | Tiket hampir melewati target | Tenggat 1 hari lagi atau sudah lewat | Petugas tiket | Buka tiket | Pesan, eskalasi |

Semua angka bisa diubah di **Insights ▸ Aturan**. Bidang yang tidak dipakai tidak memunculkan apa pun. Aturan "terlambat datang" mendapat tindakan email ke pemasok, hanya bila aturannya belum pernah Anda ubah.

## 4. Batas pengaman

- **Uang:** "Catat Pembayaran" dan "Buat Faktur" hanya membuka layar resminya. Pengguna yang menekan simpan di sana, dan tidak ada dana yang berpindah dari Insights. Tagihan yang ditahan tetap tertahan.
- **Stok:** validasi pengiriman tidak ditawarkan, karena jumlah barangnya harus dilihat dulu. "Cek Ketersediaan" hanya memesan stok yang ada untuk pengiriman itu.
- **Pembelian:** pemesanan ulang membuat draf; konfirmasinya mengikuti persetujuan pembelian yang berlaku.
- **Persetujuan:** keputusan tetap diambil di dokumennya, tidak dari daftar Insights.

## 5. Rancangan teknis

**Lingkup per fakta.** Sebuah dokumen kini didaftarkan dengan satu lingkup, misalnya penawaran hanya berstatus draf dan terkirim. Melebarkannya begitu saja akan membuat aturan lama ikut menilai pesanan terkonfirmasi: "Penawaran untuk pelanggan yang menunggak" tidak menyaring tahap. Karena itu fakta baru membawa lingkupnya sendiri, dan aturan yang memakainya dinilai pada lingkup itu. Aturan lama, termasuk buatan Anda, tidak berubah.

**Dokumen baru di registri:** prospek, pengiriman, titik pesan ulang, dan tiket. Pendaftaran tetap di `clickerp_roles`; `clickerp_insights` tidak mengenal modul bisnis.

**Pemicu.** Dinilai berkala, tanpa pengait baru di jalur penyimpanan stok dan faktur, supaya pekerjaan gudang tidak melambat.

**Pesan.** Prospek memakai WhatsApp dan email yang ada. Pembelian dan pengiriman memakai email; WhatsApp ikut tersedia bila jalurnya diaktifkan di pengaturan WhatsApp.

**Ringkasan ganda.** Ringkasan disembunyikan dari pengguna bila semua dokumen di dalamnya sudah tampil sebagai rekomendasi tersendiri baginya. Angkanya tetap ada di Analitik.

**Migrasi:** hanya menambah aturan. Tidak ada kolom baru.

## 6. Penyesuaian saat dibangun

- **No. 7, pemesanan ulang.** Staf gudang dan pembelian hanya berhak membaca titik pesan ulang. Tombolnya diberikan kepada pemegang hak manajer stok (di peran bawaan: Manajer Produksi); tim pembelian mendapat **Buka dokumen**. Hanya titik bermode manual yang dipenuhi dengan membeli yang diperiksa. Dokumen ini tidak mendukung aktivitas.
- **No. 5, pengiriman terlambat.** Gudang mendapat pesan sebagai tindakan pendukung, bukan eskalasi, karena pengirimannya sering tidak punya pemegang.

## 6. Pengujian

Tiap aturan: muncul pada kondisi yang benar, diam setelah kondisinya hilang, dan hanya untuk yang berhak membaca dokumennya. Tiap tombol: berjalan lewat metode resminya, menolak bila keadaan atau izin berubah, dan klik ganda tidak menggandakan draf pembelian. Aturan lama diuji tidak ikut melebar. Setelah itu regresi, pembaruan dari versi lama, peninjauan layar, dan pemeriksaan independen, seperti Rilis 1.

## 7. Pilihan yang dipertimbangkan

| Pilihan | Untung | Rugi |
|---|---|---|
| **A. Lingkup per fakta di registri yang ada** (disarankan) | Aturan lama aman, satu mesin | Sedikit tambahan di mesin penilai |
| B. Melebarkan lingkup dokumen | Paling sedikit kode | Aturan lama dan buatan pengguna bisa salah sasaran |
| C. Mesin tersendiri untuk operasional | Terpisah jelas | Riwayat, gerbang, dan layar menjadi dua |

**Tidak dimasukkan:** produksi, karena tidak ada di daftar prioritas awal. Pola yang sama bisa dipakai bila kelak diperlukan.
