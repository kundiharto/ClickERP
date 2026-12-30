---
id: HRG-L3-06
title: "Komisi penjualan dihitung dari uang yang sudah diterima"
summary: "Komisi bulan lalu tersusun sendiri dari faktur lunas, diperiksa orang kedua, lalu masuk ke slip gaji."
primary_role: hr-ga
related_roles: [finance, sales-b2b]
department: "SDM"
level: L3
category: control_strategy
modules: [clickerp_hcm_commission, clickerp_payroll]
menu_paths:
  - "Payroll ▸ Komisi ▸ Komisi Bulanan"
  - "Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi"
  - "Kepegawaian Saya"
deep_links:
  - label: "Buka komisi bulanan"
    url: "/odoo/action-clickerp_hcm_commission.action_period"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka skema komisi"
    url: "/odoo/action-clickerp_hcm_commission.action_plan"
    required_permissions: [clickerp_payroll.group_payroll_manager]
tags: [komisi, sales, faktur lunas, retur]
required_permissions: [clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Skema di Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi, dan faktur yang sudah lunas."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Kirim untuk Diperiksa", "Hitung Ulang", "Setujui dan Kunci", "Tarik untuk Diperbaiki"]
evidence_files:
  - addons/clickerp_hcm_commission/models/period.py
  - addons/clickerp_hcm_commission/models/plan.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Petugas penggajian |
| **Dibantu oleh** | Manajer Keuangan, untuk memastikan modal dan menyetujui |
| **Dipakai saat** | Setiap awal bulan, sebelum pay run dihitung |
| **Yang harus sudah ada** | Skema komisi untuk karyawan atau jabatannya |
| **Hasil akhir** | Komisi terkunci dan masuk ke slip gaji |

## 2. Skenario Lapangan

Komisi dibayar begitu pesanan masuk. Dua bulan kemudian pelanggannya tidak membayar, dan sebagian barang diretur. Komisinya telanjur dibayar dan tidak ada yang menagih kembali.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Payroll ▸ Komisi ▸ Komisi Bulanan**, lalu buka satu bulan.
2. Di tab **Rincian**, cocokkan satu faktur dengan tanggal lunasnya.

**Hitung Ulang** aman dipakai berlatih selama statusnya masih **Dihitung**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sekali di awal, isi **Skema Komisi**: siapa, dihitung dari apa, dan tarif tiap tingkatnya.
2. Setiap awal bulan, buka **Komisi Bulanan**. Komisi bulan lalu sudah tersusun.
3. Bila ada pita kuning, **Manajer Keuangan** membuka tab **Rincian**, mengisi dasarnya, lalu mengklik **Pastikan**.
4. **Petugas gaji** memeriksa angkanya, lalu mengklik **Kirim untuk Diperiksa**.
5. **Penyetuju** membandingkan **Per Karyawan** dengan **Rincian**, lalu mengklik **Setujui dan Kunci**.

> **Estafet ke Penggajian:** komisi yang terkunci muncul sendiri di slip gaji berikutnya. Karyawannya melihat rinciannya di **Kepegawaian Saya**.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya faktur yang lunas penuh** yang menghasilkan komisi.
- **Retur menarik kembali komisinya** di bulan retur itu terjadi.
- **Kekurangan dibawa ke bulan berikutnya** dan tidak memotong gaji pokok.
- **Penyiap dan penerima komisi** tidak bisa menyetujuinya.
- **Skema yang sudah dipakai** tidak bisa diubah. Tutup masa berlakunya, lalu buat yang baru.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Komisi seorang sales tidak muncul | Belum ada skema atau data karyawannya | Baca pita di atasnya, klik **Lengkapi** di barisnya, lalu klik **Hitung Ulang** |
| Komisi masih tertahan | Modal barangnya masih perkiraan | Minta Manajer Keuangan memastikannya |
| Satu faktur dikerjakan dua orang | Belum ada pembagiannya | Pembagian dari [Kontribusi Penjualan](/help/MGT-L4-13) terisi sendiri setelah disetujui. Bila tidak ada, isi **Pembagian Komisi** sampai 100%, lalu hitung ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Status bulannya **Terkunci**.
- [ ] Tidak ada faktur yang tertinggal di pita **Komisi Bulanan** tanpa alasan.
- [ ] Komisi tampil di slip gaji karyawannya.
