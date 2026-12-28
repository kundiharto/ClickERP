---
id: HRG-L1-06
title: "Absen, cuti, sakit, dan slip gaji dari Kepegawaian Saya"
summary: "Semua urusan kepegawaian Anda sendiri ada di satu halaman, lengkap dengan status pengajuannya."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L1
category: daily_ops
modules: [clickerp_hcm, clickerp_hcm_time, hr_attendance, hr_holidays]
menu_paths:
  - "Kepegawaian Saya"
deep_links:
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
tags: [absen, cuti, sakit, surat dokter, slip gaji, izin, kerja dari rumah, kasbon, karyawan]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Halaman Kepegawaian Saya milik akun Anda sendiri."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_hcm/models/my_space.py
  - addons/clickerp_hcm/static/src/my_space/my_space.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Semua karyawan |
| **Dibantu oleh** | Atasan, yang memutuskan pengajuannya |
| **Dipakai saat** | Setiap hari untuk absen, dan setiap kali perlu izin |
| **Yang harus sudah ada** | Akun yang sudah terhubung ke data karyawan |
| **Hasil akhir** | Kehadiran dan cuti Anda tercatat, jadi gajinya dihitung dengan benar |

## 2. Skenario Lapangan

Anda demam dan mengabari atasan lewat chat. Atasan membalas "istirahat dulu".

Akhir bulan, hari itu tercatat tidak hadir tanpa keterangan. Suratnya ada, tetapi tidak pernah masuk ke sistem.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu baca kartu **Absensi** dan **Cuti**.
2. Klik **Ajukan Cuti** dan buka daftar jenisnya. Sisa cuti tahunan tertulis di samping namanya. Klik **Buang** untuk keluar.
3. Klik salah satu bulan di kartu **Slip Gaji**.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Masuk kerja:** klik **Absen Masuk** di kartu **Absensi**. Saat pulang, klik **Absen Keluar** di kartu yang sama. Bulatan di bilah atas juga bisa dipakai.
2. **Cuti atau izin:** buka **Kepegawaian Saya**, lalu klik **Ajukan Cuti**. Pilih jenis dan tanggalnya, tulis keterangannya, lalu klik **Simpan**. Untuk setengah hari, pilih **Pagi hari** atau **Sore**.
3. **Sakit:** langkahnya sama, dengan jenis **Sakit**. Klik **Lampirkan File** untuk surat dokternya. Bila belum ada, simpan saja dulu. Pengingatnya muncul di **Pekerjaan Saya**, dan suratnya disusulkan lewat **Lampirkan Berkas**.

> **Estafet ke atasan:** pengajuannya masuk ke daftar yang menunggu keputusannya. Kabari juga lewat chat bila mendadak.

4. **Memantau:** statusnya ada di kartu **Cuti**, dan riwayatnya di **Cuti Saya**. **Akan Disetujui** berarti masih menunggu keputusan.
5. **Lupa absen:** klik **Koreksi Absen**, lalu ikuti [jam absen yang salah](/help/HRG-L1-05).
6. **Slip gaji:** klik bulannya di kartu **Slip Gaji**, atau **Semua Slip** untuk yang lebih lama.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya data Anda yang tampil.** Rekan dan atasan tidak melihat slip gaji Anda dari halaman ini.
- **Berkas yang belum dilampirkan terus diingatkan.** Setelah batas harinya lewat, bagian SDM ikut melihatnya. Pengingatnya tidak menyebut jenis cutinya.
- **Berkas tetap bisa disusulkan setelah cutinya disetujui.**
- **Cuti dihitung setelah disetujui.** Mengajukan saja belum mengurangi jatahnya.
- **Rekening gaji baru dipakai setelah disetujui orang lain.** Itu melindungi Anda bila akun Anda dipakai orang.
- **Jam absen tidak bisa diubah langsung,** kecuali perusahaan mengizinkannya. Jalannya **Koreksi Absen**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Halamannya bilang akun belum terhubung | Data karyawannya belum dikaitkan | Hubungi SDM atau administrator |
| Jenis cutinya tidak ada di daftar | Jatahnya belum diberikan, atau jenisnya disembunyikan SDM | Tanyakan ke SDM |
| Tombol **Absen Masuk** tidak ada | Perusahaan memakai kios atau mesin absen | Absen di kios seperti biasa |
| “Anda sudah tercatat masuk.” | Sudah absen dari kios atau perangkat lain | Tidak perlu diulang. Kartunya langsung diperbarui |
| Sakitnya mendadak dan tidak bisa membuka aplikasi | Baru bisa besok | Kabari atasan hari itu juga, lalu ajukan dengan tanggal yang benar setelah masuk |
| Salah tanggal | Terlanjur diajukan | Buka **Cuti Saya**. Selama masih menunggu, betulkan sendiri; bila sudah disetujui, minta atasan |
| Slip bulan ini belum ada | Gajinya belum disahkan | Tunggu kabar dari SDM |

## 7. Checklist Selesai dengan Benar

- [ ] Kartu **Absensi** menampilkan jam masuk hari ini.
- [ ] Pengajuannya tampil di kartu **Cuti** beserta statusnya.
- [ ] Surat dokter sudah terlampir sebelum gaji dihitung.
