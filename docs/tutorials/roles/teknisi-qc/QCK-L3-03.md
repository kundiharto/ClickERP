---
id: QCK-L3-03
title: "Buat laporan hasil kalibrasi per nomor seri untuk pelanggan"
summary: "Isi hasil ukur satu tugas untuk satu nomor seri, lalu kirim laporan PDF yang isinya terkunci."
primary_role: teknisi-qc
related_roles: [admin-sales-cs, sales-b2b]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [clickerp_field_service]
menu_paths:
  - "Layanan Lapangan ▸ Tugas"
  - "Layanan Lapangan ▸ Konfigurasi ▸ Templat Lembar Kerja"
  - "Layanan Lapangan ▸ Konfigurasi ▸ Proyek"
deep_links:
  - label: "Buka Tugas"
    url: "/odoo/action-clickerp_field_service.action_fsm_task"
    required_permissions: [project.group_project_user]
  - label: "Buka Templat Lembar Kerja"
    url: "/odoo/action-clickerp_field_service.action_wtpl"
    required_permissions: [project.group_project_manager]
  - label: "Buka Proyek"
    url: "/odoo/action-clickerp_field_service.action_fsm_project"
    required_permissions: [project.group_project_manager]
tags: [kalibrasi, laporan, nomor seri, ketidakpastian, titik ukur]
required_permissions: [project.group_project_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Belum ada templat kalibrasi di data latihan. Manajer Layanan membuatnya lebih dulu."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-KAL-02]
key_buttons: []
evidence_files:
  - addons/clickerp_field_service/models/task.py
  - addons/clickerp_field_service/models/worksheet.py
  - addons/clickerp_field_service/views/task_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Layanan | Menyiapkan templat isian dan proyek kalibrasinya |
| Teknisi | Mengisi hasil ukur per nomor seri dan menyelesaikannya |
| Admin Penjualan | Mengirim laporannya ke pelanggan |
| Sales | Menjelaskan jenis dokumen yang diterima pelanggan |

**Dipakai saat** pelanggan meminta hasil kalibrasi untuk setiap unit. **Hasil akhirnya** satu laporan PDF per nomor seri yang isinya tidak bisa diubah lagi.

> Hasilnya berjudul **Laporan Kerja Lapangan**, bukan sertifikat dari laboratorium terakreditasi. Bila auditor pelanggan mensyaratkan sertifikat terakreditasi, kirim alatnya ke laboratorium dan lampirkan sertifikat aslinya.

## 2. Skenario Lapangan

Pelanggan membeli enam termometer dan akan diaudit minggu depan. Auditor meminta nomor seri, titik ukur, koreksi, dan ketidakpastian setiap unit. Yang tersedia hanya satu lembar kerja berisi enam alat, tanpa nama pemeriksanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Sebagai Manajer Layanan, buat templat berisi tiga isian: nomor seri, koreksi, dan ketidakpastian.
2. Buat satu tugas untuk satu nomor seri karangan, lalu isi hasilnya.
3. Coba klik **Tandai Selesai** saat satu isian wajib masih kosong. Perhatikan pesannya.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali saja, oleh Manajer Layanan**

- Buka **Layanan Lapangan ▸ Konfigurasi ▸ Templat Lembar Kerja**. Buat isian: nomor seri, suhu ruang, alat standar yang dipakai, lalu koreksi dan ketidakpastian untuk setiap titik ukur. Centang **Wajib** pada isian yang harus ada.
- Buka **Layanan Lapangan ▸ Konfigurasi ▸ Proyek**. Buat proyek "Kalibrasi" yang memakai templat itu.

**Setiap ada permintaan**

1. **Teknisi:** pastikan alat standarnya masih berlaku di **Mutu ▸ Kontrol ▸ Alat Standar**. Lihat [panduan jadwal alat standar](/help/QCK-L4-01).
2. **Teknisi:** buka **Layanan Lapangan ▸ Tugas**, lalu buat satu tugas untuk satu nomor seri. Tulis nama alat dan nomor serinya di judul, lalu pilih proyek dan pelanggannya.
3. **Teknisi:** isi lembar kerjanya. Isiannya muncul sendiri dari templat.
4. **Teknisi:** minta orang lain membaca ulang angkanya sebelum diselesaikan.
5. **Teknisi:** klik **Tandai Selesai**, lalu cetak **Laporan Kerja Lapangan**.

> **Estafet ke Admin Penjualan:** laporan siap dikirim. Sebutkan jumlah unitnya, supaya jumlah berkasnya bisa dicocokkan.

6. **Admin Penjualan:** cocokkan nomor seri di setiap PDF dengan surat jalan, lalu kirim ke pelanggan.

## 5. Aturan & Guardrail di Balik Layar

- **Tugas dengan isian wajib yang kosong tidak bisa diselesaikan.**
- **Setelah selesai, lembar kerjanya terkunci.** Laporannya selalu sama dengan yang diterima pelanggan.
- **Satu tugas untuk satu nomor seri.** Enam unit berarti enam tugas dan enam PDF. Tugas bisa diduplikat, dan isian hasilnya kembali kosong.
- **Bila tugasnya dibuat dari tiket, laporannya terlampir sendiri di tiket itu.**
- **Nomor seri diketik di lembar kerja.** Isian itu tidak dicocokkan otomatis dengan stok atau surat jalan.
- **Koreksi dan ketidakpastian tidak dihitung oleh sistem.** Angkanya berasal dari perhitungan teknisi.
- **Yang bisa mengerjakan** adalah akun dengan akses Layanan Lapangan. Templatnya hanya bisa diubah Manajer Layanan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menu **Layanan Lapangan** tidak ada | Akun Anda bukan agen layanan | Minta Administrator menambahkan peran Agen Layanan Pelanggan |
| Lembar kerja kosong tanpa isian | Proyeknya tidak memakai templat | Pilih proyek kalibrasi, atau minta Manajer Layanan mengisi templatnya |
| Tugas tidak bisa diselesaikan | Ada isian wajib yang kosong | Isi yang disebut di pesannya. Jangan mengisi nol untuk melewatinya |
| Angka salah setelah selesai | Lembar kerja sudah terkunci | Buat tugas baru untuk nomor seri itu dan tulis bahwa laporan lama diganti |
| Pelanggan menolak laporannya | Yang diminta sertifikat terakreditasi | Kirim alatnya ke laboratorium terakreditasi, lalu lampirkan sertifikatnya |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah laporan sama dengan jumlah nomor seri yang dikirim.
- [ ] Alat standar yang dipakai masih berlaku pada tanggal pengukuran.
- [ ] Setiap titik ukur punya koreksi dan ketidakpastian.
- [ ] Pelanggan tahu bahwa dokumennya laporan kerja, bukan sertifikat terakreditasi.
