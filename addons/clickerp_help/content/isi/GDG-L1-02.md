## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Admin Penjualan, bila uang mukanya belum masuk |
| **Dipakai saat** | Ada pengiriman berstatus **Siap** |
| **Yang harus sudah ada** | Pesanan yang sudah dikonfirmasi dan stoknya cukup |
| **Hasil akhir** | Stok berkurang sejumlah yang berangkat, dan surat jalannya ikut barang |

## 2. Skenario Lapangan

Sopir ekspedisi sudah menunggu. Petugas mengambil barang dari ingatan, menulis surat jalan dengan tangan, lalu berniat mencatatnya di sistem nanti sore.

Sorenya lupa. Sales masih melihat barang itu siap dijual, dan pelanggan menerima dua unit padahal suratnya tertulis tiga.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Inventaris ▸ Operasi ▸ Transfer ▸ Pengiriman**, lalu pilih satu yang berstatus **Siap**.
2. Bandingkan kolom **Permintaan** dan **Kuantitas**, lalu baca alamat yang dibekukan di bagian bawah.
3. Klik **Cetak** untuk melihat bentuk surat jalannya.

Jangan menekan **Validasi** pada pengiriman yang bukan milik latihan Anda, karena stoknya langsung berkurang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka pengirimannya. Baca barang, jumlah, alamat, dan **Ekspedisi**-nya.
2. Ada pita kuning tentang uang muka? Tanyakan ke Penjualan sebelum barangnya berangkat. Tanpa pita itu, langsung lanjut.
3. Ambil barangnya, lalu cocokkan kode produk dan nomor serinya dengan layar. Dengan pemindai, buka nomor pengirimannya di **Barcode** dan pindai setiap barang.
4. Bila yang siap kurang dari pesanan, ubah **Kuantitas** menjadi jumlah yang benar-benar dikirim.
5. Klik **Validasi**. Bila jumlahnya kurang, pilih **Buat Backorder** supaya sisanya tetap ditunggu.
6. Klik **Cetak**, lalu masukkan surat jalannya ke paket. Setelah diserahkan ke ekspedisi, isi **Nomor Resi**.

> **Estafet ke Penjualan:** resinya langsung terbaca di pesanannya, jadi sales bisa mengabari pelanggan tanpa bertanya.

> **Estafet ke Keuangan:** barang yang sudah divalidasi langsung bisa difakturkan dari pesanannya.

## 5. Aturan & Guardrail di Balik Layar

- **Ekspedisinya pilihan yang disetujui pelanggan.** Menggantinya lewat sales, bukan di pengiriman.
- **Uang muka yang belum diterima selalu diberi tahu.** Bila perusahaan memilih menahannya, **Validasi** baru bisa setelah uangnya masuk, atau lewat **Kirim Tanpa DP** dengan alasan yang tercatat di pesanan.
- **Stok baru berkurang setelah Validasi.** Sebelum itu barangnya hanya dipesan untuk pelanggan ini.
- **Alamatnya dibekukan saat pesanan dikonfirmasi.** Perubahan alamat di kontak sesudahnya tidak ikut, jadi pindah alamat harus lewat sales.
- **Pemeriksaan mutu wajib menahan Validasi** sampai hasilnya diisi.
- **Backorder adalah pengiriman tersendiri.** Sisanya dikirim dari dokumen itu, bukan membuat yang baru.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Statusnya **Menunggu** | Stoknya belum cukup atau sudah dipesan untuk pelanggan lain | Tanyakan perkiraan datangnya ke Pembelian. Jangan mengambil jatah pesanan lain |
| Perlu daftar pengambilan, bukan surat jalan | Tombol **Cetak** mencetak surat jalan | Klik tanda titik tiga di samping nomornya, lalu **Cetak ▸ Operasi Picking** |
| "Pengiriman ditahan karena uang muka pelanggan belum diterima" | Perusahaan menahan pengiriman sebelum DP masuk | Hubungi Keuangan. **Kirim Tanpa DP** hanya bila buktinya sudah dilihat |
| Ekspedisinya kosong | Sales belum memilihnya di pesanan | Minta sales mengisinya; pengirimannya ikut terisi |
| Barangnya terlanjur berangkat, belum divalidasi | Dicatat belakangan | Validasi hari itu juga dengan jumlah yang benar |
| Salah jumlah setelah divalidasi | **Kuantitas** tidak diubah | Ikuti [salah kirim ke pelanggan](/help/GDG-L3-04) |
| Alamatnya berbeda dari permintaan pelanggan | Pelanggan pindah alamat setelah pesanan dikonfirmasi | Tahan barangnya, lalu minta sales membetulkan pesanannya |

## 7. Checklist Selesai dengan Benar

- [ ] Pengirimannya berstatus **Selesai**, dan jumlahnya sama dengan isi paket.
- [ ] Surat jalan ikut di dalam paket.
- [ ] **Nomor Resi** terisi.
