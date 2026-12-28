# Rancangan: Pasokan Pesanan

Status: **disetujui 28 Desember 2026**, beserta kelima saran di bagian 11. Kedua tahapnya sudah dibuat.

Penyesuaian saat tahap 2 dibangun: keanggotaan packing list disimpan di penerimaannya (`stock.picking.packing_list_id`), karena inti melepas `batch_id` bila satu penerimaan divalidasi sendirian; isinya dipecah sendiri tanpa `_add_to_wave`, supaya bisa dikembalikan dan digabung lagi; dan fitur Transfer Batch tidak dinyalakan untuk semua orang, karena Gudang mendapat menu Packing List sendiri.

## 1. Masalah dan tujuan

Satu pesanan pelanggan sering berisi barang dari beberapa pemasok. Sales bertanya, "Barang ini sudah dipesan belum? Sampai mana?" Jawabannya sekarang harus dicari ke Pembelian. Di sisi lain, satu kiriman pemasok bisa memuat sebagian barang dari beberapa PO.

Setelah rancangan ini jadi:

1. Sales melihat status **tiap barang** di pesanannya, tanpa bertanya dan tanpa melihat pemasok atau harga beli.
2. Pembelian membuat PO langsung dari kebutuhan pesanan, sehingga kaitannya terbentuk sendiri.
3. Pembelian mencatat packing list yang berisi campuran PO, dan tanggal tibanya langsung sampai ke sales.

**Tidak termasuk:** pembayaran pemasok di muka, beli otomatis per pesanan, kirim langsung dari pemasok ke pelanggan, dan laporan HPP baru.

**Yang tidak boleh terjadi:** pencatatan stok atau jurnal kedua, pekerjaan tambahan bagi sales, dan bocornya nama pemasok atau harga beli.

## 2. Pilihan pendekatan

| | A. Pakai kaitan bawaan Odoo | B. Tabel kaitan sendiri | C. Beli otomatis per pesanan |
|---|---|---|---|
| Cara | Barang masuk dari PO ditautkan ke pengiriman pesanan | Catatan terpisah: item SO, baris PO, jumlah | Setiap pesanan langsung membuat PO |
| Kelebihan | Barangnya benar-benar disisihkan, tanggalnya ikut, dan tidak ada data ganda | Paling bebas, tidak memengaruhi stok | Tanpa klik |
| Kekurangan | Perlu empat pengaman (bagian 6) | Bisa berbeda dari stok sebenarnya | Stok yang ada tidak dipakai dulu, dan PO menjadi banyak |

**Dipilih: A.** Kaitannya sudah dicoba di database uji dan bertahan saat barang datang sebagian, saat PO dipecah ke dua kiriman, dan saat satu item dipenuhi dua PO.

## 3. Yang dilihat tiap peran

### Sales: status per barang

Kolom **Pasokan** di pesanan:

```
Produk             Jumlah   Pasokan
Alat ukur A        5        Dalam pengiriman · tiba 26 Jan
Sensor B           3        Siap dikirim
Kabel C            10       4 siap, 6 dipesan · tiba 8 Jan
Tabung D           2        Belum diproses
```

| Status | Artinya |
|---|---|
| Belum diproses | Belum ada stok maupun PO |
| Disiapkan Pembelian | PO-nya masih draf atau menunggu persetujuan |
| Dipesan | PO sudah dikonfirmasi |
| Dalam pengiriman | Ada di packing list yang sudah berangkat |
| Menunggu stok masuk | Tertutup barang yang akan datang, tetapi belum disisihkan untuk pesanan ini |
| Diproduksi | Dibuat sendiri, bukan dibeli |
| Siap dikirim | Sudah disisihkan di gudang |
| Terkirim | Sudah keluar seluruhnya |

- Bila jumlahnya terbagi, rinciannya disebut dan warnanya mengikuti bagian yang paling tertinggal.
- Halaman baru **Penjualan ▸ Order ▸ Barang Pesanan** menampilkan semua barang yang belum terkirim, dengan saringan per status. Sales melihat pesanan yang memang boleh ia lihat sekarang.
- Kolom **Perkiraan Lengkap** yang ada tetap dipakai. Tulisan "Belum dipesan" tidak lagi muncul bila PO-nya sudah disiapkan.

### Pembelian: Kebutuhan Pesanan

Halaman baru **Pembelian ▸ Order ▸ Kebutuhan Pesanan**:

```
[ Buat Permintaan Pembelian ]
☑ Produk        Kurang   Untuk Pesanan   Dibutuhkan   Pemasok
☑ Alat ukur A   5        SO-101          20 Jan       Pemasok Satu
☑ Alat ukur A   4        SO-102          25 Jan       Pemasok Satu
☑ Kabel C       6        SO-101          20 Jan       (pilih)
```

1. Centang barangnya, lalu klik **Buat Permintaan Pembelian**.
2. Sistem membuat satu draf per pemasok. Barang yang sama digabung menjadi satu baris, dan nomor SO terisi di **Dokumen Sumber**.
3. Jumlahnya boleh dinaikkan, misalnya karena minimum pemasok. Kelebihannya menjadi stok biasa.

Baris PO menampilkan **Untuk Pesanan**, misalnya "SO-101 (5), SO-102 (4)". Tombol **Atur Alokasi** membuka layar Alokasi bawaan bila pembagiannya perlu diubah.

PO yang diketik sendiri tetap terkait: bila Dokumen Sumber memuat nomor SO dan produknya cocok, PO itu ikut terkait sejak draf. Dengan begitu barangnya tidak tampil lagi di **Kebutuhan Pesanan** dan tidak dipesan dua kali.

### Pembelian: Packing List (tahap 2)

Halaman baru **Pembelian ▸ Order ▸ Packing List**. Buka dari sana, atau centang beberapa PO lalu klik **Buat Packing List**:

```
Nomor packing list  PL-778       Nomor resi       AWB-123
Berangkat           5 Jan        Perkiraan tiba   26 Jan
PO        Produk        Sisa   Dikirim
PO-31     Alat ukur A   9      [5]
PO-32     Sensor B      3      [3]
```

- Hanya jumlah **Dikirim** yang diisi; bawaannya semua sisa. Sisanya tetap menunggu di PO masing-masing.
- Statusnya mengikuti tanggal: **Disiapkan**, **Berangkat**, lalu **Tiba** setelah Gudang memvalidasi.
- Mengubah **Perkiraan Tiba** langsung mengubah perkiraan di pesanan yang terkait, dan salesnya dikabari lewat jalur "barang mundur" yang sudah ada.
- Gudang menerima lewat packing list yang sama, juga di layar Barcode.
- Tombol **Biaya Impor** membuka satu dokumen untuk semua penerimaan di packing list itu.

## 4. Hak akses

| Peran | Status per barang | Kebutuhan Pesanan | Atur Alokasi | Packing List |
|---|---|---|---|---|
| Staf Penjualan, Admin Penjualan | Lihat | – | – | – |
| Manajer Penjualan | Lihat | – | – | – |
| Staf Pembelian | Lihat | Kerjakan | Kerjakan | Kerjakan |
| Manajer Pembelian & Gudang | Lihat | Kerjakan | Kerjakan | Kerjakan |
| Staf Gudang | Lihat | – | Lihat | Terima barang |
| Direktur | Lihat | Lihat | Lihat | Lihat |

- Pembelian melihat nomor SO dan nama pelanggan, tetapi tidak harga jualnya.
- Sales tidak melihat nama pemasok, nomor PO, harga beli, nomor packing list, dan resi pemasok.
- Alokasi memeriksa peran dulu, lalu sistem yang menulis kaitannya. Hak mengubah PO atau SO tidak ditambah untuk siapa pun.

## 5. Pengaturan

Di **Pembelian ▸ Konfigurasi ▸ Pengaturan**:

| Pengaturan | Bawaan |
|---|---|
| Kaitkan PO dengan nomor SO di Dokumen Sumber | Menyala |
| Kaitkan ke pesanan yang menunggu bila Dokumen Sumber kosong | Mati |
| Lepaskan kaitan sendiri bila stok sudah cukup | Mati |
| Gudang boleh mengatur alokasi | Mati |

## 6. Pengaman wajib

Keempatnya ditemukan saat mencoba di database uji.

| Yang terjadi pada fitur bawaan | Pengamannya |
|---|---|
| **PO dibatalkan, pengiriman ke pelanggan ikut batal**, padahal pesanannya masih berjalan | Rambatan pembatalan dimatikan pada baris yang terkait. Barangnya kembali ke **Kebutuhan Pesanan** dan Pembelian dikabari |
| Barang yang sudah terkait tetap menunggu PO, walau stok lain sudah tersedia | Daftar **Stok Sudah Ada** untuk Pembelian, dengan tombol **Ambil dari Stok** |
| Jumlah SO dikurangi setelah terkait: muncul gerakan stok balik, bukan pengurangan | Kaitan dilepas dulu, jumlah disesuaikan, lalu dikaitkan lagi sebanyak jumlah baru |
| Tanggal PO diubah: tanggal semua kirimannya ikut tertimpa | Barang yang sudah masuk packing list memakai tanggal packing list-nya |

Pengaman lain: bila jumlah PO lebih kecil dari kebutuhannya, kiriman bertanda mendesak, lalu pesanan berjadwal terdekat, dikaitkan lebih dulu dan sisanya tetap tampil di **Kebutuhan Pesanan**. Dua orang yang mengaitkan kebutuhan yang sama bergantian dikunci, sehingga jumlahnya tidak terpakai dua kali. Barang yang datang sebagian dibagikan dengan urutan yang sama.

## 7. Data lama

Satu kali, Administrator membuka **Kaitkan PO Berjalan**. Halamannya menampilkan usulan dari PO yang barangnya belum datang dan nomor SO-nya tertulis. Administrator memeriksa, lalu mengklik **Kaitkan**. PO yang sudah selesai tidak disentuh.

## 8. Rincian teknis

**Modul baru** `clickerp_order_supply`, bergantung pada `clickerp_roles`. Inti Odoo tidak diubah, dan tidak ada tabel kaitan baru.

| Kebutuhan | Yang dipakai |
|---|---|
| Kaitan saat PO draf | `purchase.order.line.move_dest_ids` (tabel bawaan), tanpa mengubah cara pemenuhan pengirimannya |
| Kaitan setelah PO dikonfirmasi | `stock.move.move_dest_ids`, lewat `stock.allocation.report.action_assign`. Kaitan drafnya dipindahkan ke sini, karena jumlah PO bisa berbeda dari jumlah yang dibutuhkan |
| Rambatan pembatalan | `purchase.order.line.propagate_cancel = False` |
| Status per barang | Kolom tersimpan baru di `sale.order.line`: `supply_state`, `supply_date`, `supply_text` |
| Waktu penghitungan | Bersama `sale.order._sync_ready_date` dan penjadwalnya, ditambah pemicu saat mengaitkan, menerima, dan mengubah packing list |
| Pengenalan SO dari Dokumen Sumber | `purchase.order._dp_sale_orders` yang sudah ada |
| Packing list | `stock.picking.batch` dengan kolom baru: `packing_list`, `list_ref`, `waybill_ref`, `etd`, `eta` |
| Memecah isi PO | `stock.move.line._add_to_wave` |
| Tanggal per kiriman | `stock.move.date`, dan `_update_move_dates` melewati barang yang sudah masuk packing list |
| Biaya impor | `stock.landed.cost.picking_ids` yang sudah ada |

- **Kolom biasa, bukan Properties**, untuk packing list. Properties bisa diubah pengguna, sedangkan tanggal tibanya dipakai perhitungan.
- **Transfer Batch dinyalakan** oleh modul ini, sehingga menu **Inventaris ▸ Operasi ▸ Pekerjaan** ikut tampil bagi Gudang. Pengelompokan otomatis tetap mati.
- **Hak packing list:** Pembelian mendapat hak baca, buat, dan ubah atas batch yang ditandai packing list saja. Memvalidasi tetap milik Gudang.
- **Kerahasiaan** dijaga di kolomnya, sehingga berlaku juga untuk ekspor, pencarian, dan API. `supply_text` tidak pernah memuat pemasok, nomor PO, atau harga.
- **Produk paket dan jasa:** paket dihitung dari komponennya; jasa tidak punya status pasokan.

## 9. Tahapan

**Tahap 1: kaitan dan status per barang**
Kebutuhan Pesanan, kaitan otomatis, Atur Alokasi, kolom Pasokan, halaman Barang Pesanan, keempat pengaman kecuali yang menyangkut packing list, dan data lama.

**Tahap 2: packing list**
Halaman Packing List, status **Dalam pengiriman**, tanggal per kiriman, penerimaan lewat Barcode, dan tombol Biaya Impor.

Masing-masing dirilis sendiri. Tahap 1 sudah berguna tanpa tahap 2.

## 10. Dinyatakan selesai bila

1. Satu SO dengan tiga barang dari dua pemasok menampilkan tiga status yang benar, dari draf PO sampai terkirim.
2. Satu baris PO melayani dua SO, datang sebagian, dan pesanan berjadwal terdekat terisi lebih dulu.
3. Membatalkan PO tidak membatalkan pengiriman pelanggan.
4. Mengurangi, menambah, dan membatalkan SO tidak meninggalkan gerakan stok balik.
5. Satu PO di dua packing list punya dua tanggal tiba, dan mengubah tanggal PO tidak menimpanya.
6. Sales tidak dapat membaca pemasok, nomor PO, dan harga beli lewat layar, ekspor, maupun API.
7. Tiap peran di bagian 4 dicoba di layar dengan akunnya sendiri.
8. Nilai stok dan jurnal sama dengan sebelum modul dipasang.
9. Dua pembeli yang memproses kebutuhan yang sama tidak menghasilkan PO ganda.
10. Panduan di layar, bantuan, dan tutorialnya tersedia.

## 11. Keputusan yang perlu ditetapkan

| No | Pertanyaan | Saran |
|---|---|---|
| 1 | Kapan barang mulai disisihkan untuk satu pesanan? | Saat PO dikonfirmasi. Selama draf hanya statusnya yang berubah |
| 2 | Bila stok lain sudah ada, pesanan yang menunggu PO boleh langsung mengambilnya? | Ditawarkan ke Pembelian, tidak otomatis |
| 3 | Sales boleh melihat nomor PO? | Tidak. Status dan tanggal sudah cukup |
| 4 | Siapa yang mengatur alokasi? | Pembelian. Gudang hanya melihat |
| 5 | Kapan packing list diisi? | Saat pemasok mengirimkannya, oleh Pembelian |
