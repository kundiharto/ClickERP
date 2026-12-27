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
sandbox_anchor: "Daftar Tindak Lanjut memuat pelanggan yang fakturnya lewat jatuh tempo, yang paling lama di atas."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 6
automation_potential: full_with_permission
friction_refs: []
key_buttons: ["Proses Tindak Lanjut"]
evidence_files:
  - addons/clickerp_account_followup/models/followup.py
  - addons/clickerp_account_followup/models/report_handler.py
  - addons/clickerp_account_followup/models/hold.py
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

1. Buka **Tindak Lanjut**. Baca kolom **Tingkat**, **Telat (hari)**, **Total Terlambat**, **Diingatkan** (tanggal email terakhir), dan **Berikutnya**.
2. Klik **Faktur** di satu baris untuk melihat tagihannya.
3. Jangan menekan **Kirim Pengingat** atau **Proses Tindak Lanjut** saat berlatih, kecuali emailnya alamat Anda sendiri.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat dulu pembayaran yang sudah masuk. Pelanggan yang sudah membayar tidak boleh ikut ditagih.
2. Buka **Keuangan & Akuntansi ▸ Pelanggan ▸ Tindak Lanjut**. Satu baris untuk satu pelanggan, dan yang paling lama terlambat ada di atas.
3. Klik **Faktur** di barisnya untuk memastikan tagihannya benar.
4. Ada faktur yang sedang dipersoalkan? Buka fakturnya, klik **Tunda Penagihan**, lalu isi alasan dan tanggalnya. Faktur lain milik pelanggan itu tetap ditagih.
5. Centang pelanggannya, lalu klik **Proses Tindak Lanjut**. Sistem mengirim email sesuai tingkatnya dan mengisi **Pengingat Berikutnya**. Untuk satu pelanggan dengan pesan yang ingin Anda ubah dulu, klik **Kirim Pengingat** di barisnya.
6. Untuk pelanggan yang sudah di tingkat terakhir, telepon. Buka pelanggannya, lalu di tab **Penagihan** isi **Pengingat Berikutnya** dengan tanggal yang dijanjikan, dan tulis janjinya di riwayat pelanggan.

> **Estafet ke Sales:** sebutkan pelanggan, jumlah, dan tanggal janjinya. Sales yang menahan pesanan baru atau meminta uang muka.

## 5. Aturan & Guardrail di Balik Layar

- **Tingkatnya mengikuti faktur yang paling lama.** Bawaannya tiga: pengingat ramah setelah 3 hari, pengingat kedua setelah 14 hari, dan surat penagihan setelah 30 hari. Tingkat kedua dan ketiga juga membuat kegiatan untuk petugas.
- **Tingkat yang sama tidak dikirim dua kali** oleh **Proses Tindak Lanjut**. **Kirim Pengingat** ikut dihitung: tingkat, **Pengingat Terakhir**, dan tanggal berikutnya terisi sendiri. Tanggal janji yang sudah Anda isi tidak diubah.
- **Faktur yang ditunda dilewati semua pengingat** sampai tanggalnya, termasuk WhatsApp dan saran di Insights. Hanya Akuntan yang bisa menundanya, dan alasannya tercatat di faktur.
- **Setelah tingkat terakhir tidak ada email lagi.** Pelanggan tetap di daftar sampai membayar atau tanggalnya dijadwalkan ulang.
- **Pengingat otomatis mati bawaan.** Administrator menyalakannya di Pengaturan, lewat **Pengingat Faktur Otomatis**. Setelah menyala, langkah 5 berjalan sendiri setiap hari.
- **Pengingat: Manual** mengeluarkan satu pelanggan dari pengiriman otomatis. Pakai untuk pelanggan yang selalu ditangani langsung.
- **Sales bisa melihat status penagihan, tetapi tidak bisa mengirim pengingat** dari sini.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "… dilewati karena tingkatnya sudah dikirim atau belum waktunya" | Tingkat itu sudah pernah dikirim, atau keterlambatannya belum mencapai tingkat pertama | Lihat kolom **Diingatkan** dan **Berikutnya** di barisnya |
| "Pelanggan ini tidak memiliki alamat email." | Email kontaknya kosong | Isi email bagian keuangannya, lalu ulangi |
| Sudah menekan **Kirim Pengingat**, tetapi pelanggan masih di daftar | Sudah di tingkat terakhir, jadi tidak ada tanggal berikutnya | Telepon, lalu isi **Pengingat Berikutnya** dengan tanggal janjinya |
| Faktur yang ditunda sudah beres lebih cepat | Tanggal tundanya belum lewat | Buka fakturnya, lalu klik **Lanjutkan Penagihan** |

## 7. Checklist Selesai dengan Benar

- [ ] Pembayaran yang masuk sudah dicatat sebelum pengingat dikirim.
- [ ] Setiap pelanggan di tingkat terakhir sudah ditelepon dan punya tanggal janji.
- [ ] Sales tahu pelanggan mana yang masih menunggak.
