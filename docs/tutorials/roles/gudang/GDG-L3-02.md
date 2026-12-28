---
id: GDG-L3-02
title: "Lacak alat ini masuk kapan dan dikirim ke siapa lewat nomor serinya"
summary: "Dari satu nomor seri, temukan kapan alatnya diterima, dari pemasok mana, dan ke pelanggan mana dikirim."
primary_role: gudang
related_roles: [teknisi-qc, admin-sales-cs]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [stock, clickerp_barcode]
menu_paths:
  - "Barcode"
  - "Inventaris ▸ Produk ▸ Nomor Seri / Lot"
deep_links:
  - label: "Buka Barcode"
    url: "/odoo/action-clickerp_barcode.action_barcode_app"
    required_permissions: [clickerp_barcode.group_barcode_user]
tags: [nomor seri, lacak, klaim, riwayat alat, lot]
required_permissions: [stock.group_stock_user, clickerp_quality.group_quality_user, sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Data latihan belum memuat nomor seri. Terima dan kirim satu produk berseri lebih dulu."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
evidence_files:
  - docs/modul/manufaktur-mutu.md
  - addons/clickerp_barcode/__manifest__.py
  - addons/clickerp_serial/models/policy.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang, Teknisi, atau Admin Penjualan |
| **Dipakai saat** | Ada klaim, penarikan barang, atau alat ditemukan tanpa dokumen |
| **Yang harus sudah ada** | Nomor seri yang dicatat saat barang diterima |
| **Hasil akhir** | Tanggal masuk, pemasok, tanggal keluar, dan pelanggannya |

## 2. Skenario Lapangan

Pelanggan mengirim foto label dan bertanya apakah alatnya masih garansi. Gudang hanya tahu produk itu pernah dijual puluhan unit.

Petugas membuka surat jalan satu per satu. Setengah hari habis, dan jawabannya tetap perkiraan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pastikan Manajer Gudang sudah memulainya di **Inventaris ▸ Konfigurasi ▸ Nomor Seri**. Tanpa itu, menunya tidak tampil.
2. Kirim satu unit alat yang dilacak ke pelanggan contoh, lalu isi nomornya saat memvalidasi.
3. Cari lagi nomor itu dengan langkah di bawah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Salin nomor seri dari label alat, bukan dari kardusnya.
2. Buka **Inventaris ▸ Produk ▸ Nomor Seri / Lot**, lalu cari nomornya.
3. Klik barisnya. Cocokkan nama produknya dengan alat yang dipegang.
4. Klik **Penelusuran**. Baris masuk menunjukkan nomor penerimaan dan tanggalnya. Baris keluar menunjukkan nomor pengirimannya.
5. Klik **Sales** untuk membuka pesanan pelanggannya.

> **Estafet ke Admin Penjualan:** untuk klaim garansi, kirimkan nomor pesanan dan tanggal pengirimannya.

## 5. Aturan & Guardrail di Balik Layar

- **Riwayatnya hanya selengkap pencatatannya.** Bila nomornya baru dicatat saat dikirim, unit itu tidak bisa ditelusuri ke penerimaan dan pemasoknya.
- **Perusahaan yang memilih kapan nomornya diminta.** Aturannya per kategori barang dan per operasi. Barang yang tidak dilacak tidak pernah ditanya.
- **Aplikasi Barcode mengenali nomor seri, tetapi tidak menampilkan riwayatnya.** Pakai untuk memastikan nomor itu terdaftar, lalu lanjutkan di menu Nomor Seri / Lot.
- **Harga beli tidak tampil untuk Staf Gudang.** Tanggal dan nomor dokumennya sudah cukup untuk menelusuri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomornya tidak ditemukan | Salah baca antara huruf O dan angka 0, atau tidak pernah dicatat | Cari sebagian nomornya. Bila tetap tidak ada, telusuri lewat nama pelanggan dan produk |
| Ada penerimaan, tetapi tidak ada pengiriman | Alat dikirim tanpa memilih nomor serinya | Cari pesanan pelanggan itu, lalu catat temuannya di riwayat nomor serinya |
| Menu Nomor Seri / Lot tidak ada | Pengaturannya belum dinyalakan | Minta Administrator menyalakannya |
| Produknya tidak sama dengan alat di tangan | Label tertukar atau nomor dipakai dua merek | Cocokkan juga merek dan modelnya sebelum menjawab pelanggan |

## 7. Checklist Selesai dengan Benar

- [ ] Nama produk di layar sama dengan alat yang dipegang.
- [ ] Nomor penerimaan dan nomor pengirimannya tercatat di jawaban.
- [ ] Alat yang belum punya nomor seri dilaporkan, supaya penerimaan berikutnya dicatat.
