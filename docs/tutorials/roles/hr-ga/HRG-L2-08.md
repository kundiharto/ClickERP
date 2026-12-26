---
id: HRG-L2-08
title: "Data mesin absen masuk ke Absensi tanpa diketik ulang"
summary: "Berkas dari mesin diperiksa dulu baris per baris, dan yang sudah pernah masuk dilewati."
primary_role: hr-ga
related_roles: [it-markom]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm_time, hr_attendance]
menu_paths:
  - "Absensi ▸ Manajemen ▸ Impor Mesin Absen"
  - "Absensi ▸ Manajemen ▸ Masalah Absensi"
deep_links:
  - label: "Buka impor mesin absen"
    url: "/odoo/action-clickerp_hcm_time.action_import"
    required_permissions: [hr_attendance.group_hr_attendance_user]
tags: [mesin absen, sidik jari, impor, csv, absensi]
required_permissions: [hr_attendance.group_hr_attendance_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Riwayat berkas di Absensi ▸ Manajemen ▸ Impor Mesin Absen."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Masukkan ke Absensi", "Periksa Ulang"]
evidence_files:
  - addons/clickerp_hcm_time/models/attendance_import.py
  - addons/clickerp_hcm_time/models/issue.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM yang memegang Absensi |
| **Dibantu oleh** | IT, bila berkasnya sulit diambil dari mesin |
| **Dipakai saat** | Data mesin absen perlu masuk ke ClickERP |
| **Yang harus sudah ada** | Berkas CSV dari mesin, dan **Nomor Badge** di data karyawan yang sama dengan kode di mesin |
| **Hasil akhir** | Jam masuk dan keluar tercatat sekali, dan yang janggal masuk daftar untuk diperiksa |

## 2. Skenario Lapangan

Setiap akhir bulan bagian SDM menyalin ratusan baris dari mesin absen ke lembar hitungan. Berkas yang sama kadang disalin dua kali, dan karyawan yang hanya menempelkan jari sekali luput dari perhatian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Absensi ▸ Manajemen ▸ Impor Mesin Absen**, lalu klik **Baru**.
2. Unggah berkas kecil berisi dua atau tiga baris. Hasil pemeriksaannya langsung tampil.

Berkasnya belum masuk ke Absensi sebelum **Masukkan ke Absensi** diklik, jadi memeriksa saja aman.

## 4. Langkah Penyelesaian & Titik Estafet

1. Ambil berkas CSV dari mesin. Kolomnya cukup kode karyawan dan waktu.
2. Buka **Absensi ▸ Manajemen ▸ Impor Mesin Absen**, klik **Baru**, lalu unggah berkasnya.
3. Lihat baris merah dan keterangannya. Betulkan kode karyawannya, lalu klik **Periksa Ulang**.
4. Klik **Masukkan ke Absensi**.
5. Buka **Absensi ▸ Manajemen ▸ Masalah Absensi**. Selesaikan hari yang hanya punya satu kali absen lewat **Perbaiki** atau **Biarkan**.

> **Estafet ke Penggajian:** setelah Masalah Absensi kosong untuk bulan itu, jam kerjanya siap dihitung.

## 5. Aturan & Guardrail di Balik Layar

- **Berkas yang sama aman diunggah lagi.** Baris yang sudah ada ditandai **Sudah Ada** dan dilewati.
- **Satu kali absen tidak dikarang jam pulangnya.** Harinya masuk ke Masalah Absensi supaya diputuskan orang.
- **Urutan tanggal perlu cocok.** Tanggal 03/04 bisa berarti 3 April atau 4 Maret; pilih yang sesuai di **Urutan Tanggal**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Semua barisnya merah | Kode di mesin berbeda dari **Nomor Badge** | Samakan isinya di data karyawan, lalu klik **Periksa Ulang** |
| Tanggalnya meleset berbulan-bulan | Urutan tanggalnya terbalik | Ganti **Urutan Tanggal** |
| Yang bermasalah hanya sebagian | Beberapa karyawan belum terdaftar | Klik **Unduh Baris Bermasalah**, betulkan, lalu unggah sebagai berkas baru |

## 7. Checklist Selesai dengan Benar

- [ ] Status berkasnya **Sudah Masuk**.
- [ ] Baris yang bermasalah sudah dibetulkan atau memang bukan karyawan.
- [ ] Masalah Absensi untuk rentang itu sudah diputuskan.
