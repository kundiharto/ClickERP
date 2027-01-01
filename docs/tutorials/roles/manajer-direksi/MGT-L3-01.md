---
id: MGT-L3-01
title: "Karyawan keberatan karena pekerjaannya dihitung terlambat"
summary: "Ajukan klarifikasi untuk pekerjaan yang dinilai terlambat bukan karena Anda, lalu putuskan dengan alasan yang tersimpan."
primary_role: manajer-direksi
related_roles: [hr-ga]
department: "Manajemen"
level: L3
category: edge_case
modules: [clickerp_performance]
menu_paths:
  - "Kinerja ▸ Kinerja Saya"
  - "Kinerja ▸ Pekerjaan ▸ Klarifikasi dan Koreksi"
deep_links:
  - label: "Buka Kinerja Saya"
    url: "/odoo/action-clickerp_performance.action_page_my"
    required_permissions: [base.group_user]
  - label: "Buka Klarifikasi dan Koreksi"
    url: "/odoo/action-clickerp_performance.action_adjustment"
    required_permissions: [base.group_user]
tags: [kinerja, terlambat, klarifikasi, penilaian, keberatan]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Pekerjaan selesai yang dinilai terlambat di periode yang belum dikunci."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Setujui", "Tolak"]
evidence_files:
  - addons/clickerp_performance/models/adjustment.py
  - docs/modul/sdm.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Diajukan oleh** | Karyawan yang dinilai |
| **Diputuskan oleh** | Direktur, Manajer SDM, atau orang yang diberi hak koreksi kinerja |
| **Dipakai saat** | Pekerjaan lewat target karena hal di luar kendali karyawan |
| **Yang harus sudah ada** | Bukti penyebabnya, misalnya jawaban pemasok |
| **Hasil akhir** | Nilai yang adil, dengan sebelum dan sesudahnya tersimpan |

## 2. Skenario Lapangan

Seorang staf menyelesaikan pesanan tiga hari lewat target. Dua setengah hari di antaranya menunggu jawaban pemasok.

Nilainya turun. Ia mengeluh secara lisan, manajernya setuju, tetapi angkanya tidak pernah diperbaiki. Pada penilaian akhir tahun, yang terbaca hanya "terlambat".

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kinerja ▸ Kinerja Saya**. Pilih pekerjaan yang dinilai terlambat.
2. Klik **Lihat Garis Waktu** untuk melihat berapa lama tiap tahapnya.
3. Ajukan satu klarifikasi latihan. Pengajuannya tidak bisa diubah atau dihapus, jadi tulis bahwa itu latihan.

## 4. Langkah Penyelesaian & Titik Estafet

**Karyawan**

1. Buka **Kinerja ▸ Kinerja Saya**, lalu buka pekerjaannya.
2. Klik **Lihat Garis Waktu**. Cari jeda yang bukan bagian Anda, lalu catat lamanya.
3. Klik **Ajukan Klarifikasi**. Pilih permintaannya: hanya klarifikasi, mengeluarkan sebagian waktu, atau tidak dinilai sama sekali.
4. Tulis alasannya beserta buktinya: siapa yang ditunggu, sejak kapan, dan nomor dokumennya. Lalu kirim.

> **Estafet ke pemutus:** atasan Anda mendapat aktivitas bila ia berhak memutuskan. Bila tidak, aktivitasnya masuk ke semua yang berhak.

**Direktur atau Manajer SDM**

5. Buka pengajuannya dari aktivitas Anda, atau dari **Kinerja ▸ Pekerjaan ▸ Klarifikasi dan Koreksi**. Baca alasannya dan bandingkan dengan garis waktu dokumennya. Bila waktu yang diminta terlalu banyak, kurangi angkanya di sana sebelum menyetujui.
6. Isi catatan keputusan, lalu klik **Setujui** atau **Tolak**.

> **Estafet ke karyawan:** pengaju dan karyawan terkait mendapat kabar keputusannya beserta catatan Anda.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak ada yang bisa memutuskan pengajuannya sendiri.**
- **Tidak semua manajer bisa memutuskan.** Manajer Produksi atau Manajer Pembelian, misalnya, tidak memegang hak ini sejak awal.
- **Nilai sebelum dan sesudahnya disimpan**, beserta siapa yang memutuskan dan kapan.
- **Periode yang sudah dikunci tidak dihitung ulang diam-diam.** Untuk bulan yang sudah dikunci, pengajuannya dibuat dari hasil periodenya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pengajuannya lama tidak dijawab | Pemutusnya sedang tidak di tempat | Ingatkan sebelum periodenya dikunci. Layar **Kunci Periode** juga menyebut jumlah yang belum dijawab |
| Alasannya salah tulis | Pengajuan tidak bisa diubah | Minta pemutus menolaknya, lalu ajukan yang baru |
| Banyak orang mengajukan sebab yang sama | Targetnya mungkin tidak realistis | Tinjau targetnya, jangan mengoreksi satu per satu setiap bulan |
| Pekerjaannya sudah masuk bulan yang dikunci | Terlambat mengajukan | Buka hasil periodenya, lalu ajukan koreksi dari sana |

## 7. Checklist Selesai dengan Benar

- [ ] Alasannya menyebut dokumen dan tanggal, bukan hanya "menunggu pemasok".
- [ ] Keputusannya punya catatan, baik disetujui maupun ditolak.
- [ ] Karyawan sudah mengetahui hasilnya.
