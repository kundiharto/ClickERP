---
id: HRG-L2-01
title: "THR menjelang hari raya untuk semua karyawan"
summary: "Hitung THR menurut masa kerja, masukkan ke slip lewat Penyesuaian Slip Gaji, dan bayar sebelum batas waktunya."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L2
category: variation
modules: [clickerp_payroll, clickerp_payroll_id]
menu_paths:
  - "Karyawan ▸ Manajemen"
  - "Payroll ▸ Slip Gaji ▸ Penyesuaian Slip Gaji"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
deep_links:
  - label: "Buka Penyesuaian Slip Gaji"
    url: "/odoo/action-clickerp_payroll.action_attachment"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Pay Run"
    url: "/odoo/action-clickerp_payroll.action_payslip_run"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka data karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
tags: [THR, hari raya, masa kerja, tunjangan]
required_permissions: [clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar karyawan dengan tanggal bergabung yang berbeda-beda."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: full_with_permission
friction_refs: [FRIC-THR-01, FRIC-PAY-13]
key_buttons: ["Hitung Ulang Slip", "Minta Persetujuan", "Validasi"]
evidence_files:
  - addons/clickerp_payroll/models/salary_attachment.py
  - addons/clickerp_payroll_id/data/structure.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Direksi dan Keuangan |
| **Dipakai saat** | Sebulan sebelum hari raya |
| **Yang harus sudah ada** | Tanggal bergabung dan gaji setiap karyawan sudah benar |
| **Hasil akhir** | THR tampil sebagai baris tersendiri di slip, lengkap dengan pajaknya |

## 2. Skenario Lapangan

Hari raya tinggal lima minggu. Ada karyawan yang sudah tujuh tahun bekerja, ada yang baru lima bulan. Kalau semua diberi satu bulan gaji, sebagian kelebihan. Kalau salah hitung, sebagian kekurangan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Manajemen**, lalu bandingkan tanggal bergabung dua karyawan.
2. Hitung THR keduanya memakai aturan di langkah 2.
3. Buka **Payroll ▸ Slip Gaji ▸ Penyesuaian Slip Gaji ▸ Baru**, lalu lihat pilihan **Tunjangan Hari Raya (THR)** di **Aturan Gaji**.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Catat tanggal bergabung dan gaji setiap karyawan yang berhak.
2. Hitung jumlahnya. Masa kerja 12 bulan atau lebih: satu bulan upah. Masa kerja 1 sampai 11 bulan: jumlah bulan dibagi 12, dikali satu bulan upah.
3. Buka **Payroll ▸ Slip Gaji ▸ Penyesuaian Slip Gaji** dan pastikan THR tahun ini belum pernah dimasukkan.
4. Klik **Baru**. Isi **Karyawan**, pilih **Tunjangan Hari Raya (THR)** di **Aturan Gaji**, lalu isi **Jumlah** dan **Tanggal Mulai** di dalam bulan pembayarannya. Ulangi untuk setiap orang.
5. Di pay run bulan itu, klik **Hitung Ulang Slip**. Periksa baris THR dan PPh di beberapa slip.
6. Klik **Minta Persetujuan**.

> **Estafet ke Direksi:** sebutkan total THR secara terpisah dari total gaji.

**Direksi**

7. Klik **Setujui**.

**Manajer SDM**

8. Klik **Validasi**.

> **Estafet ke Keuangan:** THR wajib diterima karyawan paling lambat tujuh hari sebelum hari raya.

## 5. Aturan & Guardrail di Balik Layar

- **THR menjadi baris tersendiri di slip**, tidak tercampur dengan gaji pokok.
- **PPh 21 bulan itu ikut naik** karena penghasilannya lebih besar. BPJS tidak berubah, sebab dihitung dari gaji pokok dan tunjangan tetap.
- **Penyesuaian yang bukan berulang hanya dipakai sekali**, jadi tidak terbawa ke bulan berikutnya.
- **Jumlahnya diisi HR.** Peraturan perusahaan boleh memberi lebih besar daripada batas minimum di langkah 2.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| THR-nya sama untuk beberapa orang | Tidak perlu diisi satu per satu | Di daftar **Karyawan**, centang orangnya, lalu pilih **Penyesuaian Slip Gaji** di menu **Tindakan** |
| THR tidak muncul di slip | **Tanggal Mulai** berada di luar periode pay run | Betulkan tanggalnya, lalu klik **Hitung Ulang Slip** |
| Angka THR di slip dua kali lipat | Ada dua penyesuaian THR untuk orang yang sama | Buka salah satunya, klik **Selesai**, lalu klik **Hitung Ulang Slip** |
| Hari raya jatuh sebelum tanggal gajian | THR ikut pay run bulan yang terlambat | Masukkan THR ke pay run bulan sebelumnya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap karyawan yang berhak punya tepat satu penyesuaian THR.
- [ ] Jumlah semua THR di slip sama dengan daftar hitungan.
- [ ] Uangnya diterima paling lambat tujuh hari sebelum hari raya.
