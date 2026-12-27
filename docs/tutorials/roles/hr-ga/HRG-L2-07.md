---
id: HRG-L2-07
title: "Slip gaji sampai ke setiap karyawan tanpa dikirim satu per satu"
summary: "Karyawan membuka slipnya sendiri, dan yang perlu lewat email dikirim sekaligus dari pay run."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm, clickerp_payroll, clickerp_payroll_policy]
menu_paths:
  - "Kepegawaian Saya"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
deep_links:
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
  - label: "Buka Pay Run"
    url: "/odoo/action-clickerp_payroll.action_payslip_run"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [slip gaji, kepegawaian saya, email slip]
required_permissions: [clickerp_payroll.group_payroll_user, base.group_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Kartu Slip Gaji di Kepegawaian Saya."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 3
automation_potential: none
friction_refs: []
key_buttons: ["Kirim Slip lewat Email", "Validasi"]
evidence_files:
  - addons/clickerp_payroll_policy/models/payslip_email.py
  - addons/clickerp_payroll/security/ir.access.csv
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Setiap karyawan untuk slipnya sendiri |
| **Dipakai saat** | Setelah pay run disahkan |
| **Yang harus sudah ada** | Setiap karyawan punya akun |
| **Hasil akhir** | Semua karyawan memegang slipnya, dan tidak ada slip yang salah kirim |

## 2. Skenario Lapangan

Setiap akhir bulan HR mencetak 24 slip, mengganti nama berkasnya, lalu mengirimnya satu per satu. Sekali waktu slip seseorang terkirim ke rekan kerjanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu cari kartu **Slip Gaji**.
2. Klik salah satu periodenya dan lihat rinciannya.
3. Klik **Semua Slip** untuk melihat bulan-bulan sebelumnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Staf HR** memastikan pay run bulan itu sudah **Divalidasi**. Sejak saat itu slipnya bisa dibuka pemiliknya.

> **Estafet ke karyawan:** umumkan sekali bahwa slip bulan ini ada di **Kepegawaian Saya**.

2. **Karyawan** membuka **Kepegawaian Saya** dan mengklik periodenya di kartu **Slip Gaji**. Slipnya bisa dicetak sendiri.
3. **Staf HR** mengklik **Kirim Slip lewat Email** di pay run bila ada yang membutuhkan berkasnya. Pesan yang muncul menyebut siapa yang belum bisa dikirimi, beserta sebabnya.

## 5. Aturan & Guardrail di Balik Layar

- **Karyawan hanya melihat slipnya sendiri**, dan hanya yang sudah disahkan. Slip draf tidak tampil.
- **Berkas di email terkunci sandi.** Bawaannya tanggal lahir penerima, delapan angka tanpa spasi. Petunjuknya ada di emailnya.
- **Isi email tidak menyebut jumlah gaji.**
- **Kabar “Slip gaji sudah tersedia”** sampai ke pemiliknya di ClickERP bila aturan pengingatnya menyala.
- **Slip lama tetap bisa dibuka**, jadi karyawan tidak perlu meminta salinan ke HR.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “…tanggal lahirnya belum diisi” | Sandi berkasnya tidak bisa dibuat | Isi tanggal lahirnya di data karyawan, lalu kirim lagi |
| Slip bulan ini belum tampil | Pay run-nya masih draf | Tunggu sampai disahkan |
| Karyawan tidak punya akun | Belum pernah diundang | Kirim lewat email dari pay run, atau undang akunnya dari data karyawan |

## 7. Checklist Selesai dengan Benar

- [ ] Pay run bulan itu sudah **Divalidasi**.
- [ ] Setiap karyawan bisa membuka slipnya sendiri.
- [ ] Nama yang disebut belum bisa dikirimi sudah ditindaklanjuti.
