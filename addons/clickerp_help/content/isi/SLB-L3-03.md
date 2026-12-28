## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Pembelian | Mengubah tanggal datang |
| Staf Penjualan | Mengabari pelanggan dan mengubah janji kirim |
| Staf Gudang | Menyesuaikan jadwal kirim |

**Dipakai saat** pemasok memundurkan pengiriman barang yang sudah dijanjikan ke pelanggan. **Hasil akhirnya** pelanggan mendapat tanggal baru sebelum tanggal lamanya lewat.

## 2. Skenario Lapangan

Pemasok memberi tahu Pembelian bahwa kapalnya mundur lima minggu. Pembelian mengubah tanggal di order pembeliannya, lalu melanjutkan pekerjaan lain.

Sales tidak tahu. Pelanggan menelepon pada hari barang dijanjikan, dan jawabannya baru dicari saat itu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**, lalu lihat kolom **Perkiraan Lengkap**. Yang merah lebih lambat dari jadwal kirimnya.
2. Saring dengan **Barang Mundur** untuk melihat semuanya.
3. Buka satu pesanan, lalu klik ikon grafik di baris barangnya untuk melihat rinciannya.

Jangan klik **Kirim WA** pada kontak dengan nomor sungguhan.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Pembelian**

1. Buka order pembeliannya, ubah **Perkiraan Kedatangan**, lalu simpan. Jadwal penerimaan barang ikut berubah.

> **Estafet ke Staf Penjualan:** dalam beberapa menit, sales pemilik pesanan yang menunggu barang itu mendapat saran di **Insights**, dan manajernya juga. Anda tidak perlu mencari pesanannya.

**Staf Penjualan**

2. Buka **Insights ▸ Rekomendasi**, lalu pilih saran yang menyebut barangnya mundur. Tanggal lama dan barunya tertulis di sana.
3. Tentukan tanggal yang akan Anda janjikan. Beri jarak untuk pemeriksaan mutu dan pengiriman.
4. Klik **Pesan WhatsApp** atau **Pesan email**. Drafnya sudah menyebut nomor pesanan, jadwal lama, dan perkiraan barunya. Sesuaikan tanggalnya, tawarkan kirim sebagian bila ada, lalu kirim.
5. Klik **Buka dokumen**, ubah **Janji Pengiriman**, lalu simpan.

> **Estafet ke Gudang:** batas waktu di surat jalan sudah mengikuti tanggal baru, tetapi jadwalnya belum. Minta Gudang menyesuaikannya.

## 5. Aturan & Guardrail di Balik Layar

- **Order pembelian tidak terbuka untuk sales**, karena berisi harga beli. Tanggalnya tetap terlihat lewat ikon grafik di pesanan.
- **Satu saran untuk setiap perubahan tanggal.** Bila tanggalnya mundur lagi, sarannya muncul lagi, walau yang pertama sudah Anda abaikan.
- **Sarannya hilang sendiri** setelah pelanggan dikirimi pesan dari pesanan itu, atau setelah **Janji Pengiriman** diperbarui.
- **Barang untuk stok dibagikan menurut urutan kebutuhannya.** Pesanan yang jadwalnya lebih dulu didahulukan, jadi perkiraan Anda bisa berubah karena pesanan lain.
- **Nama pemasok dan harga beli tidak ikut tampil**, baik di saran maupun di draf pesannya.
- **Janji kirim tidak berubah sendiri.** Tanggal itu kesepakatan dengan pelanggan, jadi sales yang memutuskan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pelanggan bertanya lebih dulu | Tanggal di order pembelian belum diperbarui | Minta Pembelian menanyakan ke pemasok. Sarannya baru muncul setelah tanggalnya diubah |
| Pelanggan sudah dikabari lewat telepon, tetapi sarannya masih ada | Telepon tidak terbaca sistem | Ubah **Janji Pengiriman**, atau klik **Abaikan** |
| **Perkiraan Lengkap** bertulis belum datang | Tanggal datangnya sudah lewat, dan Pembelian belum mengisi tanggal baru | Tanyakan ke Pembelian. Jangan menjanjikan tanggal sebelum ada jawabannya |
| **Perkiraan Lengkap** bertulis Belum dipesan | Ada barang yang belum punya order pembelian | Lihat kolom **Pasokan** di barisnya. Bila bertulis **Belum diproses** padahal mendesak, kabari Pembelian |
| Tanggal di order pembelian berubah, tetapi perkiraannya tidak | Penerimaannya sudah dijadwal ulang tersendiri | Minta Gudang memeriksa tanggal penerimaannya |
| Pelanggan membatalkan | Tidak bisa menunggu | Beri tahu Pembelian lebih dulu, lalu ikuti [pesanan dibatalkan setelah DP dibayar](/help/FIN-L3-04) |

## 7. Checklist Selesai dengan Benar

- [ ] **Janji Pengiriman** di pesanan lebih lambat dari perkiraan barang tersedia.
- [ ] Pelanggan sudah menjawab tanggal barunya, dan jawabannya dicatat.
- [ ] Gudang memegang jadwal yang sama.
