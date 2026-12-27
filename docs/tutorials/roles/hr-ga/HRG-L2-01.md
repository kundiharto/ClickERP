---
id: HRG-L2-01
title: "THR menjelang hari raya untuk semua karyawan"
summary: "Periksa usulan THR menurut masa kerja, buat untuk semua orang sekaligus, dan bayar sebelum batas waktunya."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L2
category: variation
modules: [clickerp_payroll, clickerp_payroll_id, clickerp_payroll_policy]
menu_paths:
  - "Payroll ▸ Slip Gaji ▸ Siapkan THR"
  - "Payroll ▸ Slip Gaji ▸ Penyesuaian Slip Gaji"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
  - "Payroll ▸ Konfigurasi ▸ Aturan THR"
deep_links:
  - label: "Buka Siapkan THR"
    url: "/odoo/action-clickerp_payroll_policy.action_thr_wizard"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Penyesuaian Slip Gaji"
    url: "/odoo/action-clickerp_payroll.action_attachment"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Pay Run"
    url: "/odoo/action-clickerp_payroll.action_payslip_run"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [THR, hari raya, masa kerja, tunjangan]
required_permissions: [clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar karyawan dengan tanggal bergabung yang berbeda-beda."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-THR-01, FRIC-PAY-13]
key_buttons: ["Hitung Ulang Slip", "Minta Persetujuan", "Validasi"]
evidence_files:
  - addons/clickerp_payroll/models/salary_attachment.py
  - addons/clickerp_payroll_policy/models/thr.py
  - addons/clickerp_payroll_policy/wizard/thr_wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Direksi dan Keuangan |
| **Dipakai saat** | Sebulan sebelum hari raya |
| **Yang harus sudah ada** | Tanggal mulai kontrak dan gaji setiap karyawan sudah benar |
| **Hasil akhir** | THR tampil sebagai baris tersendiri di slip, lengkap dengan pajaknya |

## 2. Skenario Lapangan

Hari raya tinggal lima minggu. Ada karyawan yang sudah tujuh tahun bekerja, ada yang baru lima bulan. Kalau semua diberi satu bulan gaji, sebagian kelebihan. Kalau salah hitung, sebagian kekurangan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Payroll ▸ Slip Gaji ▸ Siapkan THR**, lalu isi **Tanggal Hari Raya**.
2. Bandingkan dua karyawan yang masa kerjanya berbeda. Yang lima bulan mendapat 5/12 dari **Upah Sebulan**.
3. Ganti tanggalnya dan lihat usulannya ikut berubah.

Klik **Batal** bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Payroll ▸ Slip Gaji ▸ Siapkan THR**. Periksa **Tanggal Hari Raya** dan **Ikut Slip Gaji Mulai**.
2. Baca kolom **Keadaan** dan **Catatan**. Yang **Perlu diperiksa** baru saja keluar atau datanya belum lengkap; centang bila memang berhak.
3. Ubah jumlah yang perlu disesuaikan, lalu klik **Buat THR**.
4. Di pay run bulan itu, klik **Hitung Ulang Slip**. Periksa baris THR dan PPh di beberapa slip.
5. Klik **Minta Persetujuan**.

> **Estafet ke Direksi:** sebutkan total THR secara terpisah dari total gaji.

**Direksi**

6. Klik **Setujui**.

**Manajer SDM**

7. Klik **Validasi**.

> **Estafet ke Keuangan:** THR wajib diterima karyawan paling lambat tujuh hari sebelum hari raya.

## 5. Aturan & Guardrail di Balik Layar

- **Usulannya mengikuti Aturan THR.** Bawaannya: masa kerja 12 bulan atau lebih mendapat satu bulan upah, 1 sampai 11 bulan mendapat jumlah bulan dibagi 12. Upahnya gaji pokok ditambah tunjangan tetap.
- **Aturannya bisa diubah Manajer SDM** di **Payroll ▸ Konfigurasi ▸ Aturan THR**: masa kerja, tunjangan yang ikut, kelipatan, pembulatan, dan batas bayar.
- **THR tidak bisa dobel.** Yang sudah punya, termasuk yang diketik manual, ditandai **Sudah punya** dan dilewati.
- **Ada pengingat tujuh hari kerja sebelum batas bayar**, selama tanggal hari rayanya diketahui dan masih ada yang belum dibuatkan.
- **THR menjadi baris tersendiri di slip**, tidak tercampur dengan gaji pokok.
- **PPh 21 bulan itu ikut naik** karena penghasilannya lebih besar. BPJS tidak berubah, sebab dihitung dari gaji pokok dan tunjangan tetap.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Karyawan lama tertulis **Belum berhak** | Tanggal mulai kontraknya salah atau terlalu baru | Betulkan tanggalnya di data karyawan, lalu buka **Siapkan THR** lagi |
| THR tidak muncul di slip | Slipnya belum dihitung ulang, atau **Ikut Slip Gaji Mulai** sesudah periode pay run | Klik **Hitung Ulang Slip**. Bila tanggalnya salah, betulkan **Tanggal Mulai** di **Penyesuaian Slip Gaji** |
| Salah jumlah, dan slipnya masih draf | Salah ketik saat memeriksa usulan | Hapus THR-nya di **Penyesuaian Slip Gaji**, lalu buat lagi lewat **Siapkan THR** |
| Peringatan bahwa akhir bulan lewat dari batas bayar | Hari raya jatuh di awal atau pertengahan bulan | Pilih bulan sebelumnya di **Ikut Slip Gaji Mulai**, atau bayar slip itu lebih awal |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada lagi yang **Berhak** atau **Perlu diperiksa** tanpa keputusan.
- [ ] Jumlah semua THR di slip sama dengan **Jumlah THR** di jendela Siapkan THR.
- [ ] Uangnya diterima paling lambat tujuh hari sebelum hari raya.
