---
id: SLP-L3-02
title: "Sewa alat ukur per hari dengan deposit dan jadwal kembali"
summary: "Sewakan alat dengan penawaran dan dua perpindahan stok, supaya tanggal kembalinya terlihat dan depositnya tidak dihitung sebagai penjualan."
primary_role: sales-proyek
related_roles: [gudang, teknisi-qc, finance]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [sale, stock, account]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [sewa, deposit, jadwal kembali, stok]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Belum ada alat sewa di data latihan. Buat jasa dan lokasinya lebih dulu."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-RNT-01]
key_buttons: []
evidence_files:
  - addons/clickerp_quotation/models/sale_order.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Membuat penawaran sewa, memeriksa tanggalnya, dan menagih alatnya kembali |
| Gudang | Mengeluarkan alat dan menerimanya kembali |
| Teknisi | Memeriksa alat sebelum berangkat dan sesudah kembali |
| Finance | Mengembalikan deposit setelah alatnya diperiksa |

**Dipakai saat** pelanggan ingin menyewa alat, bukan membelinya. **Hasil akhirnya** alat kembali tepat waktu, sewanya tertagih, dan depositnya dikembalikan.

> ClickERP belum punya modul sewa. Panduan ini memakai penawaran dan perpindahan stok biasa. Tidak ada kalender sewa, dan bentrok jadwal harus Anda periksa sendiri.

## 2. Skenario Lapangan

Sebuah kontraktor menyewa alat ukur ketebalan selama lima hari. Alatnya kembali tiga hari terlambat, padahal sudah dijanjikan ke penyewa lain. Depositnya juga terlanjur dicatat sebagai penjualan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Data latihan belum punya alat sewa. Kerjakan dulu **Persiapan sekali saja** di bagian 4.
2. Buat penawaran untuk satu pelanggan: jasa sewa 5 hari dan satu deposit.
3. Buat perpindahan keluar dan kembalinya. Lalu coba sewa kedua yang tanggalnya bertabrakan, dan lihat prakiraan stoknya menjadi minus.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali saja**

- **Administrator** menyalakan **Lokasi Penyimpanan** di **Inventaris ▸ Konfigurasi ▸ Pengaturan**. Tanpa ini, menu perpindahan antar lokasi tidak ada.
- **Administrator** membuat dua jasa: sewa alat dengan satuan **Hari**, dan deposit sewa. Deposit tidak kena pajak dan memakai akun titipan pelanggan yang dipilih Finance, bukan akun penjualan.
- **Manajer Gudang** membuat lokasi internal bernama "Alat Disewa", di luar lokasi stok gudang utama. Alat yang disewakan dibuat sebagai produk tersendiri, terpisah dari unit yang dijual.

**Setiap ada sewa**

1. **Sales:** buka alat sewanya dan lihat **Forecasted** pada tanggal yang diminta. Bila hasilnya nol atau minus, alatnya sudah dijanjikan.
2. **Sales:** buat penawaran di **Sales ▸ Order ▸ Penawaran**. Isi jasa sewa sejumlah hari, lalu deposit satu. Tulis nomor seri, tanggal keluar, tanggal kembali, dan denda terlambat di catatannya.
3. **Sales:** setelah disetujui pelanggan, klik **Konfirmasi**, lalu buat fakturnya.

> **Estafet ke Gudang:** beri tahu nomor pesanan, nama alat, tanggal keluar, dan tanggal kembali. Pesanan jasa tidak membuat surat jalan sendiri.

4. **Gudang:** buat dua perpindahan di **Inventaris ▸ Operasi ▸ Transfer ▸ Internal**. Yang pertama dari stok ke "Alat Disewa" pada tanggal keluar. Yang kedua kebalikannya pada tanggal kembali. Isi **Tanggal Terjadwal** keduanya hari itu juga.
5. **Teknisi:** periksa dan foto alatnya, lalu lampirkan di perpindahan keluar. **Gudang** memvalidasinya setelah alat diserahkan.
6. **Sales:** hubungi penyewa sehari sebelum tanggal kembali. Bila diperpanjang, tambah harinya di pesanan dan minta Gudang menggeser tanggal kembalinya.
7. **Gudang:** validasi perpindahan kembali setelah **Teknisi** memeriksa alatnya.

> **Estafet ke Finance:** kirim hasil pemeriksaan dan jumlah hari terlambat.

8. **Finance:** buat nota kredit hanya untuk baris deposit, lalu catat pengembaliannya. Denda atau kerusakan ditagih sebagai baris tersendiri, jangan dipotong diam-diam dari deposit.

## 5. Aturan & Guardrail di Balik Layar

- **Deposit adalah utang kepada pelanggan.** Karena akunnya terpisah, deposit tidak ikut menaikkan penjualan.
- **Dua perpindahan dibuat bersamaan** supaya tanggal kembalinya ikut dihitung di prakiraan stok.
- **Bentrok hanya terlihat, tidak ditahan.** Pesanan sewa kedua tetap bisa dikonfirmasi walau alatnya masih dipinjam.
- **Alat di "Alat Disewa" masih milik perusahaan.** Nilainya tetap ada di persediaan, tetapi tidak boleh dijanjikan ke pembeli.
- **Tidak ada pengingat otomatis untuk alat yang terlambat.** Gudang memeriksa perpindahan yang lewat jadwal setiap pagi.
- **Alurnya baru dicoba dengan data contoh.** Mulailah dengan satu alat sebelum dipakai untuk semuanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menu **Internal** tidak ada | **Lokasi Penyimpanan** belum dinyalakan | Minta Administrator menyalakannya |
| Prakiraan stok minus | Dua sewa memakai alat yang sama pada tanggal yang sama | Tawarkan tanggal lain atau alat pengganti sebelum mengonfirmasi |
| Alat belum kembali pada tanggalnya | Penyewa terlambat | Hubungi hari itu, geser tanggal kembalinya, dan kabari penyewa berikutnya |
| Deposit masuk ke penjualan | Jasa deposit memakai akun penjualan | Minta Finance memperbaiki akun di jasanya dan mengoreksi fakturnya |
| Alat kembali rusak | Kerusakan terjadi saat disewa | Simpan fotonya, buat perbaikan, dan tagih sesuai perjanjian |

## 7. Checklist Selesai dengan Benar

- [ ] Tanggal keluar dan tanggal kembali sama-sama punya perpindahan.
- [ ] Prakiraan stok alat itu tidak minus pada tanggal mana pun.
- [ ] Alat sudah diperiksa sebelum deposit dikembalikan.
- [ ] Deposit tercatat sebagai titipan, bukan penjualan.
