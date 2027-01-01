---
id: MGT-L1-01
title: "Memutuskan persetujuan yang menunggu setiap pagi"
summary: "Buka satu halaman setiap pagi, periksa dokumen di balik permintaannya, lalu setujui atau tolak dengan alasan."
primary_role: manajer-direksi
related_roles: [purchasing, finance, hr-ga]
department: "Manajemen"
level: L1
category: daily_ops
modules: [clickerp_project, clickerp_approvals]
menu_paths:
  - "Pekerjaan Saya"
  - "Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau"
deep_links:
  - label: "Buka Pekerjaan Saya"
    url: "/odoo/pekerjaan-saya"
    required_permissions: [base.group_user]
  - label: "Buka Persetujuan untuk Ditinjau"
    url: "/odoo/action-clickerp_approvals.action_request_review"
    required_permissions: [base.group_user]
tags: [persetujuan, setujui, tolak, putuskan, delegasi, atasan, pagi]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Permintaan berstatus Terkirim di Persetujuan untuk Ditinjau. Kosong bila Anda bukan penyetujunya."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_approvals/models/request.py
  - addons/clickerp_approvals/views/request_views.xml
  - addons/clickerp_project/models/my_work.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer atau Direksi yang ditunjuk sebagai penyetuju |
| **Dibantu oleh** | Pengaju, bila dokumennya kurang jelas |
| **Dipakai saat** | Memulai hari, dan sekali lagi sebelum pulang |
| **Yang harus sudah ada** | Permintaan yang dikirim kepada Anda |
| **Hasil akhir** | Tidak ada permintaan yang menunggu Anda semalaman |

## 2. Skenario Lapangan

Pembelian menunggu izin untuk order besar. Permintaannya sudah dikirim kemarin siang, tetapi direkturnya mengira belum ada yang masuk.

Pemasok tidak mengirim barang sebelum order dikonfirmasi. Dua hari hilang hanya karena tidak ada yang membuka halamannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pekerjaan Saya**, lalu pilih tab **Persetujuan**.
2. Klik **Putuskan** pada salah satu baris, lalu klik **Buka Rekaman** untuk melihat dokumennya.

Cukup sampai di sana. **Setujui** dan **Tolak** langsung berlaku pada dokumennya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Pekerjaan Saya** dan pilih tab **Persetujuan**. Angkanya menunjukkan berapa yang menunggu Anda.
2. Klik **Putuskan** pada baris paling atas.
3. Klik **Buka Rekaman** dan periksa isinya: pihaknya, nilainya, dan alasannya.
4. Kembali ke permintaannya, lalu klik **Setujui** atau **Tolak**. Setuju, tetapi angkanya kurang pas? Ubah angkanya di permintaan itu, lalu klik **Setujui dengan Perubahan**. Pengajunya dikabari, jadi tidak perlu ditolak dan diajukan ulang.
5. Bila menolak, pilih atau tulis alasannya di jendela yang tampil, lalu klik **Tolak**. Pada pengajuan diskon dan syarat khusus, isi **Catatan Keputusan** dulu.

> **Estafet ke Pengaju:** setelah disetujui, pengaju melanjutkan dokumennya sendiri. Pada order pembelian, tombol **Konfirmasi Order** baru bisa dipakai setelah keputusan Anda.

## 5. Aturan & Guardrail di Balik Layar

- **Satu penolakan menolak seluruh permintaan**, walaupun penyetuju lain sudah setuju.
- **Penolakan tanpa alasan tidak tersimpan.** Alasannya dikirim ke pengaju dan tertulis di atas permintaannya.
- **Permintaan yang menunggu orang yang sudah keluar naik ke atasannya.** Karena itu permintaan orang lain bisa muncul di daftar Anda, dengan alasannya tertulis di riwayat.
- **Permintaan Anda sendiri diputuskan atasan Anda** bila ia juga penyetujunya. Bila tidak ada, Anda memutuskan sendiri dan riwayatnya menandainya.
- **Isi dokumen yang berubah setelah disetujui perlu disetujui lagi.** Persetujuan lama tidak terbawa ke nilai yang baru.
- **Permintaan tampil di kelompok Hari ini.** Setelah lewat satu hari kerja sejak giliran Anda, barisnya pindah ke **Terlambat**. Sabtu dan Minggu tidak dihitung; hari libur nasional masih dihitung.
- **Cuti tidak diputuskan di sini.** Pengajuan cuti ada di **Cuti ▸ Manajemen ▸ Cuti**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Permintaannya bertanda **Terlambat** padahal baru sekali Anda lihat | Sudah menunggu lebih dari satu hari kerja | Putuskan yang itu lebih dulu |
| Terlanjur menolak | Salah klik | Buka permintaannya, klik **Tarik Keputusan**, lalu putuskan lagi |
| Terlanjur menyetujui | Salah klik, atau ada kabar baru | Segera hubungi pengajunya sebelum ia melanjutkan. **Tarik Keputusan** hanya ada selama permintaannya masih berjalan |
| Akan berhalangan beberapa hari | Permintaannya tetap menunggu nama Anda | Klik **Delegasikan**, pilih pengganti, dan isi alasannya. Tombolnya hanya ada pada kategori yang mengizinkan delegasi |
| Pengaju bilang sudah mengirim, tetapi daftar Anda kosong | Giliran Anda belum tiba, atau penyetujunya orang lain | Minta pengaju membuka tab **Approver** di permintaannya |

## 7. Checklist Selesai dengan Benar

- [ ] Tab **Persetujuan** di Pekerjaan Saya kosong.
- [ ] Setiap penolakan punya alasan yang bisa ditindaklanjuti pengajunya.
- [ ] Permintaan bernilai besar sudah dibuka dokumennya, bukan hanya dibaca judulnya.
