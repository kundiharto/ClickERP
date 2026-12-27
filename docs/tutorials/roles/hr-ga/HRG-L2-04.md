---
id: HRG-L2-04
title: "Naik gaji di tengah bulan"
summary: "Catat gaji baru dengan tanggal berlakunya, dan biarkan slip menghitung dua tarif dalam satu bulan."
primary_role: hr-ga
related_roles: [manajer-direksi, finance]
department: "SDM"
level: L2
category: variation
modules: [hr, clickerp_payroll]
menu_paths:
  - "Karyawan ▸ Manajemen"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
deep_links:
  - label: "Buka data karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
  - label: "Buka Pay Run"
    url: "/odoo/action-clickerp_payroll.action_payslip_run"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [naik gaji, kontrak, prorata, dua tarif]
required_permissions: [hr.group_hr_user, clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Karyawan mana pun yang gajinya belum berubah sejak bergabung."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 5
automation_potential: partial
friction_refs: [FRIC-PAY-11]
key_buttons: ["Hitung Ulang Slip"]
evidence_files:
  - addons/clickerp_payroll/models/payslip.py
  - addons/clickerp_payroll/wizard/payslip_wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Staf HR |
| **Dipakai saat** | Gaji baru berlaku bukan mulai tanggal 1 |
| **Yang harus sudah ada** | Surat keputusan kenaikan gaji yang sudah disetujui |
| **Hasil akhir** | Satu slip dengan dua tarif menurut hari kerjanya |

## 2. Skenario Lapangan

Seorang teknisi naik gaji mulai tanggal 16. Bila angka lama ditimpa, ia menerima gaji baru untuk sebulan penuh. Bila ditunda ke bulan depan, ia kehilangan setengah bulan kenaikannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Manajemen**, lalu pilih satu karyawan.
2. Lihat tanggal di kanan atas. Itu awal berlakunya data yang sedang dibuka.
3. Klik tombol **+** di sampingnya. Kalender untuk tanggal berlaku yang baru terbuka.

Tutup kalendernya tanpa memilih tanggal bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

**Manajer SDM**

1. Buka karyawannya di **Karyawan ▸ Manajemen**.
2. Klik **+** di samping tanggal di kanan atas, lalu pilih tanggal gaji barunya mulai berlaku.
3. Di tab **Penggajian**, ubah **Gaji Dasar**, lalu simpan.

> **Estafet ke Staf HR:** sebutkan nama dan tanggal berlakunya, sebelum pay run bulan itu disahkan.

**Staf HR**

4. Buka pay run bulan itu, lalu klik **Hitung Ulang Slip**.
5. Baca **Dasar Hitungan** di slipnya. Isinya menyebut kedua gaji dan jumlah hari kerja masing-masing. Cocokkan dengan surat keputusannya.

## 5. Aturan & Guardrail di Balik Layar

- **Gaji lama tidak ditimpa.** Setiap tanggal berlaku menyimpan angkanya sendiri, jadi riwayat gajinya utuh.
- **Pembaginya hari kerja, bukan tanggal kalender.** Contoh: Rp 4.800.000 untuk 11 hari kerja, lalu Rp 5.280.000 untuk 10 hari kerja, menjadi Rp 5.028.571.
- **Hanya Manajer SDM yang bisa mengubah gaji.** Staf HR ditolak.
- **Slip yang sudah disahkan tidak berubah sendiri.** Slipnya ditandai dan muncul di **Slip Gaji Perlu Dikoreksi**, lengkap dengan gaji lama, gaji baru, dan selisihnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Seluruh bulan memakai gaji baru, atau banyak slip lama ikut ditandai | Angkanya diubah di data lama, bukan lewat **+** | Kembalikan angka lama, lalu buat tanggal berlaku baru. Tandanya hilang sendiri |
| **Dasar Hitungan** tidak menyebut dua gaji | Slipnya belum dihitung ulang, atau tanggal berlakunya di luar bulan itu | Periksa tanggalnya, lalu klik **Hitung Ulang Slip** |
| Slip bulan itu sudah disahkan | Keputusannya terlambat sampai ke HR | Buka slipnya di **Payroll ▸ Dashboard ▸ Slip Gaji Perlu Dikoreksi**, klik **Perbarui Slip Gaji**, periksa selisihnya, lalu klik **Koreksi** |

## 7. Checklist Selesai dengan Benar

- [ ] Data karyawan memuat dua tanggal berlaku dengan gaji masing-masing.
- [ ] **Dasar Hitungan** menyebut kedua gaji dengan jumlah hari yang benar.
- [ ] Karyawan menerima penjelasan tertulis tentang tanggal berlakunya.
