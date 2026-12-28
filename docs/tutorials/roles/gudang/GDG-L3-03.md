---
id: GDG-L3-03
title: "Pemasok salah kirim barang atau mengirim lebih dari pesanan"
summary: "Pisahkan yang tidak sesuai sebelum divalidasi, supaya stok dan tagihannya tidak ikut salah."
primary_role: gudang
related_roles: [purchasing, finance]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [stock, purchase, clickerp_return_claim]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
  - "Pembelian ▸ Order ▸ Order Pembelian"
deep_links:
  - label: "Gudang: Penerimaan"
    url: "/odoo/action-stock.method_action_picking_tree_incoming"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Pembelian: Order Pembelian"
    url: "/odoo/purchase-orders"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [salah kirim, kelebihan kirim, barang tidak dipesan, retur pemasok, penerimaan]
required_permissions: [stock.group_stock_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penerimaan berstatus Siap yang punya order pembelian."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_quality/models/integration.py
  - addons/clickerp_return_claim/models/__init__.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang yang menerima |
| **Dibantu oleh** | Staf Pembelian, yang memutuskan dengan pemasok |
| **Dipakai saat** | Barang yang datang bukan yang dipesan, atau jumlahnya lebih |
| **Yang harus sudah ada** | Penerimaan berstatus **Siap** dari order pembeliannya |
| **Hasil akhir** | Hanya barang yang disepakati yang masuk stok dan ditagih |

## 2. Skenario Lapangan

Tujuh alat dipesan, sembilan yang datang. Petugas menerima semuanya, karena toh barangnya sudah di depan mata.

Stoknya bertambah sembilan. Tagihannya ikut sembilan, dan dua alat yang tidak pernah dipesan terbayar tanpa ada yang bertanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penerimaan berstatus **Siap**.
2. Bandingkan kolom **Permintaan** dengan barang di surat jalan pemasok.
3. Klik nomor di **Dokumen Sumber** untuk melihat order pembeliannya. Harganya tidak tampil untuk Gudang.

Jangan menekan **Validasi** pada penerimaan yang bukan milik latihan Anda.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Gudang**

1. Hitung dan cocokkan kode produknya sebelum membuka layar. Pisahkan yang tidak sesuai, beri tanda, lalu foto beserta surat jalannya.
2. Isi jumlah yang datang, lalu klik **Validasi**. Bila melebihi pesanan, jendelanya bertanya: pilih **Terima Sesuai Pesanan**. **Terima Semuanya** hanya bila sudah disepakati, dengan alasannya. Bila sebagian barangnya salah, isi jumlah yang benar saja, klik **Validasi**, lalu pilih **Buat Backorder**.

> **Estafet ke Pembelian:** kirim nomor penerimaan, foto, dan jumlah yang dipisahkan. Barangnya tidak dicatat di sistem sampai ada keputusan.

**Staf Pembelian**

3. Tanyakan ke pemasok: diambil kembali, ditukar, atau dibeli sekalian. Minta jawabannya tertulis.
4. **Diambil kembali atau ditukar:** kabari Gudang tanggal penjemputannya. Barang penggantinya diterima di backorder tadi.
5. **Dibeli sekalian:** buka order pembeliannya. Naikkan jumlahnya, atau tambahkan barangnya beserta harga yang disepakati. Penerimaannya ikut bertambah.

> **Estafet ke Gudang:** sebutkan keputusannya.

**Staf Gudang**

6. Serahkan barangnya dengan tanda terima, atau terima di sistem setelah ordernya diubah.

## 5. Aturan & Guardrail di Balik Layar

- **Pembelian ikut tahu.** **Terima Semuanya** membuat tugas untuk pembelinya, dan **Terima Sesuai Pesanan** menulis catatan di ordernya. Pertanyaan yang sama muncul di aplikasi Barcode.
- **Toleransinya bisa diatur** di **Pengaturan ▸ Pembelian**. Bawaannya nol persen.
- **Tagihan mengikuti jumlah yang diterima.** Kelebihan yang ikut divalidasi akan ikut ditawarkan di tagihannya.
- **Mengubah order pembelian ikut mengubah penerimaannya.** Karena itu Gudang tidak perlu menambah barang sendiri di penerimaan.
- **Pemeriksaan mutu wajib tetap menahan Validasi,** juga untuk barang yang ditambahkan belakangan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kelebihannya terlanjur divalidasi | Jumlahnya disamakan dengan yang datang | Buka penerimaannya, klik **Retur**, isi hanya kelebihannya, lalu klik **Tandai sebagai To Do**. Klik **Validasi** saat barangnya keluar |
| Barang yang salah terlanjur masuk sebagai barang yang benar | Kodenya tidak dicocokkan | Klik **Retur** untuk jumlah yang salah, lalu beri tahu Pembelian hari itu juga |
| Tagihan pemasok menagih kelebihannya | Pemasok menagih sesuai yang dikirim | Minta Keuangan menahan pembayarannya sampai pemasok membetulkan tagihannya |
| Diminta memilih sendiri nomor yang ditolak | Barangnya memakai nomor lot atau seri | Hapus nomor yang tidak diterima di penerimaannya, lalu klik **Validasi** lagi |
| Barangnya rusak, bukan salah | Kerusakan punya alurnya sendiri | Ikuti [alat rusak saat kardusnya dibuka](/help/GDG-L3-01) |
| Pemasok tidak pernah menjemput | Barang titipan menumpuk | Beri batas tanggal tertulis, dan simpan terpisah dengan label |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah yang diterima tidak melebihi order pembeliannya.
- [ ] Barang yang bukan milik kita tersimpan terpisah dan berlabel.
- [ ] Ada jawaban tertulis dari pemasok.
