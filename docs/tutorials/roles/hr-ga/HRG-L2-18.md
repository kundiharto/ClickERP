---
id: HRG-L2-18
title: "Absen bersama lewat satu tablet di pintu masuk"
summary: "Pasang layar kios untuk karyawan yang tidak memakai komputer, dan cegah titip absen."
primary_role: hr-ga
related_roles: [it-markom, gudang]
department: "SDM"
level: L2
category: variation
modules: [hr_attendance, clickerp_hcm_time]
menu_paths:
  - "Absensi ▸ Mode Kios"
  - "Absensi ▸ Konfigurasi ▸ Pengaturan"
  - "Karyawan ▸ Manajemen"
deep_links:
  - label: "Buka Pengaturan Absensi"
    url: "/odoo/action-hr_attendance.action_hr_attendance_settings"
    required_permissions: [hr_attendance.group_hr_attendance_manager]
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
  - label: "Buka Mode Kios"
    url: "/odoo/attendance-kiosk"
    required_permissions: [hr_attendance.group_hr_attendance_user]
tags: [kios, tablet absen, titip absen, pin, kartu absen, lencana]
required_permissions: [hr_attendance.group_hr_attendance_user]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-KIO-01]
key_buttons: []
evidence_files:
  - docs/modul/sdm.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Administrator, yang mengatur kios dan tabletnya |
| **Dipakai saat** | Ada karyawan yang tidak masuk ke aplikasi setiap hari |
| **Yang harus sudah ada** | Satu tablet, tempat pemasangan yang terlihat, dan data karyawan yang lengkap |
| **Hasil akhir** | Jam datang dan pulang tercatat sendiri, atas nama orang yang benar |

## 2. Skenario Lapangan

Buku absen di gudang diisi sekaligus di akhir minggu. Semua orang datang pukul delapan tepat.

Saat ada yang lembur, tidak ada yang bisa membuktikannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka data satu karyawan, tab **Pengaturan**, lalu cari tempat nomor lencana dan PIN. Jangan disimpan.
2. **Jangan membuka Mode Kios dari komputer kerja Anda.** Akun Anda akan keluar, dan Anda harus masuk lagi.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Administrator:** buka **Pengaturan** Absensi, lalu pilih cara mengenalinya: lencana, manual, atau keduanya. Akun SDM tidak bisa membuka halaman ini.
2. **Administrator:** nyalakan PIN. Tanpa PIN, siapa pun bisa memilih nama orang lain dari daftar. Kotak kuning di sana mengingatkannya.
3. **Staf SDM:** buka data tiap karyawan, tab **Pengaturan**, lalu isi nomor lencana atau PIN-nya. Administrator melihat berapa orang yang belum punya PIN di kotak kuning.

> **Estafet ke tiap karyawan:** sampaikan PIN-nya langsung, satu per satu. Jangan dikirim ke grup.

4. **Administrator:** salin alamat kiosnya dari **Pengaturan**, lalu buka di tablet. Alamat itu tidak perlu masuk dengan akun siapa pun.
5. Kunci tabletnya supaya hanya bisa membuka halaman itu, lalu pasang di tempat yang terlihat.
6. Minta setiap orang mencoba sekali. Pastikan namanya muncul dan jamnya benar.
7. Selama seminggu, bandingkan dengan keadaan nyata sebelum buku absennya dihentikan.

## 5. Aturan & Guardrail di Balik Layar

- **Alamat kiosnya sama dengan kunci.** Siapa pun yang memegangnya bisa mengabsenkan orang dari mana saja. Bila bocor, minta Administrator membuat alamat baru di **Pengaturan**.
- **Mode Kios mengeluarkan akun yang membukanya.** Itu disengaja, supaya tablet bersama tidak membuka data Anda.
- **Kios tidak memastikan orangnya.** PIN masih bisa dititipkan. Letakkan di tempat yang terlihat atasan.
- **Jam yang salah tetap lewat Koreksi Absen.** Lihat [jam absen yang salah](/help/HRG-L1-05).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| PIN-nya selalu ditolak | PIN karyawan itu belum diisi | Isi di data karyawan, tab **Pengaturan**, lalu coba lagi |
| Internetnya mati | Kiosnya tidak bisa mencatat | Catat di kertas, lalu SDM memasukkannya lewat koreksi |
| Orang yang sama tercatat datang dua kali | Menekan dua kali | Betulkan lewat **Koreksi Absen**, dan minta orangnya menunggu tulisan selesai muncul |
| Perusahaan memakai mesin sidik jari | Sudah ada alatnya | Tidak perlu kios. [Impor datanya](/help/HRG-L2-08) |

## 7. Checklist Selesai dengan Benar

- [ ] PIN atau lencana wajib dipakai.
- [ ] Semua karyawan yang absen lewat kios sudah mencoba sekali.
- [ ] Alamat kiosnya tidak tersimpan di grup chat.
