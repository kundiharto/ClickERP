---
id: QCK-L4-02
title: "Ingatkan pelanggan sebelum kalibrasi tahunan alatnya jatuh tempo"
summary: "Buat satu tugas kalibrasi ulang untuk setiap unit, supaya pelanggan dihubungi sebelum jatuh tempo."
primary_role: teknisi-qc
related_roles: [admin-sales-cs, sales-b2b]
department: "Teknik & Layanan"
level: L4
category: control_strategy
modules: [clickerp_field_service, project]
menu_paths:
  - "Layanan Lapangan ▸ Tugas"
  - "Layanan Lapangan ▸ Konfigurasi ▸ Proyek"
deep_links:
  - label: "Buka Tugas"
    url: "/odoo/action-clickerp_field_service.action_fsm_task"
    required_permissions: [project.group_project_user]
  - label: "Buka Proyek"
    url: "/odoo/action-clickerp_field_service.action_fsm_project"
    required_permissions: [project.group_project_manager]
tags: [kalibrasi ulang, jatuh tempo, pengingat, pelanggan]
required_permissions: [project.group_project_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Belum ada daftar unit pelanggan di data latihan. Buat satu tugas untuk mencobanya."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: full_with_permission
friction_refs: [FRIC-KAL-01]
key_buttons: []
evidence_files:
  - addons/clickerp_field_service/models/task.py
  - addons/clickerp_field_service/views/task_views.xml
  - addons/clickerp_project/models/my_work.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Teknisi | Membuat tugas kalibrasi ulang untuk setiap unit |
| Manajer Layanan | Menyiapkan proyeknya dan memeriksa daftar bulan depan |
| Admin Penjualan | Menghubungi pelanggan sebelum jatuh tempo |
| Sales | Membuat penawaran kalibrasinya |

**Dipakai saat** alat selesai dikalibrasi atau dikirim, dan pelanggan perlu dihubungi lagi tahun depan. **Hasil akhirnya** setiap unit punya tanggal kalibrasi ulang dan petugas yang mengingatnya.

> Belum ada daftar alat milik pelanggan yang terisi sendiri dari pengiriman. Panduan ini memakai satu tugas Layanan Lapangan untuk satu unit, dan pelanggan tetap dihubungi oleh orang.

## 2. Skenario Lapangan

Sebuah rumah sakit membeli empat alat ukur tahun lalu. Kalibrasi tahunannya jatuh bulan ini, tetapi tidak ada yang menghubungi. Mereka akhirnya memakai jasa lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Layanan Lapangan ▸ Tugas** dan buat tugas "Kalibrasi ulang" untuk satu pelanggan.
2. Isi **Batas waktu** besok dan petugasnya Anda sendiri.
3. Buka **Pekerjaan Saya**. Tugasnya muncul di kelompok tujuh hari ke depan.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer Layanan:** buat satu proyek "Kalibrasi Ulang Pelanggan" di **Layanan Lapangan ▸ Konfigurasi ▸ Proyek**. Cukup sekali.
2. **Teknisi:** setiap selesai mengalibrasi satu unit, buat satu tugas baru di proyek itu. Tulis alat dan nomor serinya di judul, lalu pilih pelanggannya.
3. **Teknisi:** isi **Batas waktu** satu bulan sebelum tanggal jatuh temponya, supaya masih ada waktu menghubungi pelanggan. Tulis tanggal jatuh tempo yang sebenarnya di judul.
4. **Teknisi:** isi **Petugas** dengan orang yang akan menghubungi pelanggan. Ia harus punya akses Layanan Lapangan.
5. **Manajer Layanan:** setiap awal bulan, buka **Layanan Lapangan ▸ Tugas** dalam tampilan kalender. Periksa jumlah yang jatuh tempo bulan ini dan bulan depan.

> **Estafet ke Admin Penjualan:** serahkan daftar pelanggan bulan depan, lengkap dengan alat dan nomor serinya.

6. **Admin Penjualan:** hubungi pelanggan. Gabungkan semua alat milik pelanggan yang sama dalam satu pesan.
7. **Sales:** buat penawarannya bila pelanggan setuju. Untuk pelanggan rutin, tawarkan [kontrak kalibrasi tahunan](/help/SLP-L2-02).
8. **Teknisi:** setelah dikalibrasi, tandai tugasnya selesai dan ulangi dari langkah 2.

**Untuk unit yang sudah terlanjur terjual,** susun daftarnya di Excel dari catatan pengiriman, lalu impor ke **Tugas**. Kolomnya: judul, project, pelanggan, batas waktu, dan petugas.

## 5. Aturan & Guardrail di Balik Layar

- **Tugas muncul di Pekerjaan Saya milik petugasnya,** dan pindah ke kelompok terdekat saat tanggalnya mendekat.
- **Tidak ada pesan otomatis ke pelanggan.** Sistem hanya mengingatkan petugasnya.
- **Satu unit satu tugas.** Kalau beberapa unit digabung, tanggal salah satunya pasti terlewat.
- **Nomor seri diketik, tidak diambil dari stok.** Cocokkan dengan label di alatnya.
- **Selesainya satu tugas tidak membuat tugas tahun berikutnya.** Karena itu langkah 2 selalu diulang.
- **Kampanye otomatis kurang cocok untuk ini.** Kampanye mengikuti kontak, sehingga pelanggan dengan beberapa alat hanya dihitung sekali.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Petugas pindah atau keluar | Tugasnya masih atas nama orang lama | Manajer Layanan mengganti **Petugas** untuk semua tugas yang terbuka |
| Pelanggan dihubungi dua kali | Setiap alat dikabarkan sendiri-sendiri | Kelompokkan daftar menurut pelanggan sebelum menghubungi |
| Daftar terlalu panjang | Unit yang sudah tidak dipakai masih tercatat | Tanyakan ke pelanggan, lalu batalkan tugasnya |
| Impor gagal pada beberapa baris | Nama pelanggan berbeda dengan di Kontak | Samakan namanya, lalu impor baris itu saja |
| Nomor seri tidak diketahui | Tidak dicatat saat pengiriman | Minta foto label dari pelanggan saat dihubungi |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap unit yang selesai dikalibrasi punya tugas untuk tahun berikutnya.
- [ ] Setiap tugas punya petugas dan batas waktu.
- [ ] Daftar bulan depan sudah diserahkan sebelum bulan ini habis.
