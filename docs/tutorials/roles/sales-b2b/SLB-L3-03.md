---
id: SLB-L3-03
title: "Impor mundur: sales harus mengabari pelanggan lebih dulu"
summary: "Temukan perubahan tanggal datang barang impor dari pesanan sendiri, ubah janji kirimnya, dan kabari pelanggan sebelum ia bertanya."
primary_role: sales-b2b
related_roles: [purchasing, gudang]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [sale_stock, purchase, clickerp_roles]
menu_paths:
  - "Penjualan ▸ Order ▸ Order"
  - "Insights ▸ Rekomendasi"
  - "Pembelian ▸ Order ▸ Order Pembelian"
deep_links:
  - label: "Buka daftar pesanan"
    url: "/odoo/orders"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Insights"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
  - label: "Pembelian: buka order pembelian"
    url: "/odoo/purchase-orders"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [impor, indent, terlambat, tanggal kirim, kabar pelanggan]
required_permissions: [sales_team.group_sale_salesman, purchase.group_purchase_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pesanan yang stoknya belum cukup dan produknya sedang dipesan ke pemasok."
last_verified_at: "2026-12-26"
friction_level: high_friction
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-SO-05]
key_buttons: ["Kirim WA"]
evidence_files:
  - addons/clickerp_quotation/models/price_hold.py
  - docs/modul/penjualan-layanan.md
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Pembelian | Mengubah tanggal datang dan memberi tahu sales |
| Staf Penjualan | Mengubah janji kirim dan mengabari pelanggan |
| Staf Gudang | Menyesuaikan jadwal kirim |

**Dipakai saat** pemasok memundurkan pengiriman barang yang sudah dijanjikan ke pelanggan. **Hasil akhirnya** pelanggan mendapat tanggal baru sebelum tanggal lamanya lewat.

## 2. Skenario Lapangan

Pemasok memberi tahu Pembelian bahwa kapalnya mundur lima minggu. Pembelian mengubah tanggal di order pembeliannya, lalu melanjutkan pekerjaan lain.

Sales tidak tahu. Pelanggan menelepon pada hari barang dijanjikan, dan jawabannya baru dicari saat itu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**. Pilih pesanan yang belum terkirim.
2. Di baris barangnya, klik ikon grafik di sebelah jumlah. Kotak kecilnya menampilkan stok dan perkiraan tersedianya.
3. Cari baris yang perkiraannya lebih lambat dari tanggal kirim yang dijanjikan.

Jangan klik **Kirim WA** pada kontak dengan nomor sungguhan.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Pembelian**

1. Buka order pembeliannya, ubah **Perkiraan Kedatangan**, lalu simpan. Jadwal penerimaan barang ikut berubah.
2. Cari pesanan pelanggan yang menunggu barang itu. Tulis pesan di pesanannya dengan menyebut nama sales-nya: tanggal lama, tanggal baru, dan sebabnya.

> **Estafet ke Staf Penjualan:** langkah 2 wajib dikerjakan orang. Sistem tidak mengirim kabar apa pun ke sales saat tanggalnya berubah.

**Staf Penjualan**

3. Buka pesanannya, lalu klik ikon grafik di baris barang. Bandingkan perkiraan tersedianya dengan janji Anda.
4. Tentukan tanggal baru. Beri jarak untuk pemeriksaan mutu dan pengiriman, jangan memakai tanggal datangnya.
5. Ubah **Janji Pengiriman** di bagian atas pesanan itu, lalu simpan.
6. Kabari pelanggan dengan **Kirim WA** atau telepon. Sebut tanggal baru dan pilihannya: menunggu, menerima sebagian dulu, atau barang pengganti.

> **Estafet ke Gudang:** batas waktu di surat jalan sudah mengikuti tanggal baru, tetapi jadwalnya belum. Minta Gudang menyesuaikannya.

## 5. Aturan & Guardrail di Balik Layar

- **Order pembelian tidak terbuka untuk sales**, karena berisi harga beli. Tanggalnya tetap terlihat lewat ikon grafik di pesanan.
- **Barang yang dibeli untuk stok tidak terikat ke satu pesanan.** Karena itu sistem tidak bisa memastikan pesanan mana yang terdampak, dan tidak mengirim pemberitahuan.
- **Janji kirim tidak berubah sendiri.** Tanggal itu kesepakatan dengan pelanggan, jadi sales yang memutuskan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pelanggan bertanya lebih dulu | Pembelian tidak mengabari | Periksa pesanan indent Anda sedikitnya seminggu sekali lewat ikon grafiknya |
| Perkiraannya tidak menampilkan tanggal | Belum ada order pembelian yang dikonfirmasi | Tanyakan ke Pembelian apakah barangnya sudah dipesan |
| Tanggal di order pembelian berubah, tetapi perkiraannya tidak | Penerimaannya sudah dijadwal ulang tersendiri | Minta Gudang memeriksa tanggal penerimaannya |
| Pelanggan membatalkan | Tidak bisa menunggu | Ikuti kesepakatan uang mukanya, lalu beri tahu Pembelian sebelum membatalkan pesanan |

## 7. Checklist Selesai dengan Benar

- [ ] **Janji Pengiriman** di pesanan lebih lambat dari perkiraan barang tersedia.
- [ ] Pelanggan sudah menjawab tanggal barunya, dan jawabannya dicatat.
- [ ] Gudang memegang jadwal yang sama.
