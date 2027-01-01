---
id: HRG-L2-03
title: "Kasbon karyawan dicicil lewat potongan gaji"
summary: "Karyawan mengajukan sendiri, Keuangan membayar, dan cicilannya masuk ke slip gaji tanpa dicatat ulang."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm_payroll]
menu_paths:
  - "Kepegawaian Saya"
  - "Payroll ▸ Slip Gaji ▸ Kasbon"
deep_links:
  - label: "Buka kasbon"
    url: "/odoo/action-clickerp_hcm_payroll.action_advance"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
tags: [kasbon, cicilan, potongan gaji]
required_permissions: [clickerp_payroll.group_payroll_user, account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Kasbon di Payroll ▸ Slip Gaji ▸ Kasbon."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Ajukan", "Setujui", "Tolak", "Bayarkan", "Potong Semua Sisanya", "Catat Pelunasan"]
evidence_files:
  - addons/clickerp_hcm_payroll/models/advance.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan yang meminjam |
| **Dibantu oleh** | Penyetuju kasbon, Keuangan, dan petugas gaji |
| **Dipakai saat** | Karyawan membutuhkan uang sebelum hari gajian |
| **Yang harus sudah ada** | Kasbon menyala di Kebijakan SDM |
| **Hasil akhir** | Uang diterima, dan cicilannya terpotong sampai lunas |

## 2. Skenario Lapangan

Kasbon dicatat di buku. Tiga bulan kemudian karyawannya bertanya sisa utangnya, dan tidak ada yang yakin angkanya.

Yang lain sudah keluar kerja, dan kasbonnya baru ketahuan setelah gaji terakhirnya dibayar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu klik **Ajukan Kasbon** di kartu **Kasbon dan Penggantian Biaya**.
2. Isi jumlah dan lama cicilan, lalu lihat **Cicilan per Bulan** berubah sendiri.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan** mengklik **Ajukan Kasbon**, mengisi jumlah, keperluan, dan lama cicilan, lalu mengklik **Ajukan**.
2. **Penyetuju** membuka kasbonnya dari pemberitahuan. Pita kuning menyebut bila kontraknya habis sebelum lunas atau jatahnya terlampaui.
3. Klik **Setujui**. Ingin memberi lebih sedikit? Ganti **Jumlah** atau lama cicilannya, lalu klik **Setujui dengan Perubahan**. Untuk menolak, isi **Alasan Ditolak**, lalu klik **Tolak**.
4. **Keuangan** mengklik **Bayarkan**, memeriksa pembayarannya, lalu mengklik **Konfirmasi**.
5. **Petugas gaji** cukup menghitung pay run. Cicilannya sudah ada di slip.

> **Estafet ke Penggajian:** cicilan baru dibuat setelah pembayarannya dikonfirmasi, jadi tidak ada potongan untuk uang yang belum diterima.

## 5. Aturan & Guardrail di Balik Layar

- **Pengaju tidak bisa menyetujui kasbonnya sendiri.**
- **Kasbon pertama** menanyakan kas dan akun piutangnya kepada Manajer Keuangan. Pilihannya disimpan untuk seterusnya.
- **Kasbon berstatus Lunas sendiri** setelah cicilan terakhirnya terpotong.
- **Batas jumlah dan lama cicilan** diatur di **Kebijakan SDM**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol Bayarkan meminta Manajer Keuangan | Kas dan akun kasbon belum pernah dipilih | Manajer Keuangan membuka kasbon itu dan mengklik **Bayarkan** sekali |
| Karyawan melunasi dengan uang tunai | Tidak menunggu potongan gaji | Keuangan mengklik **Catat Pelunasan** |
| Karyawan akan keluar | Sisanya masih beberapa bulan | Petugas gaji mengklik **Potong Semua Sisanya** sebelum gaji terakhir dihitung |

## 7. Checklist Selesai dengan Benar

- [ ] Status kasbonnya **Berjalan**.
- [ ] Jumlah semua cicilan sama dengan uang yang dibayarkan.
- [ ] Slip gaji bulan pertama memuat potongannya.
