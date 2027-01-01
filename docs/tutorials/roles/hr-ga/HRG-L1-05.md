---
id: HRG-L1-05
title: "Jam absen yang salah dibetulkan tanpa menghapus catatannya"
summary: "Karyawan mengajukan jam yang benar, atasannya memutuskan, dan jam sebelumnya tetap tersimpan."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L1
category: daily_ops
modules: [clickerp_hcm, clickerp_hcm_time, hr_attendance]
menu_paths:
  - "Kepegawaian Saya"
  - "Absensi ▸ Koreksi Absensi"
  - "Absensi ▸ Manajemen ▸ Masalah Absensi"
deep_links:
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
  - label: "Buka koreksi absensi"
    url: "/odoo/action-clickerp_hcm_time.action_correction"
    required_permissions: [base.group_user, hr_attendance.group_hr_attendance_officer, hr_attendance.group_hr_attendance_own]
tags: [absensi, lupa absen, koreksi, terlambat, mesin absen]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Kartu Absensi di halaman Kepegawaian Saya."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Ajukan", "Setujui", "Tolak"]
evidence_files:
  - addons/clickerp_hcm_time/models/correction.py
  - addons/clickerp_hcm_time/models/issue.py
  - addons/clickerp_hcm_time/models/my_space.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan yang jam absennya salah |
| **Dibantu oleh** | Atasannya, untuk memutuskan |
| **Dipakai saat** | Lupa absen, mesin mati, atau jamnya tercatat keliru |
| **Yang harus sudah ada** | Akun karyawan dan atasan di data karyawannya |
| **Hasil akhir** | Absensi mengikuti jam yang disetujui, dan jam lamanya tetap bisa dilihat |

## 2. Skenario Lapangan

Mesin absen mati pagi itu. Karyawan datang pukul 08.00, tetapi tercatat pukul 08.05, sehingga terhitung terlambat.

Ia mengirim pesan ke bagian SDM. Pesannya tenggelam, dan potongannya baru ketahuan saat slip gaji keluar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**. Lihat kartu **Absensi**.
2. Klik **Koreksi Absen**, lalu pilih tanggalnya. **Tercatat Sekarang** langsung terisi dari absensi.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan** membuka **Kepegawaian Saya**, lalu mengklik **Koreksi Absen**.
2. Pilih tanggalnya. Betulkan jam masuk atau keluarnya, lalu tulis alasannya.
3. Klik **Ajukan**.
4. **Atasan** membuka **Kepegawaian Saya**. Pengajuannya ada di kartu **Menunggu Keputusan Saya**.
5. Bandingkan dengan jam yang tercatat, lalu klik **Setujui**. Jamnya sedikit keliru? Betulkan di layar itu, lalu klik **Setujui dengan Perubahan**. Untuk menolak, isi **Alasan Ditolak** lebih dulu, lalu klik **Tolak**.

> **Estafet ke Penggajian:** begitu disetujui, jam di Absensi langsung berubah. Penggajian menghitung dari jam itu.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak ada yang menyetujui pengajuannya sendiri**, termasuk atasan dan Manajer SDM.
- **Jam sebelumnya tidak dihapus.** Koreksi yang sudah disetujui tetap memuat jam lamanya.
- **Ada batas harinya.** Batas mengajukan koreksi diatur di **Kebijakan SDM**, tab **Absensi**.
- **Bagian SDM melihat yang janggal lebih dulu.** **Absensi ▸ Manajemen ▸ Masalah Absensi** memuat hari yang hanya punya satu kali absen dan masalah lainnya, lengkap dengan tombol **Perbaiki**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Atasannya sedang cuti | Keputusannya tertahan | Pengganti yang dipilih saat cuti bisa memutuskan |
| Tanggalnya ditolak | Sudah lewat batas hari koreksi | Minta bagian SDM membuatkan koreksinya |
| Salah mengetik setelah diajukan | Pengajuannya masih menunggu | Klik **Tarik ke Draf**, betulkan, lalu ajukan lagi |
| Slip gajinya sudah disahkan | Slip tidak ikut berubah | Beri tahu bagian Penggajian supaya dikoreksi di slip berikutnya |

## 7. Checklist Selesai dengan Benar

- [ ] Status koreksinya **Disetujui**.
- [ ] Jam di Absensi sama dengan jam yang diajukan.
- [ ] Tidak ada koreksi yang menunggu sampai hari penggajian.
