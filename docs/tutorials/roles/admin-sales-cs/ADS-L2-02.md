---
id: ADS-L2-02
title: "Atur janji demo alat atau kunjungan ke ruang pamer"
summary: "Catat janji demo dengan petugas dan jam yang benar, pastikan jadwalnya kosong, lalu konfirmasi supaya semua orang mendapat pengingat."
primary_role: admin-sales-cs
related_roles: [sales-b2b, teknisi-qc]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_appointment]
menu_paths:
  - "Janji Temu ▸ Pemesanan"
  - "Janji Temu ▸ Janji Temu"
deep_links:
  - label: "Buka Pemesanan"
    url: "/odoo/action-clickerp_appointment.action_booking"
    required_permissions: [clickerp_appointment.group_appointment_user]
  - label: "Buka Jenis Janji Temu"
    url: "/odoo/action-clickerp_appointment.action_type"
    required_permissions: [clickerp_appointment.group_appointment_user]
tags: [janji temu, demo alat, ruang pamer, kunjungan, jadwal, kalender]
required_permissions: [clickerp_appointment.group_appointment_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Janji Temu ▸ Pemesanan, saringan Mendatang. Buat satu janji contoh dengan email Anda sendiri, lalu batalkan."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Tolak", "Batalkan"]
evidence_files:
  - addons/clickerp_appointment/models/appointment.py
  - addons/clickerp_appointment/controllers/main.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Penjualan |
| **Dibantu oleh** | Sales yang mendampingi dan Teknisi yang menyiapkan alat |
| **Dipakai saat** | Calon pelanggan ingin melihat alatnya bekerja sebelum membeli |
| **Yang harus sudah ada** | Jenis janji temunya, misalnya demo di kantor, serta nama dan email tamunya |
| **Hasil akhir** | Janji terkonfirmasi, masuk kalender petugasnya, dan tamunya mendapat email |

## 2. Skenario Lapangan

Dua calon pelanggan datang pukul sepuluh untuk alat yang sama. Yang satu dijanjikan lewat telepon, yang satu lewat chat. Teknisinya hanya satu.

Salah satunya pulang tanpa melihat apa-apa, dan tidak membalas pesan lagi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Janji Temu ▸ Pemesanan**, lalu pakai saringan **Mendatang**.
2. Klik **Baru**, pilih jenis janjinya, dan isi nama Anda sendiri sebagai tamu.
3. Simpan, lalu lihat statusnya: masih **Menunggu Konfirmasi**.
4. Klik **Batalkan** supaya tidak tertinggal.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka Pemesanan dengan saringan **Mendatang**. Periksa apakah petugas dan alatnya sudah dipakai di jam yang diminta.
2. Cara termudah: buka jenis janjinya di **Janji Temu ▸ Janji Temu**, salin tautan di **Share Url**, lalu kirim ke tamu. Tamu memilih sendiri jam yang masih kosong.
3. Bila Anda yang mencatat, klik **Baru**. Isi jenis janji, **Nama Tamu**, **Email**, **Telepon**, **Mulai**, dan **Selesai**.
4. Pilih **Tuan Rumah**, yaitu petugas yang mendampingi. Jangan dikosongkan. Bila jamnya bentrok, layarnya menyebut janji yang sudah ada dan tiga waktu kosong terdekat.
5. Klik **Konfirmasi**. Janjinya masuk kalender, dan tamunya mendapat email.
6. Beri tahu petugasnya alat apa yang harus disiapkan.

> **Estafet ke Sales dan Teknisi:** janjinya tampil di kalender mereka. Tulis nama alat dan kebutuhan tamunya, supaya alatnya sudah menyala sebelum tamu datang.

## 5. Aturan & Guardrail di Balik Layar

- **Lewat tautan, tamu hanya ditawari jam yang petugasnya kosong.** Karena itu tautan lebih aman daripada mencatat manual.
- **Tautannya hanya ada untuk jenis janji yang sudah dipublikasikan** oleh pengelolanya.
- **Pencatatan manual diperiksa dengan aturan yang sama**, termasuk jam kerja, cuti, dan acara di kalender petugasnya. Itu peringatan, bukan larangan: janjinya tetap bisa disimpan.
- **Judul acara pribadi tidak ditampilkan.** Yang terlihat hanya jamnya.
- **Jenis janji dengan Konfirmasi Otomatis** langsung terkonfirmasi begitu tamu memilih jam lewat tautan. Yang lain menunggu Anda klik **Konfirmasi**.
- **Masuk kalender hanya setelah dikonfirmasi**, dan hanya bila **Tuan Rumah** terisi.
- **Pengingat dikirim sendiri** sebelum janjinya, mengikuti pengaturan jenis janji itu.
- **Tolak hanya untuk yang belum dikonfirmasi.** Setelah dikonfirmasi, pakai **Batalkan**. Acaranya ikut hilang dari kalender.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Dua tamu di jam yang sama | Peringatan **Waktunya bentrok** dilewati | Hubungi salah satunya hari itu juga, batalkan, lalu kirim tautannya untuk memilih jam lain |
| Tidak ada di kalender petugas | Belum dikonfirmasi, atau **Tuan Rumah** kosong | Isi petugasnya sebelum klik **Konfirmasi** |
| Tamu tidak menerima email | Alamat emailnya salah atau kosong | Perbaiki, lalu kabari lewat WhatsApp |
| Janji lama masih menunggu | Tidak ada yang memutuskan | Pakai saringan **Lewat Jadwal, Belum Dikonfirmasi**, lalu bereskan satu per satu |
| Tamu ingin pindah jam | Rencananya berubah | **Batalkan** yang lama, lalu buat yang baru |

## 7. Checklist Selesai dengan Benar

- [ ] Statusnya **Dikonfirmasi** dan **Tuan Rumah** terisi.
- [ ] Petugasnya tidak punya janji lain di jam itu.
- [ ] Petugas tahu alat apa yang harus disiapkan.
- [ ] Email dan telepon tamunya benar.
