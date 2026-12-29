---
id: MGT-L4-03
title: "Target, scorecard, dan kunci laporan penjualan bulanan"
summary: "Isi target bulan depan, bereskan data bulan lalu, lalu kunci laporannya supaya angkanya tidak berubah saat rapat."
primary_role: manajer-direksi
related_roles: [sales-b2b, sales-proyek]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_sales_marketing_report]
menu_paths:
  - "Laporan Penjualan ▸ Target"
  - "Laporan Penjualan ▸ Laporan Tim"
  - "Laporan Penjualan ▸ Scorecard Sales"
  - "Laporan Penjualan ▸ Laporan Terkunci"
deep_links:
  - label: "Buka Target"
    url: "/odoo/action-clickerp_sales_marketing_report.action_target"
    required_permissions: [clickerp_sales_marketing_report.group_self]
  - label: "Buka Laporan Tim"
    url: "/odoo/action-clickerp_sales_marketing_report.action_page_team"
    required_permissions: [clickerp_sales_marketing_report.group_self]
  - label: "Buka Scorecard Sales"
    url: "/odoo/action-clickerp_sales_marketing_report.action_page_user"
    required_permissions: [clickerp_sales_marketing_report.group_self]
  - label: "Buka Laporan Terkunci"
    url: "/odoo/action-clickerp_sales_marketing_report.action_report"
    required_permissions: [clickerp_sales_marketing_report.group_org]
tags: [target, scorecard, laporan penjualan, kunci, revisi]
required_permissions: [clickerp_sales_marketing_report.group_org]
visibility: management_only
status: verified
sandbox_anchor: "Laporan Januari sampai November 2026 sudah terkunci."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_sales_marketing_report/models/target.py
  - addons/clickerp_sales_marketing_report/models/snapshot.py
  - addons/clickerp_sales_marketing_report/models/page.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Direktur | Menetapkan target, mengunci laporan, dan menyetujui revisi |
| Manajer Penjualan | Menyiapkan target dan membahas scorecard dengan sales |
| Sales | Membaca scorecard sendiri dan memperbaiki datanya sebelum dikunci |

**Dipakai saat** akhir bulan dan hari pertama bulan berikutnya. **Hasil akhirnya** target bulan baru sudah terisi, dan angka bulan lalu tidak berubah lagi.

## 2. Skenario Lapangan

Laporan penjualan bulan lalu dibacakan dua kali dalam sebulan, dan angkanya berbeda. Ada faktur yang dibatalkan di antaranya. Rapat habis untuk berdebat angka mana yang benar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Laporan Penjualan ▸ Laporan Tim** untuk bulan berjalan. Baca **Target dan Pencapaian**.
2. Buka **Laporan Penjualan ▸ Laporan Terkunci**. Bulan-bulan sebelumnya sudah dikunci.
3. Buka satu laporan terkunci dan bandingkan dengan bulan yang sama di **Laporan Tim**.

## 4. Langkah Penyelesaian & Titik Estafet

**Sebelum bulan baru dimulai**

1. **Manajer Penjualan:** mulai tanggal 25, klik pengingat target di **Pekerjaan Saya**, atau **Salin dari Periode Lalu** di **Laporan Penjualan ▸ Target**. Tujuannya sudah bulan depan bila bulan ini sudah punya target. Isi **Ubah Angka (%)** bila targetnya naik, lalu klik **Salin**.
2. **Manajer Penjualan:** pakai saringan **Belum Lengkap**. Lengkapi sales atau tim yang belum punya target, dan pastikan bobotnya berjumlah 100%.

> **Estafet ke Direktur:** targetnya siap dibaca. Direktur membandingkannya dengan hasil tiga bulan terakhir sebelum disampaikan ke sales.

**Hari pertama bulan baru**

3. **Sales:** buka **Laporan Penjualan ▸ Scorecard Sales**. Laporkan angka yang janggal hari itu, bukan setelah rapat.
4. **Manajer Penjualan:** perbaiki dokumen sumbernya, misalnya faktur yang salah penjual atau penawaran kalah yang belum ditutup.
5. **Manajer Penjualan:** baca **Laporan Tim** bulan lalu sampai bagian terakhir, termasuk piutang dan alasan kalah.

> **Estafet ke Direktur:** datanya sudah diperbaiki dan siap dikunci. Sebutkan hal yang masih diperdebatkan.

6. **Direktur:** di **Laporan Terkunci**, klik **Kunci Sekarang** untuk bulan lalu. Mulai saat itu, rapat memakai angka ini.
7. **Direktur:** bila ada kesalahan setelah dikunci, buka laporannya dan klik **Buat Revisi**. Isi alasannya. Versi lama tetap tersimpan.

## 5. Aturan & Guardrail di Balik Layar

- **Bulan hanya bisa dikunci setelah berakhir.** Laporan bulan berjalan bertanda sementara.
- **Yang mengunci dan merevisi** hanya orang dengan hak mengunci laporan, umumnya Direktur. Manajer Penjualan tidak bisa.
- **Revisi wajib beralasan** dan diberi nomor, sehingga perubahan angkanya bisa dilacak.
- **Salinan target tidak menimpa** target yang sudah ada.
- **Pengingatnya berhenti begitu ada satu target bulan depan.** Karena itu periksa saringan **Belum Lengkap** setelah menyalin. Tanggal mulainya diatur di Pengaturan Laporan.
- **Skor dibatasi.** Capaian satu ukuran dihitung paling banyak 120%, jadi satu angka besar tidak menutupi yang lain.
- **Skor ditahan** bila ukuran yang bisa dinilai kurang dari 60% bobotnya. Target nol tidak dinilai.
- **Laba kotor hanya tampil** untuk yang berhak melihat modal.
- **Rinciannya ada di** [panduan membaca scorecard sendiri](/help/SLB-L4-01) untuk sales.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Hasil salinan masuk ke bulan berjalan | Bulan ini belum punya target, jadi itu yang diusulkan | Hapus salinan yang salah, lalu salin lagi dengan bulan yang benar |
| Capaian ribuan persen | Targetnya terlalu kecil atau salah satuan | Perbaiki target bulan berikutnya. Target bulan yang sudah lewat jangan diubah demi skor |
| Skor sales kosong | Targetnya belum ada atau bobotnya belum cukup | Lengkapi targetnya |
| Tombol **Buat Revisi** ditolak | Akun Anda tidak punya hak mengunci | Minta Direktur, dan siapkan alasannya |
| Angka terkunci berbeda dengan daftar faktur | Ada dokumen yang berubah setelah dikunci | Ini memang gunanya dikunci. Putuskan perlu revisi atau dicatat di bulan berikutnya |

## 7. Checklist Selesai dengan Benar

- [ ] Semua sales dan tim punya target bulan ini dengan bobot 100%.
- [ ] Laporan bulan lalu sudah terkunci sebelum rapat.
- [ ] Setiap revisi punya alasan yang bisa dibaca orang lain.
