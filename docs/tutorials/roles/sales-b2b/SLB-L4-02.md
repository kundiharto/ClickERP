---
id: SLB-L4-02
title: "Menaikkan harga banyak produk mulai tanggal tertentu"
summary: "Satu aturan untuk semua produk atau satu kategori, tanpa mengubah penawaran yang sudah dikirim."
primary_role: sales-b2b
related_roles: [purchasing, manajer-direksi, it-markom]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [sale]
menu_paths:
  - "Penjualan ▸ Produk ▸ Daftar Harga"
  - "Penjualan ▸ Produk ▸ Produk"
deep_links:
  - label: "Buka Daftar Harga"
    url: "/odoo/pricelists"
    required_permissions: [product.group_product_pricelist]
  - label: "Buka Produk"
    url: "/odoo/products"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [kenaikan harga, daftar harga, harga baru, ubah harga, pricelist, kurs naik]
required_permissions: [sales_team.group_sale_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar harga bawaan dan satu kategori produk."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Baru"]
evidence_files:
  - docs/product-intelligence-pricing.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Penjualan |
| **Dibantu oleh** | Pembelian, yang memberi tahu kenaikan modalnya, dan pimpinan |
| **Dipakai saat** | Harga pemasok, kurs, atau ongkos naik |
| **Yang harus sudah ada** | Persentase yang disepakati, dan tanggal berlakunya |
| **Hasil akhir** | Semua penawaran baru memakai harga baru, dan yang lama tetap |

## 2. Skenario Lapangan

Kurs naik, dan pimpinan memutuskan harga naik lima persen mulai awal bulan.

Admin mengubah ratusan produk satu per satu. Dua minggu kemudian masih ada sales yang menawarkan harga lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Daftar Harga**, lalu buka daftar bawaannya. Lihat apakah sudah ada aturan di dalamnya.
2. Buat daftar baru bernama "Latihan", isi satu aturan, lalu hapus lagi. **Jangan mengubah daftar bawaan**, karena langsung dipakai semua penawaran baru.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sepakati tiga hal: berapa persen, produk apa saja, dan mulai tanggal berapa.
2. Buat **Daftar Harga ▸ Baru** untuk mencoba. Tambahkan aturan: **Surcharge** sekian persen dari **Harga Jual**, untuk **Semua Produk** atau satu **Kategori Produk**. Isi juga pembulatannya, misalnya 1.000.
3. Buat satu penawaran draf dengan daftar itu. Bandingkan harganya dengan hitungan Anda.
4. Setelah cocok, tambahkan aturan yang sama ke **daftar harga bawaan**, lengkap dengan tanggal mulainya.
5. **Beberapa produk dengan harga yang sama persis:** centang di daftar **Produk**, lalu ubah harganya sekaligus. Yang berhak hanya pengelola produk, misalnya Pembelian.

> **Estafet ke Sales:** umumkan tanggalnya seminggu sebelumnya. Sebutkan bahwa penawaran yang sudah terkirim tetap memakai harga lama sampai masa berlakunya habis.

6. Pada hari pertama, buat satu penawaran baru dan periksa harganya.
7. Perbarui juga katalog dan brosur yang memuat harga. Lihat [katalog berharga](/help/ITM-L2-01).

## 5. Aturan & Guardrail di Balik Layar

- **Penawaran yang sudah dibuat tidak berubah sendiri.** Itu melindungi janji ke pelanggan.
- **Batas harga dan persetujuan diskon tetap berlaku** di atas harga baru.
- **Aturan yang lebih khusus menang.** Aturan untuk satu produk mengalahkan aturan kategori, dan kategori mengalahkan semua produk.
- **Jangan menumpuk.** Bila tahun depan naik lagi, ubah aturan yang ada. Jangan menambah aturan kedua di atasnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Harganya tidak berubah di penawaran baru | Pelanggannya memakai daftar harga lain | Lihat daftar harga di kontaknya, lalu tambahkan aturan yang sama di sana |
| Harganya naik dua kali | Harga jual produknya juga sudah diubah | Pilih salah satu: ubah harga produknya, atau pakai aturan |
| Pelanggan kontrak ikut naik | Memakai daftar bawaan | Buat daftar tersendiri untuk pelanggan itu, tanpa kenaikan |
| Kenaikannya berbeda tiap merek | Tidak cocok dengan satu persentase | Buat satu aturan untuk tiap kategori |

## 7. Checklist Selesai dengan Benar

- [ ] Satu penawaran baru untuk tiap kategori sudah diperiksa.
- [ ] Semua sales tahu tanggal mulainya.
- [ ] Tidak ada katalog lama yang masih dibagikan.
