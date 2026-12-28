---
id: FIN-L3-03
title: "Pelanggan membayar kurang karena memotong PPh kita"
summary: "Kenali potongan PPh dari transfernya, lunasi fakturnya, dan tunggu bukti potongnya sampai diterima."
primary_role: finance
related_roles: [sales-proyek, admin-sales-cs]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_l10n_id_tax, clickerp_bank_reconcile, clickerp_bank_tax]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Bukti Potong dari Pelanggan"
deep_links:
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Bukti Potong dari Pelanggan"
    url: "/odoo/action-clickerp_l10n_id_tax.action_withheld"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [pph 23, bukti potong, kurang bayar, potongan pajak, jasa, transfer, rekonsiliasi]
required_permissions: [clickerp_l10n_id_tax.group_tax_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Buat faktur jasa untuk pelanggan contoh, lalu catat transfer yang kurang 2% dari DPP-nya."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Validasi"]
evidence_files:
  - addons/clickerp_bank_tax/models/bank_tax.py
  - addons/clickerp_bank_reconcile/models/bank_combo.py
  - addons/clickerp_l10n_id_tax/models/withheld.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Penjualan Proyek dan Admin Penjualan, untuk meminta bukti potong ke pelanggan |
| **Dipakai saat** | Transfer pelanggan kurang dari nilai fakturnya, biasanya untuk jasa |
| **Yang harus sudah ada** | Faktur yang sudah dikonfirmasi dan mutasi bank yang sudah diimpor |
| **Hasil akhir** | Fakturnya lunas, dan potongannya punya bukti potong |

## 2. Skenario Lapangan

Faktur jasa kalibrasi dibayar kurang 2%. Pelanggan memang wajib memotong PPh 23, jadi uangnya tidak akan ditransfer.

Fakturnya dibiarkan bersisa sedikit, dan pelanggan terus menerima pengingat. Menjelang lapor pajak, baru diketahui bukti potongnya tidak pernah diminta.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat faktur jasa untuk pelanggan contoh, lalu konfirmasi.
2. Catat transaksi bank sebesar nilai faktur dikurangi 2% dari DPP, dengan nomor faktur di keterangannya.
3. Buka **Rekonsiliasi** pada transaksi itu. Potongannya muncul di **Transfer gabungan**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Rekonsiliasi**, lalu klik **Rekonsiliasi** pada transfernya.
2. Baca bagian **Transfer gabungan**. Di sana tertulis fakturnya, jumlahnya, dan potongan PPh yang menjelaskan selisihnya.
3. Cocokkan jenis potongannya dengan rincian dari pelanggan, lalu klik **Pilih**. Periksa sekali lagi, lalu klik **Validasi**. Fakturnya lunas penuh.
4. Buka **Bukti Potong dari Pelanggan**. Barisnya sudah ada dengan status **Menunggu berkas**.

> **Estafet ke Penjualan Proyek atau Admin Penjualan:** kirim nama pelanggan, nomor faktur, dan jumlah yang dipotong. Minta bukti potongnya ke pelanggan pada minggu yang sama.

5. Setelah berkasnya datang, buka barisnya. Unggah **Berkas Bukti Potong**, lalu isi **Nomor Bukti Potong** dan tanggalnya.
6. Cocokkan jumlah di berkas dengan **PPh Dipotong**. Statusnya menjadi **Diterima**.

## 5. Aturan & Guardrail di Balik Layar

- **PPh dihitung dari DPP, bukan dari nilai faktur termasuk PPN.** Potongan yang jumlahnya tidak pas tidak ditawarkan.
- **Yang dikenali sejak awal adalah PPh 23 jasa dan PPh 22 pemungut.** Jenis lainnya ditambahkan Manajer Keuangan di **Konfigurasi** pajak.
- **Potongannya bukan biaya.** Ia dicatat sebagai pajak dibayar di muka, dan bisa diperhitungkan kembali bila bukti potongnya ada.
- **Status baru berubah setelah berkasnya diunggah.** Mengisi nomor saja belum cukup.
- **Yang ditunggu lebih dari 30 hari diingatkan sendiri.** Kartunya muncul di **Insights**, dan salesperson pelanggannya mendapat aktivitas **Minta Bukti Potong**. Jaraknya diatur Manajer Keuangan di **Konfigurasi** pajak.
- **Barisnya mengikuti pencocokan bank.** Bila pencocokannya dibatalkan, bukti potongnya ikut dibatalkan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak ada tawaran potongan | Tarifnya berbeda, atau fakturnya sudah pernah dibayar sebagian | Minta rincian pelanggan. Centang fakturnya, pilih **lunas penuh**, isi akun pajak dibayar di mukanya, lalu buat sendiri barisnya di **Bukti Potong dari Pelanggan** |
| Yang ditawarkan PPh 23, padahal fakturnya hanya barang | Selisihnya kebetulan 2% dari DPP | Jangan divalidasi. Tanyakan dasar potongannya ke pelanggan |
| Tertulis ada lebih dari satu kemungkinan yang sama kuatnya | Beberapa gabungan faktur jumlahnya sama | Minta pelanggan menyebut nomor faktur yang dibayar |
| Jumlah di bukti potong berbeda | Pelanggan memotong dari dasar yang lain | Minta pelanggan membetulkan. Jangan mengubah angka di sistem agar sama |
| Bukti potongnya tidak kunjung datang | Pelanggan belum menerbitkannya | Pakai saringan **Ditunggu Lebih dari 30 Hari**, lalu tagih mulai dari yang terlama |

## 7. Checklist Selesai dengan Benar

- [ ] Faktur yang dipotong berstatus lunas, tanpa sisa kecil.
- [ ] Setiap potongan punya baris di **Bukti Potong dari Pelanggan**.
- [ ] Yang masih **Menunggu berkas** sudah ditagih ke pelanggannya.
