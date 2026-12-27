---
id: ADS-L2-03
title: "Kirim teknisi ke lokasi pelanggan dari tiket keluhan"
summary: "Buat tugas lapangan dari tiketnya, tunjuk teknisi dan jadwalnya, lalu tutup tiket setelah ada bukti tanda tangan pelanggan."
primary_role: admin-sales-cs
related_roles: [teknisi-qc, sales-b2b]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_field_service, clickerp_helpdesk]
menu_paths:
  - "Helpdesk ▸ Tiket ▸ Tiket Saya"
  - "Layanan Lapangan ▸ Tugas"
deep_links:
  - label: "Buka Tiket Saya"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_mine"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
  - label: "Buka Tugas Lapangan"
    url: "/odoo/action-clickerp_field_service.action_fsm_task"
    required_permissions: [project.group_project_user]
tags: [teknisi, kunjungan, tiket, keluhan, tanda tangan, lembar kerja, layanan lapangan]
required_permissions: [clickerp_helpdesk.group_helpdesk_user, project.group_project_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Tiket mana pun yang sedang dikerjakan dan belum punya tugas lapangan. Buka saja, tidak perlu membuat tugasnya."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Buat Tugas Lapangan", "Kirim Laporan Kerja", "Tutup Tiket", "Mulai Timer", "Tandai Selesai"]
evidence_files:
  - addons/clickerp_field_service/models/ticket.py
  - addons/clickerp_field_service/models/worksheet.py
  - addons/clickerp_field_service/models/task.py
  - addons/clickerp_helpdesk/models/ticket.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Agen Layanan Pelanggan |
| **Dibantu oleh** | Teknisi yang berangkat dan Sales yang memegang pelanggannya |
| **Dipakai saat** | Keluhan tidak bisa diselesaikan lewat telepon atau chat |
| **Yang harus sudah ada** | Tiket dengan nama pelanggan yang benar |
| **Hasil akhir** | Pekerjaan selesai, ditandatangani pelanggan, dan tiketnya ditutup |

## 2. Skenario Lapangan

Pelanggan mengeluh alat ukurnya menampilkan angka yang loncat-loncat. Teknisi berangkat hanya dengan pesan "tolong cek alat di pabrik A".

Sampai di sana ia tidak tahu alat yang mana, dan kabel penggantinya tertinggal. Pelanggan harus menunggu kunjungan kedua.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu tiket di **Helpdesk ▸ Tiket ▸ Tiket Saya**. Lihat letak tombol **Buat Tugas Lapangan**.
2. Buka **Layanan Lapangan ▸ Tugas**, lalu pilih satu tugas yang sudah selesai.
3. Di tab **Layanan Lapangan**, lihat lembar kerja, material, dan tanda tangan pelanggannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka tiketnya. Lengkapi deskripsinya: nama alat, nomor seri, gejala, dan apa yang sudah dicoba.
2. Klik **Buat Tugas Lapangan**. Jendela kecil terbuka.
3. Pilih **Teknisi** yang berangkat dan isi **Jadwal Mulai**. Teknisi yang terakhir menangani pelanggan itu sudah terpilih; ganti bila perlu. Lalu klik **Buat Tugas**.
4. Tugasnya terbuka dengan nomor tiket di judulnya. Periksa **Alamat** di tab **Layanan Lapangan**.
5. Teknisi mengklik **Mulai Timer** saat mulai bekerja, lalu mengisi barang yang terpakai dan **Lembar Kerja**. Pilihan dan ya/tidak tinggal diketuk.
6. Teknisi meminta tanda tangan pelanggan di layar dan mengisi nama penandatangannya.
7. Teknisi mengklik **Tandai Selesai**. Anda mendapat aktivitas, dan laporan PDF-nya terlampir di tiket.
8. Anda membuka tiketnya, mengklik **Kirim Laporan Kerja**, memeriksa isi emailnya, lalu mengirim. Setelah itu klik **Tutup Tiket**.

> **Estafet ke Teknisi:** ia mendapat satu aktivitas pada tanggal kunjungannya, dan tugasnya ada di **Layanan Lapangan ▸ Tugas**. Tombol **Navigasi** membuka peta ke alamat pelanggan.

> **Estafet kembali ke Agen Layanan:** setelah tugasnya selesai, baca saran untuk pelanggan di lembar kerja. Bila ada biaya, teruskan ke Sales.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak bisa ditandai selesai tanpa tanda tangan pelanggan**, dan isian wajib di lembar kerja harus lengkap.
- **Laporan kerja dan tiket diselesaikan oleh orang, bukan otomatis.** Itu memberi kesempatan memastikan pelanggannya puas.
- **Isian lembar kerja diperiksa jenisnya.** Angka harus angka, dan pilihan hanya yang tersedia.
- **Lembar kerja terkunci setelah tugasnya selesai,** supaya sama dengan yang ditandatangani pelanggan.
- **Tiket dan tugasnya tetap terhubung.** Dari tugasnya, tiket asalnya bisa dibuka lagi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Teknisi tidak melihat tugasnya | **Teknisi** dikosongkan saat tugasnya dibuat | Isi **Petugas** di tugasnya |
| **Tandai Selesai** ditolak | Tanda tangan atau lembar kerja belum lengkap | Lengkapi yang disebut di pesannya |
| Lembar kerja tidak bisa diubah | Tugasnya sudah ditandai selesai | Buka lagi tugasnya, perbaiki, lalu selesaikan lagi. Laporan di tiket ikut diperbarui |
| Pelanggan tidak ada di tempat | Jadwal tidak dikonfirmasi | Telepon sehari sebelumnya, lalu ubah jadwalnya di tugas yang sama |
| Alatnya harus dibawa pulang | Tidak bisa diperbaiki di lokasi | Tulis di lembar kerja, lalu klik **Minta Perbaikan** di tiketnya |
| Tiket tidak bisa dibuka | Akun Anda bukan Agen Layanan Pelanggan | Minta agen layanan membuat tugasnya |

## 7. Checklist Selesai dengan Benar

- [ ] Nama alat, nomor seri, dan gejalanya ada di deskripsi.
- [ ] **Petugas** dan jadwalnya sudah terisi sebelum hari kunjungan.
- [ ] Tugasnya selesai dan ditandatangani pelanggan.
- [ ] Laporan kerjanya sudah dikirim ke pelanggan, dan tiketnya ditutup.
