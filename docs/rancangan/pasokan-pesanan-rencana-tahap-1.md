# Rencana Pengerjaan: Pasokan Pesanan, Tahap 1

> **Untuk pelaksana:** kerjakan tugas demi tugas dengan superpowers:executing-plans atau superpowers:subagent-driven-development. Langkahnya memakai kotak centang.

**Tujuan:** sales melihat status tiap barang di pesanannya, dan Pembelian membuat PO dari kebutuhan pesanan dengan kaitan yang terbentuk sendiri.

**Arsitektur:** satu modul baru di atas kaitan bawaan Odoo (`move_dest_ids`). Kaitan ditulis satu layanan, status dihitung bersama `sale.order._sync_ready_date`, dan halaman Pembelian membaca tampilan data tanpa harga jual.

**Teknologi:** Odoo 20 Community, Python, XML, PostgreSQL 16.

**Rancangan:** [pasokan-pesanan.md](pasokan-pesanan.md)

## Ketentuan umum

- Nama modul `clickerp_order_supply`, versi awal `20.0.0.1.0`, bergantung pada `clickerp_roles`. Inti Odoo tidak diubah.
- Tidak ada tabel kaitan baru, stock move buatan sendiri, atau jurnal baru.
- Teks layar, komentar, dan dokumen berbahasa Indonesia. Tidak ada nama perusahaan, pelanggan, atau pesaing.
- Sales tidak boleh membaca pemasok, nomor PO, atau harga beli lewat layar, ekspor, maupun API.
- Pengaturan per perusahaan dengan nilai bawaan persis seperti rancangan bagian 5.
- Panduan layar mengikuti `docs/STANDAR_PANDUAN_PENGGUNA.md`.
- Tes dijalankan di database bersih dan di salinan data. Server 8069 tidak disentuh sampai ada persetujuan rilis.

## Yang diawasi khusus

1. **Satuan berbeda** (SO per lusin, PO per unit): jumlah kaitan dan status dihitung dalam satuan produk. → Tugas 2
2. **SO sudah terkirim sebagian** sebelum PO dibuat: hanya sisanya yang menjadi kebutuhan. → Tugas 3
3. **PO batal lalu dikembalikan ke draf dan dikonfirmasi lagi:** kaitannya tidak ganda dan tidak menunjuk pengiriman yang sudah terpenuhi. → Tugas 2
4. **Produk paket:** kebutuhan dan statusnya dari komponen, tampil di baris paketnya. → Tugas 1
5. **Lebih dari satu perusahaan:** kebutuhan satu perusahaan tidak tampil atau terkait ke PO perusahaan lain. → Tugas 3

## Berkas

| Berkas di `addons/clickerp_order_supply/` | Tanggung jawab |
|---|---|
| `models/link.py` | Satu-satunya tempat yang membuat dan melepas kaitan |
| `models/sale.py` | Status per barang, dan SO yang berubah setelah terkait |
| `models/purchase.py` | Kaitan otomatis saat konfirmasi, pembatalan, dan label **Untuk Pesanan** |
| `models/allocation.py` | Hak dan label di layar Alokasi bawaan |
| `models/need.py` | Kebutuhan Pesanan dan pembuatan draf PO |
| `models/company.py` | Empat pengaturan |
| `wizard/vendor.py`, `wizard/backfill.py` | Memilih pemasok yang kosong; mengaitkan PO berjalan |
| `views/`, `security/`, `data/guide.xml`, `tests/` | Tampilan, hak, panduan, dan tes |

---

### Tugas 0: Rilis tujuh celah kendali

Dasarnya harus bersih, karena modul baru menyentuh `clickerp_roles`.

- [ ] Uji akhir di database bersih dan salinan data; kegagalan hanya boleh yang sudah dikenal.
- [ ] Commit, cadangkan database `clickerp`, pasang di server 8069, bandingkan data sebelum dan sesudahnya, lalu push.
- [ ] Buat cabang `feat/pasokan-pesanan` dari master.

---

### Tugas 1: Status per barang

**Berkas:** buat `models/sale.py`, `views/sale_views.xml`, `tests/common.py`, `tests/test_status.py`.

**Menghasilkan:**
- Kolom tersimpan, hanya-baca, di `sale.order.line`: `supply_state` (Selection), `supply_date` (Date), `supply_text` (Char), `supply_open_qty` (Float, satuan produk).
- `sale.order.line._supply_values() -> dict` berisi keempat kolom itu.
- `SupplyCase` di `tests/common.py`, turunan `OperationCase`, dengan `order(lines, days)`, `purchase(lines, days, confirm=True)`, dan `sync()`.

Kunci `supply_state`, dari yang paling tertinggal: `open` Belum diproses, `preparing` Disiapkan Pembelian, `incoming` Menunggu stok masuk, `ordered` Dipesan, `making` Diproduksi, `ready` Siap dikirim, `done` Terkirim. (`transit` ditambahkan di Tahap 2.)

Pembagian jumlah tiap pengiriman yang masih terbuka (`move`), berurutan sampai sisanya habis:
1. jumlah yang sudah disisihkan → `ready`
2. asalnya penerimaan PO yang belum selesai → `ordered`; asalnya produksi → `making`
3. bagian dari baris PO draf (`created_purchase_line_ids` berstatus `draft`, `sent`, `to approve`), dibagi menurut jadwal kirim → `preparing`
4. `forecast_expected_date` terisi → `incoming`; perkiraan stok cukup tanpa tanggal → `ready`
5. selebihnya → `open`

Kaitan di tes tugas ini diisi langsung lewat `move_dest_ids`; layanannya baru ada di Tugas 2.

- [ ] **Tulis tes yang gagal:** `test_stages_follow_the_purchase` (tanpa PO `open`; PO draf `preparing`; dikonfirmasi tanpa kaitan `incoming`; dengan kaitan `ordered`; diterima `ready`; dikirim `done`), `test_split_quantity_is_told` (10 dipesan, 4 disisihkan: status `ordered`, teks `4 siap, 6 dipesan · tiba 8 Jan`), `test_kit_uses_its_components`, `test_service_has_no_state` (`supply_state` kosong), `test_made_item_says_making` (asalnya order produksi: `making`), dan `test_order_label_when_draft` (`ready_label == 'Disiapkan Pembelian'`).
- [ ] Jalankan; pastikan gagal karena kolomnya belum ada.
- [ ] **Buat** `_supply_values` dan perluas `sale.order._sync_ready_date` supaya menyimpan barisnya juga, hanya yang berubah. Tulisan pengguna ke keempat kolom itu ditolak dengan `AccessError`, seperti `ready_*`.
- [ ] **Tampilan:** kolom **Pasokan** di baris pesanan, dan menu **Penjualan ▸ Order ▸ Barang Pesanan** (daftar `sale.order.line`, tanpa buat/ubah, saringan per status, dikelompokkan per pesanan).
- [ ] Jalankan `/clickerp_order_supply` dan `/clickerp_roles:TestOrderDelay`; semua lulus. Commit.

---

### Tugas 2: Layanan kaitan dan empat pengaman

**Berkas:** buat `models/link.py`, `models/purchase.py`, `models/company.py`, `tests/test_link.py`; ubah `models/sale.py`.

**Memakai:** `SupplyCase`, `_supply_values`.

**Menghasilkan** (model abstrak `clickerp.supply.link`):
- `_link(purchase_lines, moves) -> dict[int, float]`: jumlah yang terkait per id pengiriman. PO draf ditaut lewat `purchase_lines.move_dest_ids`; PO terkonfirmasi lewat `stock.allocation.report.action_assign`.
- `_unlink(moves) -> None`: kembali ke stok biasa di kedua tahap.
- `_waiting_moves(products, company) -> stock.move`: pengiriman SO yang belum tertutup stok, PO draf, atau PO terkonfirmasi, urut `date_deadline`, `date`, `id`, sudah dikunci dengan `FOR UPDATE`.
- `res.company`: `supply_link_origin` (True), `supply_link_waiting` (False), `supply_release_auto` (False), `supply_stock_allocates` (False).

- [ ] **Tulis tes yang gagal:**
  - `test_named_order_is_linked_on_confirm`: PO dengan `origin` berisi nomor SO terkait saat dikonfirmasi.
  - `test_typed_draft_is_linked_at_once`: draf yang diketik sendiri dengan nomor SO di `origin` membuat `supply_state == 'preparing'`, dan `supply_open_qty` berkurang sejumlah PO-nya. Mengubah jumlah, produk, atau `origin` memperbarui kaitannya.
  - `test_switch_off_links_nothing`: `supply_link_origin` mati, tidak ada kaitan.
  - `test_cancelled_purchase_keeps_the_delivery`: PO batal; pengiriman SO `confirmed`, bukan `cancel`; `supply_state == 'open'`; pembelinya mendapat satu aktivitas.
  - `test_order_quantity_changes`: 3 turun ke 2 lalu naik ke 5; total pengiriman terbuka 2 lalu 5, tanpa gerakan masuk dari pelanggan.
  - `test_cancelled_order_frees_the_receipt`: penerimaan tetap ada tanpa kaitan.
  - `test_two_orders_share_one_line`: 9 unit untuk 5 dan 4; datang 5; pesanan berjadwal terdekat `ready`.
  - `test_other_stock_is_offered`: stok lain cukup; `supply_text` tidak berubah, dan `_releasable_moves()` memuat pengirimannya. Dengan `supply_release_auto` menyala, langsung `ready`.
  - `test_dozen_and_unit`: SO 1 lusin, PO 12 unit; tertutup penuh.
  - `test_cancel_draft_confirm_again`: satu kaitan, bukan dua.
- [ ] Jalankan; pastikan gagal.
- [ ] **Buat** layanannya. Setiap kaitan menyetel `propagate_cancel = False` di baris PO dan gerakan penerimaannya.
- [ ] **Kaitkan titiknya:** `purchase.order` dan `purchase.order.line` pada `create`, `write`, dan `unlink` selama draf (bila `origin`, produk, atau jumlahnya berubah; SO dicari lewat `_dp_sale_orders()`), `purchase.order.button_approve` (sesudah `super`: pindahkan kaitan draf ke gerakan penerimaannya), `purchase.order.button_cancel` (sebelum `super`: lepas), `sale.order.line.write` bila `product_uom_qty` berubah (lepas, `super`, kaitkan lagi sebanyak jumlah baru).
- [ ] Jalankan `/clickerp_order_supply`, `/clickerp_sale_control`, `/clickerp_roles:TestPurchaseRaise`; semua lulus. Commit.

---

### Tugas 3: Kebutuhan Pesanan

**Berkas:** buat `models/need.py`, `wizard/vendor.py`, `views/need_views.xml`, `security/ir.access.csv`, `tests/test_need.py`.

**Memakai:** `_link`, `_waiting_moves`, `supply_open_qty`.

**Menghasilkan:**
- `clickerp.supply.need`, tampilan SQL satu baris per `sale.order.line` dengan `supply_open_qty > 0`. Kolom: `product_id`, `qty`, `uom_id`, `order_name`, `partner_name`, `need_date`, `vendor_id`, `company_id`. Tidak ada harga jual.
- `action_create_rfq()`: satu draf per pemasok, barang sama satu baris, `origin` = nomor SO dipisah koma, `user_id` = pembuatnya. Pemasok kosong membuka `clickerp.supply.vendor` lebih dulu.
- `clickerp.supply.release`, daftar **Stok Sudah Ada**, dengan `action_take_from_stock()`.

- [ ] **Tulis tes yang gagal:** `test_one_draft_per_vendor`, `test_same_item_is_one_line` (5 dan 4 menjadi 9), `test_missing_vendor_is_asked`, `test_second_buyer_gets_nothing` (pesan memuat "sudah diproses"), `test_partly_delivered_needs_the_rest` (10 dipesan, 4 terkirim, kebutuhan 6), `test_other_company_is_not_shown`, `test_buyer_never_sees_the_selling_price`, `test_take_from_stock`.
- [ ] Jalankan; pastikan gagal.
- [ ] **Buat** model, jendela, dan tampilannya. Menu **Pembelian ▸ Order ▸ Kebutuhan Pesanan** di atas **Perlu Dipesan Ulang**.
- [ ] Hitung ulang kebutuhannya dari `_waiting_moves` saat tombol diklik, bukan dari angka di layar.
- [ ] Jalankan `/clickerp_order_supply`, `/clickerp_roles:TestBuyerReorder`; semua lulus. Commit.

---

### Tugas 4: Alokasi menurut peran

**Berkas:** buat `models/allocation.py`, `views/purchase_views.xml`, `tests/test_roles.py`.

**Menghasilkan:** `stock.allocation.report` memeriksa peran sebelum menulis, lalu menulis kaitannya sebagai sistem. `purchase.order.line.supply_for` (Char) berisi, misalnya, `SO-101 (5), SO-102 (4)`. Tombol **Atur Alokasi** di PO.

| Peran | `action_assign`, `action_unassign` | Membuka |
|---|---|---|
| Staf Pembelian, Manajer Pembelian & Gudang, Administrator | Boleh | Boleh |
| Staf Gudang | Ditolak, kecuali `supply_stock_allocates` menyala | Boleh |
| Direktur | Ditolak | Boleh |
| Staf, Admin, dan Manajer Penjualan | Ditolak | Ditolak |

- [ ] **Tulis tes yang gagal:** `test_role_matrix` (tiap baris tabel, dengan `subTest`), `test_buyer_sees_the_order_number`, `test_linking_gives_no_extra_rights` (Staf Pembelian tetap ditolak menulis `sale.order`), `test_sales_cannot_reach_vendor_data` (Staf Penjualan: `supply_text`, `export_data`, dan `search_read` di `sale.order.line` tidak memuat pemasok, nomor PO, atau harga beli).
- [ ] Jalankan; pastikan gagal.
- [ ] **Buat** pemeriksaan peran, label nomor SO untuk Pembelian, dan tampilannya.
- [ ] Jalankan `/clickerp_order_supply`, `/clickerp_roles:TestCostPrivacy`, `/clickerp_roles:TestRoleGaps`; semua lulus. Commit.

---

### Tugas 5: Data lama dan pengaturan

**Berkas:** buat `wizard/backfill.py`, `views/settings_views.xml`, `views/backfill_views.xml`, `tests/test_backfill.py`.

**Menghasilkan:** `clickerp.supply.backfill` dengan baris usulan (PO, SO, produk, jumlah, `selected`) dan `action_apply() -> int`. Menu **Pembelian ▸ Konfigurasi ▸ Kaitkan PO Berjalan**, khusus Administrator.

- [ ] **Tulis tes yang gagal:** `test_only_open_purchases`, `test_unselected_rows_stay`, `test_twice_adds_nothing`, `test_settings_defaults` (True, False, False, False).
- [ ] Jalankan; pastikan gagal. **Buat**, lalu jalankan lagi sampai lulus.
- [ ] Jalankan di salinan data: catat jumlah usulan dan lamanya. Total nilai stok dan jumlah jurnal harus sama sebelum dan sesudahnya. Commit.

---

### Tugas 6: Panduan, uji layar, dan catatan rilis

**Berkas:** buat `data/guide.xml`; ubah `tutorial/src/data/cakupan.mjs`, `README.md`, `CHANGELOG.md`, `PR_TERAKHIR.md`, `PROGRESS_LOG.md`, `docs/README.md`, `docs/modul/penjualan-layanan.md`, dan panduan pembelian serta sales yang terkait di `docs/tutorials/`.

- [ ] Panduan layar untuk Kebutuhan Pesanan, Barang Pesanan, Stok Sudah Ada, dan Kaitkan PO Berjalan, termasuk keadaan kosongnya.
- [ ] Coba di layar dengan akun Staf Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, Staf Gudang, dan Direktur; satu pesanan dari kebutuhan sampai terkirim. Coba juga lebar layar ponsel.
- [ ] Ukur sinkron status di salinan data; satu putaran tidak lebih dari dua kali lama sekarang.
- [ ] Jalankan seluruh tes `clickerp_roles` dan modul yang terkait di database bersih dan salinan data, lalu `tools/periksa_readme.py`, `tools/tutorials_tool.py validate`, dan `tutorial/alat/periksa.mjs`.
- [ ] Laporkan hasilnya dan minta persetujuan rilis.
