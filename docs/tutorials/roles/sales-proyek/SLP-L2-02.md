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
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_subscriptions/models/subscription.py
  - addons/clickerp_subscriptions/models/plan.py
  - addons/clickerp_subscriptions/models/billing_wizard.py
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
3. Hapus saringan **Dalam Proses** dan cari kontrak yang **Berhenti**. Baca **Alasan Penutupan**-nya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buat penawaran seperti biasa, lalu pilih **Plan Berulang**: **Bulanan** atau **Tahunan**. Tanpa plan, pesanan hanya ditagih sekali.
2. Isi baris jasanya. Biaya sekali bayar, misalnya survei awal, boleh ditulis di baris tersendiri.
3. Isi **Mulai** di tab **Langganan** bila kontraknya tidak berjalan hari ini, lalu konfirmasi setelah pelanggan setuju.
4. Biarkan sistem menagih. Setiap hari sistem memeriksa **Faktur Berikutnya** dan menerbitkan faktur yang sudah waktunya.
5. Tunggu pengingatnya. Mulai 60 hari sebelum **Masa Kontrak Berakhir**, kontraknya muncul di **Pekerjaan Saya**.
6. Buka kontraknya dari sana, lalu klik **Perpanjang**. Sistem membuat penawaran baru dari isi yang sama.
7. Sesuaikan harganya sebelum penawaran itu dikirim. Biaya sekali bayar tidak ikut disalin; tulis lagi hanya bila memang dikerjakan ulang. Setelah dikonfirmasi, kontrak lama ditutup sendiri.

> **Estafet ke Keuangan:** beri tahu bila pelanggan meminta nomor PO di faktur atau termin khusus. Faktur kontrak terbit otomatis, jadi permintaan itu harus tercatat sebelum tanggal tagihnya.

> **Estafet ke Teknisi Kalibrasi:** sebutkan jadwal kunjungannya. Daftar alatnya ada di tombol **Alat** pada kontak pelanggan. Kontrak hanya mengurus tagihan; jatuh tempo tiap alat bergeser setelah hasilnya dicatat.

## 5. Aturan & Guardrail di Balik Layar

- **Biaya sekali bayar hanya masuk ke faktur pertama.** Periode berikutnya hanya memuat jasa berulang.
- **Perpanjangan dimulai saat kontrak lama selesai**, jadi tidak ada periode yang ditagih dua kali.
- **Periode yang belum dimulai tidak tertagih tanpa sengaja.** **Tagih Sekarang** menampilkan periode dan jumlahnya dulu.
- **Masa jeda tidak ditagih, kecuali Anda memilihnya.** Bila ada periode yang terlewat, **Lanjutkan** menanyakannya sekali.
- **Pengingatnya hilang setelah penawaran perpanjangannya dibuat,** dan muncul lagi bila penawaran itu batal. Pelanggan tidak dikirimi apa pun.
- **Kontrak tanpa sales tetap terlihat** di Pekerjaan Saya milik Manajer Penjualan.
- **Kontrak bulanan diingatkan setahun sekali,** dihitung dari tanggal mulainya. Jumlah harinya dan masa kontraknya diatur di **Langganan ▸ Konfigurasi ▸ Pengaturan**.
- **Kontrak tidak berakhir sendiri.** Penagihan berjalan sampai kontraknya diperpanjang, dijeda, atau ditutup.
- **Yang gagal ditagih ditandai Pengecualian.** Penagihannya berhenti dan penjualnya mendapat aktivitas.
- **Kontrak yang pernah ditagih tidak bisa dibatalkan.** Gunakan **Tutup Langganan** dan pilih alasannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Muncul **Periode Berikutnya Belum Dimulai** | **Tagih Sekarang** diklik, padahal periode berjalan sudah ditagih | Klik **Tunggu Jadwalnya**. Pilih **Tagih Lebih Awal** hanya bila pelanggan memintanya |
| Banyak faktur terbit sekaligus setelah **Lanjutkan** | **Tagih juga masa jeda** dipilih | Bila keliru, minta Keuangan membatalkannya dengan nota kredit. Lain kali biarkan pilihan pertama |
| Ada jasa yang hilang dari penawaran perpanjangan | Produknya belum bertanda **Produk Berlangganan** | Tambahkan barisnya, lalu minta tandanya diperbaiki di data produk |
| **Perpanjang** ditolak | Kontraknya belum pernah ditagih | Tunggu faktur pertamanya terbit |
| Kontrak tidak pernah tertagih | **Plan Berulang** kosong, atau kontraknya masuk **Pengecualian** | Periksa plan-nya, lalu saringan **Pengecualian** |
| Pelanggan menambah alat di tengah periode | Kontrak berjalan tidak perlu dibuat ulang | Klik **Upsell**. Sisa periodenya dihitung sebagian |

## 7. Checklist Selesai dengan Benar

- [ ] **Plan Berulang** terisi dan **Faktur Berikutnya** benar.
- [ ] Ada aktivitas 60 hari sebelum periode berakhir.
- [ ] Penawaran perpanjangan memuat semua jasa berulang dengan harga terbaru.
- [ ] Setelah diperpanjang, kontrak lamanya berstatus **Ditutup**.
