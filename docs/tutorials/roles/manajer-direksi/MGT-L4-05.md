---
id: MGT-L4-05
title: "Mencari bagian mana yang membuat pesanan tersendat"
summary: "Temukan apakah pesanan terlambat karena beban, persetujuan, pihak luar, atau serah terima, lalu perbaiki satu penyebabnya."
primary_role: manajer-direksi
related_roles: [hr-ga, purchasing, sales-b2b]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_performance]
menu_paths:
  - "Kinerja ▸ Tim ▸ Peta Hambatan"
  - "Kinerja ▸ Organisasi ▸ Analisis Proses"
  - "Kinerja ▸ Tim ▸ Beban Kerja"
  - "Kinerja ▸ Pekerjaan ▸ Penjelajah SLA"
deep_links:
  - label: "Buka Peta Hambatan"
    url: "/odoo/action-clickerp_performance.action_page_radar"
    required_permissions: [clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_team]
  - label: "Buka Analisis Proses"
    url: "/odoo/action-clickerp_performance.action_page_processes"
    required_permissions: [clickerp_performance.group_kpi_org]
  - label: "Buka Beban Kerja"
    url: "/odoo/action-clickerp_performance.action_page_workload"
    required_permissions: [clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_team]
  - label: "Buka Penjelajah SLA"
    url: "/odoo/action-clickerp_performance.action_instance"
    required_permissions: [base.group_user]
tags: [hambatan, beban kerja, proses, terlambat]
required_permissions: [clickerp_performance.group_kpi_org]
visibility: management_only
status: verified
sandbox_anchor: "Semua bulan 2026 punya data proses. Pakai bulan yang sudah berakhir."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_performance/models/dashboard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dipakai oleh** | Direktur dan Manajer SDM |
| **Dibahas bersama** | Kepala bagian yang prosesnya tersendat |
| **Dipakai saat** | Pesanan sering terlambat dan setiap bagian merasa bukan penyebabnya |
| **Hasil akhir** | Satu penyebab utama, satu perbaikan, dan satu orang yang memimpinnya |

## 2. Skenario Lapangan

Pesanan pelanggan terlambat hampir setiap minggu. Sales menyalahkan pembelian, pembelian menyalahkan pemasok, dan gudang menambah lembur. Tidak ada yang memeriksa di bagian mana waktunya habis.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kinerja ▸ Tim ▸ Peta Hambatan**. Baca **Penyebab terlambat** sebelum melihat nama orangnya.
2. Buka **Kinerja ▸ Organisasi ▸ Analisis Proses**. Cari proses yang sering terlambat, padahal pelaksananya jarang terlambat.
3. Klik satu penyebab dan buka beberapa dokumennya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Kinerja ▸ Tim ▸ Peta Hambatan** dan pilih periode bulan lalu. Bulan yang sudah berakhir lebih adil daripada bulan berjalan.
2. Baca **Penyebab terlambat**. Catat yang terbesar: **Pengerjaan**, **Beban Berlebih**, **Pihak Luar**, **Persetujuan**, atau **Serah Terima Antarbagian**.
3. Buka **Kinerja ▸ Organisasi ▸ Analisis Proses**. Di **Rincian proses**, bandingkan **Pelaksana terlambat** dengan **Proses terlambat**. Bila hanya prosesnya yang terlambat, masalahnya ada pada menunggu, bukan pada orangnya.
4. Buka **Kinerja ▸ Tim ▸ Beban Kerja**. Periksa **Beban berlebih**, **Masih longgar**, dan **Belum ada pelaksana**.
5. Kembali ke penyebab terbesar, klik, lalu baca lima dokumennya. Pastikan ceritanya sama dengan grafiknya.
6. Pilih satu tindakan sesuai penyebabnya:

| Penyebab terbesar | Tindakan pertama |
|---|---|
| Pengerjaan | Dampingi orangnya, atau perbaiki cara kerjanya |
| Beban Berlebih | Pindahkan pekerjaan ke orang yang masih longgar |
| Pihak Luar | Bicarakan waktu tunggu dengan pemasok atau pelanggan |
| Persetujuan | Tunjuk penyetuju pengganti, atau tinjau lagi batas nilainya |
| Serah Terima Antarbagian | Sepakati siapa menerima apa, dan kapan |

> **Estafet ke kepala bagian:** sampaikan satu penyebab, lima contoh dokumen, dan tanggal pemeriksaan ulang. Jangan memulai dari nama orang.

7. Sebulan kemudian, buka layar yang sama dan bandingkan. Bila tidak berubah, penyebabnya belum tepat.

## 5. Aturan & Guardrail di Balik Layar

- **Waktu dipisahkan menurut yang memegangnya:** dikerjakan sendiri, menunggu pihak luar, menunggu persetujuan, menunggu bagian lain, atau menunggu sistem.
- **Waktu menunggu tidak dibebankan ke pelaksana.** Karena itu dua kolom terlambat bisa sangat berbeda.
- **Setiap kelompok di Peta Hambatan menyebut alasannya.** **Data Belum Cukup** berarti belum boleh disimpulkan.
- **Yang bisa membuka semuanya** adalah Direktur dan Manajer SDM. **Analisis Proses** ditutup untuk manajer lain karena memuat seluruh perusahaan.
- **Hasilnya bergantung pada pencatatan.** Dokumen yang diselesaikan terlambat di sistem terlihat terlambat, walau barangnya sudah dikirim.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Hampir semua orang masuk **Data Belum Cukup** | Pekerjaannya belum banyak tercatat | Pakai periode yang lebih panjang |
| Satu bagian terlihat sangat buruk | Dokumennya ditutup sekaligus di akhir bulan | Betulkan kebiasaan mencatatnya dulu |
| Kepala bagian menolak datanya | Ada pekerjaan yang terlambat karena hal khusus | Minta mereka mengajukan klarifikasi pada pekerjaan itu di **Penjelajah SLA** |
| Angkanya belum berubah setelah diperbaiki | Layarnya belum dihitung ulang | Klik **Hitung ulang** |
| Semua penyebab sama besar | Beberapa proses tercampur | Baca **Rincian proses** satu per satu |

## 7. Checklist Selesai dengan Benar

- [ ] Penyebab terbesar sudah dibuktikan dengan membaca dokumennya.
- [ ] Hanya satu perbaikan yang dijalankan, dengan satu penanggung jawab.
- [ ] Tanggal pemeriksaan ulang sudah ditetapkan.
