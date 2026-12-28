---
id: SLB-L1-03
title: "Mulai hari dari penawaran yang harus ditindaklanjuti"
summary: "Buka dua halaman setiap pagi: Rekomendasi untuk penawaran yang menunggu jawaban, Pekerjaan Saya untuk yang harus Anda selesaikan."
primary_role: sales-b2b
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_insights, clickerp_project, clickerp_roles]
menu_paths:
  - "Insights ▸ Rekomendasi"
  - "Pekerjaan Saya"
deep_links:
  - label: "Buka Rekomendasi"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
  - label: "Buka Pekerjaan Saya"
    url: "/odoo/pekerjaan-saya"
    required_permissions: [base.group_user]
tags: [follow up, tindak lanjut, penawaran, rekomendasi, pekerjaan saya, pagi]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Rekomendasi dengan bidang Penjualan. Pilih yang berbunyi belum menjawab atau berakhir."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Tunda", "Kerjakan"]
evidence_files:
  - addons/clickerp_insights/static/src/workspace/workspace.js
  - addons/clickerp_project/models/my_work.py
  - addons/clickerp_roles/models/my_work_documents.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan, setiap pagi |
| **Dibantu oleh** | Atasan, bila pelanggannya sulit dihubungi |
| **Dipakai saat** | Memulai hari, sebelum membuka pesan masuk |
| **Yang harus sudah ada** | Penawaran atas nama Anda |
| **Hasil akhir** | Setiap penawaran yang mendesak sudah dihubungi, direvisi, atau ditunda dengan sengaja |

## 2. Skenario Lapangan

Tiga minggu lalu Anda mengirim penawaran besar. Pelanggannya bilang akan mengabari, lalu tidak ada kabar.

Penawaran itu tidak hilang. Ia hanya tertimbun puluhan penawaran baru. Saat Anda teringat, masa berlakunya sudah habis dan pelanggan membeli di tempat lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Insights ▸ Rekomendasi**, lalu pilih bidang **Penjualan**.
2. Klik satu kalimat yang berbunyi "belum menjawab" atau "berakhir". Panel alasannya terbuka di kanan.

Cukup dibaca. Jangan mengirim email dari latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Insights ▸ Rekomendasi** dan pilih bidang **Penjualan**. Yang paling mendesak ada di atas.
2. Klik salah satunya. Baca **Yang sebaiknya dilakukan** dan **Mengapa penting**.
3. Pilih tindakannya. **Pesan email** membuka email yang sudah terisi beserta PDF penawarannya. **Buka dokumen** membuka penawarannya, misalnya untuk **Buat Revisi**.
4. Bila pelanggan minta waktu, klik **Tunda** lalu pilih 1, 3, 7, atau 14 hari.
5. Buka **Pekerjaan Saya**. Selesaikan kelompok **Terlambat** dulu, lalu **Hari ini**.
6. Pada penawaran yang masih draf, klik **Kerjakan** untuk memeriksa dan mengirimnya.

> **Estafet ke Atasan:** klik **Minta bantuan atasan** di panel rekomendasi bila pelanggannya perlu didekati orang lain.

## 5. Aturan & Guardrail di Balik Layar

- **Dua halaman, dua isi.** Penawaran yang sudah terkirim dan menunggu jawaban ada di Rekomendasi. Penawaran yang masih draf ada di Pekerjaan Saya.
- **Daftarnya mengikuti dokumen.** Begitu penawarannya diproses, barisnya hilang sendiri. Tidak ada yang perlu dicentang.
- **Setiap rekomendasi menyebut syarat selesainya** di bagian **Dianggap selesai bila**.
- **Dokumen yang tidak disentuh lebih dari 90 hari** tidak tampil di Pekerjaan Saya.
- **Peluang yang lewat Perkiraan Penutupan** tampil sebagai satu baris di Pekerjaan Saya. Klik **Kerjakan**, lalu perbarui tanggalnya atau tandai kalah.
- **Membuka email belum dihitung sebagai menghubungi.** Tulisannya tetap "menunggu konfirmasi" sampai emailnya dikirim.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Penawaran yang sudah terkirim tidak ada di Pekerjaan Saya | Halaman itu hanya memuat yang menunggu tindakan Anda | Lihat di Rekomendasi |
| "Akun Anda belum dipasangkan dengan OmniCRM" | Nomor WhatsApp Anda belum disiapkan | Pakai **Pesan email**, dan minta pengelola WhatsApp memasangkan akun Anda |
| Daftarnya memuat pengiriman atau tagihan juga | Rekomendasi mencakup semua bidang | Pilih bidang **Penjualan** |
| Banyak "Terlalu lama menunggu pihak luar" di kelompok Terlambat | Inquiry-nya menunggu jawaban pelanggan melewati target | Buka inquiry-nya. Hubungi pelanggan, atau klik **Tandai Kalah** bila memang tidak jadi |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada rekomendasi Penjualan bertanda **Mendesak** atau **Tinggi** yang belum Anda buka.
- [ ] Setiap penawaran yang berakhir minggu ini sudah dihubungi, direvisi, atau ditunda.
- [ ] Kelompok **Terlambat** di Pekerjaan Saya kosong, atau sisanya sudah diberi tanggal baru.
