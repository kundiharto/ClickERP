---
id: SLP-L2-02
title: "Kontrak kalibrasi tahunan: buat, tagih, dan perpanjang"
summary: "Buat kontrak sekali, biarkan sistem menagih tiap periode, lalu tawarkan perpanjangan sebelum pelanggan mencari penyedia lain."
primary_role: sales-proyek
related_roles: [finance, teknisi-qc]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_subscriptions, sale]
menu_paths:
  - "Langganan ▸ Langganan ▸ Langganan"
  - "Langganan ▸ Langganan ▸ Penawaran"
deep_links:
  - label: "Buka Langganan"
    url: "/odoo/action-clickerp_subscriptions.action_subscription_all"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Penawaran Langganan"
    url: "/odoo/action-clickerp_subscriptions.action_subscription_quotes"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [kontrak, langganan, kalibrasi tahunan, perpanjang, tagih berkala, jasa]
required_permissions: [sales_team.group_sale_salesman, account.group_account_invoice, clickerp_quality.group_quality_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Langganan ▸ Langganan. Saringan Dalam Proses sudah menyala dan berisi 41 kontrak kalibrasi berkala."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-SUB-01, FRIC-SUB-02, FRIC-KAL-01]
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_subscriptions/models/subscription.py
  - addons/clickerp_subscriptions/models/plan.py
  - addons/clickerp_subscriptions/views/order_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales Proyek & Instansi |
| **Dibantu oleh** | Keuangan (memantau pembayaran) dan Teknisi Kalibrasi (mengerjakan jasanya) |
| **Dipakai saat** | Pelanggan setuju memakai jasa yang sama setiap bulan atau setiap tahun |
| **Yang harus sudah ada** | Produk jasanya bertanda berulang, dan plan penagihannya sudah dibuat |
| **Hasil akhir** | Faktur terbit setiap periode, dan perpanjangan ditawarkan sebelum waktunya |

## 2. Skenario Lapangan

Sebuah rumah sakit mengontrak kalibrasi tahunan untuk 40 alat. Tahun pertama lancar karena semua orang ingat.

Tahun kedua, sales yang memegangnya sudah pindah. Tidak ada yang menagih dan tidak ada yang menawarkan perpanjangan. Kontraknya jatuh ke pesaing tanpa ada yang sadar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Langganan ▸ Langganan**. Baca kolom **Plan**, **Faktur Berikutnya**, dan **MRR**.
2. Buka satu kontrak, lalu buka tab **Langganan** dan tombol **Faktur Langganan** di atasnya.
3. Hapus saringan **Dalam Proses** dan cari kontrak yang **Berhenti**. Baca **Alasan Penutupan**-nya. Jangan mengklik **Tagih Sekarang** saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buat penawaran seperti biasa, lalu pilih **Plan Berulang**: **Bulanan** atau **Tahunan**. Tanpa plan, pesanan hanya ditagih sekali.
2. Isi baris jasanya. Biaya sekali bayar, misalnya survei awal, boleh ditulis di baris tersendiri.
3. Isi **Mulai** di tab **Langganan** bila kontraknya tidak berjalan hari ini, lalu konfirmasi setelah pelanggan setuju.
4. Biarkan sistem menagih. Setiap hari sistem memeriksa **Faktur Berikutnya** dan menerbitkan faktur yang sudah waktunya.
5. Jadwalkan aktivitas untuk diri sendiri 60 hari sebelum periode berakhir, dengan judul "Tawarkan perpanjangan".
6. Saat waktunya tiba, buka kontraknya dan klik **Perpanjang**. Sistem membuat penawaran baru dari isi yang sama.
7. Hapus baris biaya sekali bayar dan sesuaikan harganya sebelum penawaran itu dikirim. Setelah dikonfirmasi, kontrak lama ditutup sendiri.

> **Estafet ke Keuangan:** beri tahu bila pelanggan meminta nomor PO di faktur atau termin khusus. Faktur kontrak terbit otomatis, jadi permintaan itu harus tercatat sebelum tanggal tagihnya.

> **Estafet ke Teknisi Kalibrasi:** kirim daftar alat dan jadwal kunjungannya. Kontrak hanya mengurus tagihan; jadwal kerjanya tetap dibuat terpisah.

## 5. Aturan & Guardrail di Balik Layar

- **Biaya sekali bayar hanya masuk ke faktur pertama.** Periode berikutnya hanya memuat jasa berulang.
- **Perpanjangan dimulai saat kontrak lama selesai**, jadi tidak ada periode yang ditagih dua kali.
- **Kontrak tidak berakhir sendiri.** Penagihan berjalan sampai kontraknya diperpanjang, dijeda, atau ditutup.
- **Yang gagal ditagih ditandai Pengecualian.** Penagihannya berhenti dan penjualnya mendapat aktivitas.
- **Kontrak yang pernah ditagih tidak bisa dibatalkan.** Gunakan **Tutup Langganan** dan pilih alasannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Faktur periode depan sudah terbit | **Tagih Sekarang** diklik, padahal penagihannya otomatis | Setiap klik membuat satu faktur untuk periode berikutnya. Minta Keuangan membatalkannya dengan nota kredit |
| Banyak faktur terbit sekaligus setelah **Lanjutkan** | Selama dijeda, tanggal tagihnya tidak ikut bergeser | Sebelum mengklik **Lanjutkan**, minta Administrator menyesuaikan **Faktur Berikutnya** |
| Biaya survei tertagih lagi di tahun kedua | **Perpanjang** menyalin semua baris | Hapus baris sekali bayar dari penawaran perpanjangan |
| **Perpanjang** ditolak | Kontraknya belum pernah ditagih | Tunggu faktur pertamanya terbit |
| Kontrak tidak pernah tertagih | **Plan Berulang** kosong, atau kontraknya masuk **Pengecualian** | Periksa plan-nya, lalu saringan **Pengecualian** |
| Pelanggan menambah alat di tengah periode | Kontrak berjalan tidak perlu dibuat ulang | Klik **Upsell**. Sisa periodenya dihitung sebagian |

## 7. Checklist Selesai dengan Benar

- [ ] **Plan Berulang** terisi dan **Faktur Berikutnya** benar.
- [ ] Ada aktivitas 60 hari sebelum periode berakhir.
- [ ] Penawaran perpanjangan tidak memuat biaya sekali bayar.
- [ ] Setelah diperpanjang, kontrak lamanya berstatus **Ditutup**.
