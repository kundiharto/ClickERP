---
id: MGT-L4-08
title: "Hitung komisi sales dari faktur yang sudah lunas"
summary: "Pasang skema komisi, periksa hitungan bulanannya, lalu minta orang lain menguncinya supaya masuk ke slip gaji."
primary_role: manajer-direksi
related_roles: [sales-b2b, hr-ga, finance]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_hcm_commission, clickerp_payroll]
menu_paths:
  - "Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi"
  - "Payroll ▸ Komisi ▸ Komisi Bulanan"
  - "Payroll ▸ Komisi ▸ Pembagian Komisi"
deep_links:
  - label: "Buka Komisi Bulanan"
    url: "/odoo/action-clickerp_hcm_commission.action_period"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Skema Komisi"
    url: "/odoo/action-clickerp_hcm_commission.action_plan"
    required_permissions: [clickerp_payroll.group_payroll_manager]
  - label: "Buka Pembagian Komisi"
    url: "/odoo/action-clickerp_hcm_commission.action_split"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [komisi, sales, faktur lunas, insentif, slip gaji]
required_permissions: [clickerp_payroll.group_payroll_manager]
visibility: management_only
status: verified
sandbox_anchor: "Belum ada skema komisi di data latihan. Buat satu skema untuk satu sales lebih dulu."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_hcm_commission/models/period.py
  - addons/clickerp_hcm_commission/views/period_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Direksi, untuk tarif dan dasarnya |
| **Disiapkan oleh** | Manajer SDM |
| **Diperiksa oleh** | Manajer Keuangan atau penyetuju komisi lain, bukan penyiapnya |
| **Dipakai saat** | Awal bulan, sebelum pay run |
| **Hasil akhir** | Komisi terkunci dan masuk ke slip gaji bulan berikutnya |

## 2. Skenario Lapangan

Komisi dihitung di lembar kerja dari daftar penjualan. Sales protes karena satu fakturnya terlewat. Keuangan protes karena faktur yang belum dibayar ikut dihitung.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat satu **Skema Komisi** untuk satu sales, dengan **Berlaku Mulai** tanggal 1 bulan lalu.
2. Buka **Komisi Bulanan**, buat periode bulan lalu, lalu baca tab **Rincian**.
3. Jangan mengunci hasil latihan, karena jumlahnya masuk ke slip gaji.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer SDM:** buka **Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi**. Isi siapa yang memakainya, **Dihitung dari**, **Cara Bertingkat**, dan tarifnya. Tingkat pertama mulai dari 0. Ini cukup sekali.
2. **Manajer SDM:** bila satu faktur dikerjakan beberapa orang, isi **Pembagian Komisi** sampai jumlahnya 100%.
3. **Manajer SDM:** buka **Payroll ▸ Komisi ▸ Komisi Bulanan**. Periode bulan lalu disiapkan sendiri setelah ada skema.
4. **Manajer SDM:** baca pita di atasnya: satu baris per penjual beserta sebabnya. Klik **Lengkapi** untuk membuka data yang kurang, atau **Tidak Berkomisi** bila ia memang tidak mendapat komisi. Lalu klik **Hitung Ulang**.
5. **Manajer SDM:** periksa tab **Rincian**. Koreksi ditambahkan sebagai baris penyesuaian dengan keterangannya.
6. **Manajer SDM:** klik **Kirim untuk Diperiksa**.

> **Estafet ke Penyetuju:** pemberitahuannya muncul di Kepegawaian Saya, bagian **Menunggu Keputusan Saya**. Penyetuju mencocokkan beberapa faktur dengan pembayarannya.

7. **Penyetuju:** klik **Setujui dan Kunci**. Jumlahnya masuk ke slip gaji mulai bulan yang tertulis di **Masuk Slip Mulai**.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya faktur yang lunas penuh yang dihitung.** Uang muka dan cicilan belum menghasilkan komisi.
- **Angka dari faktur tidak bisa diketik ulang.** Perubahannya selalu berupa penyesuaian yang terlihat.
- **Penyiap dan penerima komisi tidak bisa mengunci.** Harus ada orang lain.
- **Bulannya berurutan.** Bulan berikutnya menunggu bulan sebelumnya dikunci, supaya pembayarannya tidak masuk ke bulan yang salah.
- **Retur setelah komisi dibayar ditarik kembali** di bulan berikutnya, tanpa memotong gaji pokok.
- **Skema yang sudah dipakai tidak bisa diubah.** Isi tanggal akhirnya, lalu buat skema baru.
- **Sales hanya melihat komisinya sendiri**, setelah dikunci.
- **Direksi tidak melihat komisi sejak awal.** Bila ditunjuk di **Kebijakan SDM ▸ Komisi**, yang terbuka hanya **Total Komisi** per bulan, tanpa nama. Bila penerimanya satu orang, totalnya sama dengan komisi orang itu.
- **Fitur ini baru diuji dengan data contoh.** Untuk bulan pertama, cocokkan hasilnya dengan hitungan lama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Komisi seorang sales kosong | Sebabnya tertulis di pita | Klik **Lengkapi** di barisnya, lalu **Hitung Ulang** |
| **Tidak Berkomisi** terlanjur diklik | Salah baris | Cabut namanya di **Kebijakan SDM ▸ Komisi ▸ Penjual Tanpa Komisi** |
| Tidak bisa dikirim karena dasarnya masih perkiraan | Komisi dari margin, sedangkan modal barangnya belum pasti | Manajer Keuangan mengklik **Pastikan** di tab **Rincian** |
| "Selesaikan dulu Komisi ..." | Bulan sebelumnya belum dikunci | Selesaikan bulan yang disebut di pesannya |
| Direksi tidak punya menu Komisi | Bawaannya tertutup | Untuk totalnya saja, isi **Peran yang Membaca Total Komisi** di Kebijakan SDM. Bila ikut memutuskan, tambahkan namanya sebagai penyetuju |

## 7. Checklist Selesai dengan Benar

- [ ] Pita faktur tanpa skema sudah diperiksa.
- [ ] Setiap penyesuaian punya keterangan yang bisa dijelaskan kepada salesnya.
- [ ] Periodenya berstatus **Terkunci** sebelum pay run bulan berikutnya dibuat.
