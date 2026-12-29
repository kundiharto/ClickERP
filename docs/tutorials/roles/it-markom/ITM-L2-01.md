---
id: ITM-L2-01
title: "Buat katalog berharga tanpa memakai harga yang sudah kedaluwarsa"
summary: "Susun katalog dari harga yang masih berlaku. Bila satu harga berakhir, katalognya pensiun sendiri dan harus disusun ulang."
primary_role: it-markom
related_roles: [purchasing, sales-b2b, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_pi_creative, clickerp_pi_core]
menu_paths:
  - "Produk Intelijen ▸ Kreatif ▸ Katalog & Brosur"
  - "Produk Intelijen ▸ Kreatif ▸ Pustaka Aset"
  - "Produk Intelijen ▸ Kreatif ▸ Papan Permintaan Kreatif"
deep_links:
  - label: "Buka Katalog & Brosur"
    url: "/odoo/action-clickerp_pi_creative.action_pi_catalog"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Pustaka Aset"
    url: "/odoo/action-clickerp_pi_creative.action_pi_asset"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Papan Permintaan Kreatif"
    url: "/odoo/action-clickerp_pi_creative.action_pi_creative_request"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [katalog, brosur, daftar harga, kedaluwarsa, rilis, harga]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Kreatif ▸ Katalog & Brosur masih kosong. Buat satu katalog latihan berisi dua produk, klik Susun, dan jangan dirilis."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Susun", "Buat PDF sebagai Aset", "Unduh PDF", "Rilis", "Pensiunkan", "Buka Kembali sebagai Draf"]
evidence_files:
  - addons/clickerp_pi_creative/models/catalog.py
  - addons/clickerp_pi_creative/models/events.py
  - addons/clickerp_pi_creative/models/asset.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Tim IT, Digital & Markom |
| **Dibantu oleh** | Staf Pembelian (memperbarui harga) dan Manajer Kreatif (menyetujui dan merilis) |
| **Dipakai saat** | Sales meminta katalog, brosur, atau daftar harga yang memuat harga jual |
| **Yang harus sudah ada** | Produknya disetujui, dan harganya punya versi penawaran yang aktif |
| **Hasil akhir** | Katalog dirilis dengan tanggal berlaku yang jelas |

## 2. Skenario Lapangan

Brosur bulan lalu masih beredar di WhatsApp. Pelanggan mengirim fotonya dan menagih harga di sana, padahal pemasok sudah menaikkan harga dua minggu yang lalu.

Tidak ada yang salah dengan desainnya. Masalahnya, tidak ada yang tahu harga di brosur itu sudah berakhir.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kreatif ▸ Katalog & Brosur** dan klik **Baru**. Beri judul "Latihan" dan centang **Memuat Harga**.
2. Pilih dua atau tiga produk, lalu klik **Susun**. Baca **Isi Katalog**: mana yang termuat, dan mengapa yang lain dikecualikan.
3. Baca **Berlaku Sampai**. Tanggal itu mengikuti harga yang paling cepat berakhir. Biarkan katalognya tidak dirilis.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buat katalognya, pilih **Jenis**, lalu centang **Memuat Harga**. Jenis **Daftar Harga** selalu memuat harga.
2. Isi **Produk Dipilih**, lalu klik **Susun**.
3. Baca **Alasan Dikecualikan** pada produk yang tidak termuat, dan selesaikan dulu bila produk itu memang harus ada.
4. Pilih berkas desainnya di **Berkas Katalog (Aset)**, atau pilih **Tata Letak** lalu klik **Buat PDF sebagai Aset**. PDF-nya sudah berfoto dan berlogo.
5. Buka asetnya dan klik **Ajukan Persetujuan**.
6. Setelah asetnya disetujui, minta Manajer Kreatif mengklik **Rilis**.
7. Bagikan berkasnya bersama tanggal **Berlaku Sampai**.

> **Estafet ke Staf Pembelian:** kirim daftar produk yang dikecualikan karena belum ada penawaran berlaku. Ia yang memperbarui harganya. Setelah itu, klik **Susun** sekali lagi.

> **Estafet ke Manajer Kreatif:** ia memeriksa desainnya, bukan harganya. Orang yang membuat aset tidak bisa menyetujuinya sendiri.

## 5. Aturan & Guardrail di Balik Layar

- **Katalog tidak menyimpan harga ketikan.** Harganya diambil dari versi penawaran yang aktif saat disusun.
- **Harga yang berakhir memensiunkan katalognya.** Hal yang sama terjadi bila harga itu diganti atau ditarik. Aset yang memuat harga itu ikut pensiun.
- **Rilis memeriksa sekali lagi.** Harga yang sudah berakhir atau spesifikasi yang berubah sejak disusun akan menahannya.
- **Katalog yang sudah dirilis terkunci.** Produk dan harganya tidak bisa diganti di tempat.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Semua produk dikecualikan | Belum disetujui, diblokir, atau tidak punya harga yang aktif | Baca alasannya satu per satu. Produk tanpa harga dikirim ke Pembelian |
| **Rilis** ditolak | Asetnya belum disetujui, atau ada harga yang berakhir | Baca daftar di pesannya, perbaiki, lalu **Susun** ulang |
| Katalognya tiba-tiba **Dipensiunkan** | Salah satu harganya berakhir | Klik **Buka Kembali sebagai Draf**, lalu **Susun** dan buat PDF-nya lagi |
| Tanggal berlakunya pendek sekali | Satu produk harganya hampir berakhir | Keluarkan produk itu, atau minta harganya diperbarui |
| PDF lama masih beredar di pelanggan | Berkas yang sudah terkirim tidak bisa ditarik | Kabari Sales hari itu juga dan kirim versi baru |
| **Unduh PDF** dipakai sebelum dirilis | Tombolnya sudah ada sejak katalog tersusun | Jangan bagikan ke luar. PDF itu belum disetujui |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada produk penting di daftar yang dikecualikan.
- [ ] Asetnya disetujui oleh orang lain.
- [ ] Statusnya **Dirilis** dan **Berlaku Sampai** terbaca di pesan pengirimannya.
- [ ] Sales tahu katalog mana yang digantikan.
