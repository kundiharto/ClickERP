---
id: HRG-L2-02
title: "Jam lembur sebulan masuk ke slip gaji"
summary: "Karyawan mengajukan, atasan menyetujui, dan upahnya masuk ke slip tanpa diketik ulang."
primary_role: hr-ga
related_roles: [gudang, produksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_payroll_policy, hr_attendance, clickerp_payroll]
menu_paths:
  - "Absensi ▸ Lembur"
  - "Payroll ▸ Kehadiran ▸ Pengajuan Lembur"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
deep_links:
  - label: "Buka lembur saya"
    url: "/odoo/action-clickerp_payroll_policy.action_overtime_mine"
    required_permissions: [base.group_user, hr_attendance.group_hr_attendance_officer, hr_attendance.group_hr_attendance_own]
  - label: "Buka semua pengajuan lembur"
    url: "/odoo/action-clickerp_payroll_policy.action_overtime_all"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [lembur, absensi, upah lembur, persetujuan atasan]
required_permissions: [clickerp_payroll.group_payroll_user, hr_attendance.group_hr_attendance_own]
visibility: role_restricted
status: verified
sandbox_anchor: "Absensi Desember 2026 yang jam pulangnya melewati jam kerja."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 3
automation_potential: none
friction_refs: []
key_buttons: ["Ajukan", "Setujui", "Tolak", "Kembalikan ke Draf"]
evidence_files:
  - addons/clickerp_payroll_policy/models/overtime.py
  - addons/clickerp_payroll_policy/models/payslip.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan yang lembur |
| **Dibantu oleh** | Atasannya, dan Staf HR |
| **Dipakai saat** | Bekerja melewati jam kerja |
| **Yang harus sudah ada** | Kebijakan Penggajian yang berlaku dan memakai persetujuan lembur |
| **Hasil akhir** | Upah lembur muncul di slip, dengan jam yang bisa ditelusuri |

## 2. Skenario Lapangan

Tiga orang gudang lembur menyiapkan kiriman besar. Di akhir bulan HR menyalin jam pulang mereka ke lembar hitung, mengalikannya sendiri, lalu mengetik hasilnya ke slip. Satu orang terlewat.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Absensi ▸ Lembur**, lalu klik **Baru**.
2. Isi **Mulai Jam** dan **Sampai Jam**. **Lama** terhitung sendiri, dan **Atasan** sudah terisi.
3. Baca kotak di bagian atas. Isinya menyebut apakah lembur ini akan dibayar otomatis.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan** membuka **Kepegawaian Saya**, mengklik **Ajukan Lembur**, mengisi tanggal, jam, dan alasannya, lalu mengklik **Ajukan**.
2. **Atasan** membuka pengajuannya, mencocokkan pekerjaannya, lalu mengklik **Setujui** atau **Tolak**.

> **Estafet ke Penggajian:** tidak ada yang perlu dikirim. Lembur yang disetujui dibaca langsung oleh pay run.

3. **Staf HR** menghitung pay run seperti biasa, lalu mencocokkan baris **Lembur** dengan kolom **Dasar Hitungan**.

## 5. Aturan & Guardrail di Balik Layar

- **Yang dibayar adalah jam yang disetujui dan tercatat di absensi.** Slip menyebut jam nyatanya dan jam upahnya.
- **Lembur sendiri harus disetujui orang lain.** Atasan pun tidak bisa menyetujui lemburnya sendiri.
- **Jam yang sama tidak bisa diajukan dua kali.**
- **Lembur yang disetujui setelah gajinya dihitung** masuk ke slip berikutnya sebagai susulan.
- **Pengali dan pembulatannya** diatur Manajer SDM di **Payroll ▸ Konfigurasi ▸ Kebijakan Penggajian**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “Pengajuan ini dicatat, tetapi belum dibayar otomatis…” | Kebijakan yang berlaku belum memakai persetujuan lembur | Manajer SDM membuka **Kebijakan Penggajian**, mencoba angkanya lewat **Coba Hitung**, lalu mengklik **Berlakukan** |
| “…sudah punya pengajuan lembur pada…” | Jamnya bertabrakan dengan pengajuan lain | Ubah pengajuan yang sudah ada |
| “Lembur ini sudah diputuskan…” saat diubah | Atasan sudah menyetujui atau menolak | Klik **Kembalikan ke Draf**, betulkan, lalu ajukan lagi |
| Jam di slip lebih sedikit daripada pengajuannya | Jam pulang di absensi lebih awal | Betulkan lewat **Koreksi Absen** bila absennya yang salah |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada pengajuan bulan itu yang masih **Menunggu Atasan**.
- [ ] Jam di **Dasar Hitungan** sama dengan jam yang disetujui dan terbukti di absensi.
- [ ] Baris **Lembur** tampil di slip orang yang tepat.
