---
id: FIN-L4-02
title: "Tagih piutang lewat jatuh tempo secara bertingkat"
summary: "Ingatkan pelanggan yang menunggak menurut tingkatnya, jadwalkan pengingat berikutnya, dan ketahui mana yang harus ditelepon."
primary_role: finance
related_roles: [sales-b2b, manajer-direksi]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_account_followup, clickerp_account_reports]
menu_paths:
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Tindak Lanjut"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Laporan Tindak Lanjut"
deep_links:
  - label: "Buka Tindak Lanjut"
    url: "/odoo/action-clickerp_account_followup.action_partner_followup"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Laporan Tindak Lanjut"
    url: "/odoo/action-clickerp_account_followup.action_report_followup"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [piutang, penagihan, jatuh tempo, pengingat, menunggak]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Laporan Tindak Lanjut memuat pelanggan yang fakturnya lewat jatuh tempo, lengkap dengan tingkatnya."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 6
automation_potential: full_with_permission
friction_refs: [FRIC-FUP-01, FRIC-FUP-02, FRIC-FUP-03]
key_buttons: []
evidence_files:
  - addons/clickerp_account_followup/models/followup.py
  - addons/clickerp_account_followup/models/report_handler.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan atau petugas penagihan |
| **Dibantu oleh** | Sales pemilik pelanggan, untuk tunggakan yang tidak kunjung dibayar |
| **Dipakai saat** | Sekali seminggu, pada hari yang sama |
| **Yang harus sudah ada** | Pembayaran yang masuk sudah dicatat, dan email pelanggan sudah terisi |
| **Hasil akhir** | Setiap penunggak punya tingkat dan tanggal pengingat berikutnya |

## 2. Skenario Lapangan

Dua petugas menagih pelanggan yang sama pada hari yang sama. Pelanggan lain, yang tunggakannya lebih lama, tidak pernah dihubungi karena masing-masing mengira sudah ditangani rekannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Laporan Tindak Lanjut**. Baca kolom **Tingkat**, **Terlambat (hari)**, dan **Pengingat Berikutnya**.
2. Klik panah di depan satu nama untuk melihat fakturnya.
3. Jangan menekan **Kirim Pengingat** saat berlatih, kecuali emailnya alamat Anda sendiri.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat dulu pembayaran yang sudah masuk. Pelanggan yang sudah membayar tidak boleh ikut ditagih.
2. Buka **Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Laporan Tindak Lanjut**. Tentukan siapa yang didahulukan dari lamanya terlambat dan jumlahnya.
3. Buka **Keuangan & Akuntansi ▸ Pelanggan ▸ Tindak Lanjut**, lalu buka pelanggan itu. Pilih nama perusahaannya, bukan nama narahubungnya.
4. Di tab **Penagihan**, cari bagian **Tindak Lanjut Faktur**. Klik **Faktur Jatuh Tempo** untuk memastikan tagihannya benar.
5. Klik **Proses Tindak Lanjut**. Sistem mengirim email sesuai tingkatnya dan mengisi **Pengingat Berikutnya**.
6. Untuk pelanggan yang sudah di tingkat terakhir, telepon. Isi **Pengingat Berikutnya** dengan tanggal yang dijanjikan, dan tulis janjinya di riwayat pelanggan.

> **Estafet ke Sales:** sebutkan pelanggan, jumlah, dan tanggal janjinya. Sales yang menahan pesanan baru atau meminta uang muka.

## 5. Aturan & Guardrail di Balik Layar

- **Tingkatnya mengikuti faktur yang paling lama.** Bawaannya tiga: pengingat ramah setelah 3 hari, pengingat kedua setelah 14 hari, dan surat penagihan setelah 30 hari. Tingkat kedua dan ketiga juga membuat kegiatan untuk petugas.
- **Tingkat yang sama tidak dikirim dua kali** oleh **Proses Tindak Lanjut**.
- **Setelah tingkat terakhir tidak ada email lagi.** Pelanggan tetap di daftar sampai membayar atau tanggalnya dijadwalkan ulang.
- **Pengingat otomatis mati bawaan.** Administrator menyalakannya di Pengaturan, lewat **Pengingat Faktur Otomatis**. Setelah menyala, langkah 5 berjalan sendiri setiap hari.
- **Pengingat: Manual** mengeluarkan satu pelanggan dari pengiriman otomatis. Pakai untuk pelanggan yang selalu ditangani langsung.
- **Sales bisa melihat status penagihan, tetapi tidak bisa mengirim pengingat** dari sini.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Muncul "0 pelanggan diproses" | Yang dipilih adalah narahubung, bukan perusahaannya | Buka perusahaannya, lalu proses dari sana |
| "Pelanggan ini tidak memiliki alamat email." | Email kontaknya kosong | Isi email bagian keuangannya, lalu ulangi |
| Sudah menekan **Kirim Pengingat**, tetapi pelanggan masih di daftar | Tombol itu hanya mengirim pesan, tidak mengubah tingkat dan tanggal | Isi **Pengingat Berikutnya** sendiri, atau pakai **Proses Tindak Lanjut** |
| Faktur sedang dipersoalkan pelanggan | Sistem tidak tahu ada sengketa | Ubah **Pengingat** menjadi **Manual** sampai sengketanya selesai |

## 7. Checklist Selesai dengan Benar

- [ ] Pembayaran yang masuk sudah dicatat sebelum pengingat dikirim.
- [ ] Setiap pelanggan di tingkat terakhir sudah ditelepon dan punya tanggal janji.
- [ ] Sales tahu pelanggan mana yang masih menunggak.
