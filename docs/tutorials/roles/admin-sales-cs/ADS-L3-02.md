---
id: ADS-L3-02
title: "Alat pelanggan rusak: cek garansi lalu buka perbaikan"
summary: "Telusuri nomor seri sampai ke pesanan dan fakturnya, tentukan garansinya, lalu buka order perbaikan dengan data yang benar."
primary_role: admin-sales-cs
related_roles: [teknisi-qc, gudang, finance]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_helpdesk, repair]
menu_paths:
  - "Helpdesk ▸ Tiket ▸ Tiket Saya"
  - "Perbaikan ▸ Order"
  - "Inventaris ▸ Produk ▸ Nomor Seri / Lot"
  - "Penjualan ▸ Order ▸ Penawaran"
deep_links:
  - label: "Helpdesk: Tiket Saya"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_mine"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
  - label: "Gudang: order perbaikan"
    url: "/odoo/repairs"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_user]
tags: [garansi, perbaikan, nomor seri, tiket, klaim]
required_permissions: [clickerp_helpdesk.group_helpdesk_user, sales_team.group_sale_salesman, stock.group_stock_user, account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Produk yang sudah pernah terkirim ke pelanggan. Data latihan hampir tidak memuat nomor seri, jadi buat satu dulu bersama Gudang."
last_verified_at: "2026-12-26"
friction_level: high_friction
current_step_count: 9
automation_potential: partial
friction_refs: [FRIC-RPR-01, FRIC-RPR-02, FRIC-TKT-01]
key_buttons: ["Konfirmasi Perbaikan", "Selesaikan Perbaikan", "Tutup Tiket"]
evidence_files:
  - addons/clickerp_helpdesk/models/ticket.py
  - addons/clickerp_roles/security/ir.access.csv
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Agen Layanan | Mencatat keluhan sebagai tiket |
| Admin Penjualan | Menelusuri pembelian dan menentukan garansi |
| Staf Gudang | Menerima alat dan membuat order perbaikan |
| Akuntan | Menagih perbaikan di luar garansi |

**Dipakai saat** pelanggan melaporkan alat rusak dan meminta garansi. **Hasil akhirnya** ada satu order perbaikan dengan keputusan garansi yang punya bukti.

## 2. Skenario Lapangan

Pelanggan menelepon: alatnya mati dan menurutnya masih garansi. Ia hanya menyebut nama barang dan perkiraan bulan beli.

Admin mencari faktur satu per satu. Karena lama, garansinya diiyakan saja, padahal alat itu dibeli dua tahun lalu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Minta Gudang menyiapkan satu produk berseri yang sudah dikirim ke pelanggan contoh.
2. Cari nomor serinya di **Inventaris ▸ Produk ▸ Nomor Seri / Lot**.
3. Lanjutkan dengan akun sesuai perannya. Satu akun tidak bisa mengerjakan seluruh alur ini.

Menu nomor seri hanya tampil bila administrator sudah menyalakan **Nomor Lot & Seri** di pengaturan Inventaris.

## 4. Langkah Penyelesaian & Titik Estafet

**Agen Layanan**

1. Buat tiket. Tulis nama alat, nomor seri di labelnya, gejalanya, dan sejak kapan. Minta foto label bila perlu.

> **Estafet ke Admin Penjualan:** agen tidak bisa membuka pesanan, pengiriman, atau faktur. Sebutkan nomor seri dan nama pelanggannya.

**Admin Penjualan**

2. Cari nomor serinya, buka, lalu klik **Sales**. Pesanan asalnya terbuka.
3. Dari pesanan itu, lihat tanggal pengiriman dan tanggal fakturnya. Bandingkan dengan masa garansi yang tertulis di penawaran atau kartu garansi.
4. Tulis keputusannya di pesanan itu: masih garansi atau tidak, beserta tanggal yang dipakai.

> **Estafet ke Gudang:** sampaikan nomor seri, pelanggan, dan keputusan garansinya. Admin Penjualan tidak bisa membuka menu Perbaikan.

**Staf Gudang**

5. Saat alatnya tiba, buka **Perbaikan ▸ Order**, lalu buat order baru. Isi pelanggan, produk, dan nomor serinya.
6. Centang **Bergaransi** hanya bila keputusannya masih garansi. Klik **Konfirmasi Perbaikan**.
7. Setelah selesai, catat suku cadang yang dipakai, lalu klik **Selesaikan Perbaikan**.

**Admin Penjualan**

8. Untuk perbaikan di luar garansi, buat penawaran biasa berisi jasa dan suku cadangnya. Mintalah persetujuan pelanggan sebelum alatnya dikerjakan.

> **Estafet ke Keuangan:** penawaran yang disetujui ditagih seperti pesanan biasa.

**Agen Layanan**

9. Kabari pelanggan, lalu klik **Tutup Tiket**.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem tidak menghitung masa garansi.** Centang **Bergaransi** adalah keputusan orang, jadi buktinya harus ditulis.
- **Tiket dan order perbaikan tidak saling terhubung.** Tulis nomor yang satu di yang lain.
- **Gudang tidak bisa membuat penawaran.** Harga adalah urusan Penjualan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomor serinya tidak ditemukan | Barang dikirim tanpa mencatat serinya | Cari pesanan lewat nama pelanggan dan produk, lalu cocokkan tanggalnya |
| **Quote** atau **Invoice** di order perbaikan ditolak | Tombolnya tampil, tetapi perannya tidak berhak | Minta Admin Penjualan membuat penawarannya |
| Jendela peringatan saat menyelesaikan perbaikan | Suku cadangnya belum tercatat terpakai | Periksa jumlah yang dipakai, lalu selesaikan lagi |
| Alat dibeli dari tempat lain | Tidak ada pesanan atas nomor seri itu | Perlakukan sebagai perbaikan berbayar |

## 7. Checklist Selesai dengan Benar

- [ ] Keputusan garansinya tertulis bersama tanggal kirim atau tanggal fakturnya.
- [ ] Order perbaikan memuat nomor seri yang sama dengan label alat.
- [ ] Perbaikan berbayar punya penawaran yang disetujui pelanggan.
