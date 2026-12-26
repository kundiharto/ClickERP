## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan pemilik pesanan, atau Admin Penjualan |
| **Diputuskan oleh** | Penyetuju diskon atau penyetuju termin, bila perubahannya melewati batas |
| **Dipakai saat** | Pelanggan mengubah isi pesanan yang sudah dikonfirmasi |
| **Yang harus sudah ada** | Permintaan perubahan tertulis dari pelanggan |
| **Hasil akhir** | Pesanan, surat jalan, dan faktur memuat isi yang sama |

## 2. Skenario Lapangan

Pesanan tiga unit sudah dikonfirmasi. Dua hari kemudian pelanggan menambah satu unit, lalu meminta potongan karena jumlahnya bertambah.

Sales ragu. Sebagian membatalkan pesanan lalu membuatnya lagi, sehingga nomornya berubah dan gudang memegang dua surat jalan. Sebagian lagi hanya menulis di chat, lalu barang terkirim dengan jumlah lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**, lalu saring pesanan milik Anda.
2. Pilih yang belum difakturkan dan surat jalannya belum divalidasi.
3. Catat jumlah dan harganya, supaya bisa dikembalikan setelah latihan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka pesanannya. Lihat jumlah yang sudah dikirim dan yang sudah difakturkan di tiap baris.
2. **Jumlah berubah atau barang bertambah:** ubah langsung di barisnya, lalu simpan. Barang baru disimpan dengan harga normalnya.
3. **Barang dibatalkan:** ubah jumlahnya menjadi 0. Barisnya tidak bisa dihapus.

> **Estafet ke Gudang:** surat jalan yang belum divalidasi ikut berubah. Bila barangnya sedang dikemas, beri tahu Gudang langsung.

4. **Harga turun:** klik **Ajukan Diskon**, isi harga barunya, lalu ajukan. Harga di pesanan berubah setelah disetujui.
5. **Tempo bayar lebih panjang:** klik **Ajukan Termin**.
6. Buka lagi surat jalannya. Pastikan jumlahnya sama dengan pesanan.

> **Estafet ke Keuangan:** bila barisnya sudah difakturkan, sampaikan perubahannya. Faktur yang sudah terbit tidak ikut berubah dan diperbaiki lewat nota kredit.

## 5. Aturan & Guardrail di Balik Layar

- **Harga boleh naik, atau turun sedikit di atas batas, tanpa pengajuan.** Perubahannya tercatat di riwayat pesanan, lengkap dengan harga lama dan barunya.
- **Harga di bawah batas ditolak saat disimpan.** Jalannya hanya **Ajukan Diskon**, supaya kesepakatan tidak berubah diam-diam setelah dikonfirmasi.
- **Termin yang lebih longgar dari standar ditolak.** Jalannya **Ajukan Termin**.
- **Jumlah tidak bisa lebih kecil dari yang sudah dikirim.** Barang yang kembali dicatat lewat retur di surat jalannya.
- **Menambah jumlah setelah barang terkirim membuat surat jalan baru** untuk kekurangannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Harga di bawah batas" | Harga diketik langsung | Kembalikan harganya, lalu klik **Ajukan Diskon** |
| "Harga di bawah batas" pada barang baru | Barang baru langsung diisi harga khusus | Simpan dulu dengan harga normal, baru ajukan diskonnya |
| "Perlu persetujuan: pelunasan …" | Termin diganti langsung | Klik **Ajukan Termin** |
| Baris tidak bisa dihapus | Pesanannya sudah dikonfirmasi | Ubah jumlahnya menjadi 0 |
| Semua isian terkunci | Pesanannya dikunci | Minta yang berhak membuka kuncinya |
| Potongan diminta setelah semuanya difakturkan | Mengubah pesanan tidak mengubah faktur | Minta Keuangan membuat nota kredit |
| Pesanan rekan tidak bisa diubah | Sales hanya mengubah pesanannya sendiri | Minta pemiliknya atau Admin Penjualan |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah di pesanan sama dengan jumlah di surat jalan.
- [ ] Tidak ada pengajuan diskon atau termin yang masih menunggu.
- [ ] Permintaan pelanggan tersimpan di riwayat pesanan.
