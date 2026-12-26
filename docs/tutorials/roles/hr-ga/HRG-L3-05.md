---
id: HRG-L3-05
title: "Gaji yang janggal tertahan sebelum sempat dibayar"
summary: "Kejanggalan ditemukan sendiri, dibetulkan di sumbernya, lalu gajinya disetujui orang kedua dan dikunci."
primary_role: hr-ga
related_roles: [finance, manajer-direksi]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_hcm_payroll, clickerp_payroll]
menu_paths:
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
  - "Payroll ▸ Slip Gaji ▸ Kejanggalan"
  - "Payroll ▸ Konfigurasi ▸ Gaji ▸ Pemeriksaan Tarif"
deep_links:
  - label: "Buka pay run"
    url: "/odoo/action-clickerp_payroll.action_payslip_run"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka kejanggalan"
    url: "/odoo/action-clickerp_hcm_payroll.action_finding"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka pemeriksaan tarif"
    url: "/odoo/action-clickerp_hcm_payroll.action_tariff"
    required_permissions: [clickerp_payroll.group_payroll_manager]
tags: [pay run, kejanggalan, persetujuan gaji, tarif]
required_permissions: [clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pay run draf di Payroll ▸ Slip Gaji, dengan Pemeriksaan Gaji menyala di Kebijakan SDM."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Kirim untuk Diperiksa", "Cari Kejanggalan", "Setujui Gaji", "Tarik untuk Diperbaiki"]
evidence_files:
  - addons/clickerp_hcm_payroll/models/payslip.py
  - addons/clickerp_hcm_payroll/models/finding.py
  - addons/clickerp_hcm_payroll/models/regulation.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Petugas penggajian |
| **Dibantu oleh** | Pemeriksa gaji, biasanya Manajer Keuangan |
| **Dipakai saat** | Menutup gaji bulanan |
| **Yang harus sudah ada** | **Gaji Diperiksa Orang Lain Sebelum Dikunci** menyala di Kebijakan SDM |
| **Hasil akhir** | Gaji terkunci bersama aturan yang dipakai, siap dibayar |

## 2. Skenario Lapangan

Rekening seorang karyawan diganti dua hari sebelum gajian, dan tarif iurannya masih tarif lama. Keduanya baru ketahuan setelah uangnya terkirim.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka sebuah pay run yang masih draf.
2. Klik **Cari Kejanggalan**, lalu baca kolom **Yang Ditemukan** dan **Yang Dilakukan**.

Mencari kejanggalan tidak mengubah angka gajinya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di pay run, klik **Kirim untuk Diperiksa**. Bila ada yang menghalangi, daftarnya langsung terbuka, dikelompokkan per masalah.
2. Klik **Buka** di barisnya untuk menuju sumbernya, lalu betulkan di sana.
3. Untuk tarif yang belum diperiksa, **orang yang berhak** mengisi sumber peraturannya, lalu mengklik **Tandai Sudah Diperiksa**.
4. Kembali ke pay run. Klik **Hitung Ulang Slip**, lalu **Kirim untuk Diperiksa**.
5. **Pemeriksa** membuka pay run dari pemberitahuannya, membaca **Menghalangi / Dijelaskan** di kanan atas, lalu mengklik **Setujui Gaji**.

> **Estafet ke Keuangan:** setelah terkunci, pay run siap dibayar dan angkanya tidak berubah lagi.

## 5. Aturan & Guardrail di Balik Layar

- **Penyiap tidak bisa menyetujui gaji yang ia siapkan.**
- **Yang menghalangi harus dibetulkan.** Yang perlu penjelasan boleh diterima, asal alasannya ditulis.
- **Angka gaji tidak pernah diubah sendiri** oleh pemeriksaan ini.
- **Tarif yang diubah** harus diperiksa lagi oleh orang yang berbeda dari pengubahnya.
- **Penguncian** bisa langsung saat disetujui atau oleh orang ketiga. Aturannya di **Kebijakan SDM**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kejanggalan yang sama muncul lagi | Sumbernya belum dibetulkan | Klik **Buka**, betulkan datanya, lalu hitung ulang |
| Tidak ada yang bisa menyetujui | Hanya penyiapnya yang berhak | Tambahkan pemeriksa di Kebijakan SDM |
| Salah ditemukan setelah terkunci | Datanya terlambat masuk | Pakai koreksi slip gaji. Slip yang terkunci tidak dibuka kembali |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada kejanggalan **Menghalangi** yang masih terbuka.
- [ ] Pay run sudah disetujui orang selain penyiapnya.
- [ ] Setiap kejanggalan yang diterima punya penjelasan.
