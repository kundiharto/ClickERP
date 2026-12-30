---
id: ADS-L1-03
title: "Terima keluhan alat, balas, dan tutup sebelum target waktu"
summary: "Setiap keluhan punya penanggung jawab dan tenggat, dibalas dari satu tempat, lalu ditutup dengan jejak yang jelas."
primary_role: admin-sales-cs
related_roles: [teknisi-qc, sales-b2b]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_helpdesk, clickerp_helpdesk_stock]
menu_paths:
  - "Helpdesk ▸ Tiket ▸ Tiket Saya"
  - "Helpdesk ▸ Tiket ▸ Semua Tiket"
deep_links:
  - label: "Buka Tiket Saya"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_mine"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
  - label: "Lihat semua tiket"
    url: "/odoo/action-clickerp_helpdesk.action_ticket"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
tags: [keluhan, komplain, tiket, helpdesk, sla, tenggat]
required_permissions: [clickerp_helpdesk.group_helpdesk_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Tiket latihan buatan sendiri, tanpa pelanggan, supaya tidak ada email yang terkirim."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Tutup Tiket", "Gabungkan", "Jadikan Peluang"]
evidence_files:
  - addons/clickerp_helpdesk/models/ticket.py
  - addons/clickerp_helpdesk_stock/models/ticket.py
  - addons/clickerp_helpdesk/views/ticket_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Sales atau layanan pelanggan |
| **Dibantu oleh** | QC & Kalibrasi untuk keluhan hasil ukur; Penjualan bila berujung pembelian |
| **Dipakai saat** | Pelanggan mengeluhkan alat atau menanyakan layanan |
| **Yang harus sudah ada** | Tim Helpdesk dan target waktunya |
| **Hasil akhir** | Tiket tertutup, dengan balasan dan waktunya tercatat |

## 2. Skenario Lapangan

Laboratorium pelanggan mengeluh hasil timbangannya bergeser. Pesannya masuk ke ponsel seorang sales yang sedang di jalan.

Ia berniat meneruskannya nanti sore. Dua hari kemudian pelanggan menelepon lagi dengan nada berbeda, dan tidak seorang pun di kantor tahu ada keluhan itu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Helpdesk ▸ Tiket ▸ Semua Tiket**. Kartu bertanda **SLA gagal** sudah melewati target waktunya.
2. Buat satu tiket latihan. Kosongkan **Pelanggan**, supaya tidak ada email yang terkirim ke siapa pun.
3. Tutup lagi tiketnya setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di daftar tiket, klik **Baru**. Tulis keluhannya sebagai subjek, misalnya "Hasil timbangan bergeser 0,2 g".
2. Pilih timnya, lalu ketik **Nomor Seri** alatnya. Pelanggan, produk, dan garansinya terisi sendiri. Nomor serinya tidak ada? Isi pelanggannya, lalu klik **Pilih dari Pengiriman**. Setelah itu simpan.
3. Periksa **Penanggung Jawab** dan **Tenggat SLA** yang terisi setelah disimpan. Bila penanggung jawabnya masih kosong, isi.
4. Balas lewat **Kirim pesan** di riwayat tiket. Untuk catatan yang tidak boleh dibaca pelanggan, pakai **Log catatan**.
5. Setelah pelanggan setuju masalahnya selesai, klik **Tutup Tiket**.

> **Estafet ke QC & Kalibrasi:** bila alatnya harus diperiksa, ganti **Penanggung Jawab** dengan orang QC. Tiketnya muncul di **Pekerjaan Saya** milik orang itu, dan tenggatnya tidak berubah.

## 5. Aturan & Guardrail di Balik Layar

- **Tenggat dihitung dalam jam kerja.** Tiket yang masuk Sabtu tidak langsung terlambat hari Minggu.
- **Penanggung jawab dibagi otomatis** bila tim Helpdesk diatur begitu. Anda tetap boleh menggantinya.
- **Menutup tiket mencatat hasilnya.** Tab **SLA** menulis **Berhasil** bila sebelum tenggat, atau **Gagal** bila sesudahnya, beserta lamanya. Tiket yang dibatalkan ditulis **Tiket Dibatalkan**. Hasilnya tidak bisa diubah.
- **Pelanggan yang tertulis di tiket ikut menerima balasan** dari **Kirim pesan**. Isi **Log catatan** hanya terlihat oleh karyawan.
- **Respons Pertama dihitung dari balasan yang sampai ke pelanggan.** **Log catatan** tidak dihitung, jadi laporan waktunya tidak terlihat lebih cepat dari kenyataannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pelanggan yang sama mengirim keluhan dua kali | Ia menghubungi lewat dua saluran | Klik **Gabungkan** supaya riwayatnya menjadi satu |
| "Nomor seri … tidak ditemukan" | Salah ketik, atau barangnya dikirim tanpa mencatat serinya | Periksa labelnya, atau klik **Pilih dari Pengiriman** |
| **Garansi** tertulis **Belum Diketahui** | Masa garansinya tidak tercatat di pesanan maupun data produk | Tanyakan ke Penjualan, lalu isi **Garansi (bulan)** |
| Tidak ada tenggat | Tim itu tidak memakai SLA, atau tidak ada aturan yang cocok | Sepakati tanggalnya dengan pelanggan, lalu pasang lewat **Aktivitas** |
| Keluhannya berubah menjadi permintaan alat baru | Pelanggan ingin mengganti alatnya | Klik **Jadikan Peluang** supaya Penjualan melanjutkan |
| Tiket sudah ditutup, tetapi masalahnya muncul lagi | Perbaikannya belum tuntas | Pindahkan tahapnya kembali ke **Sedang Dikerjakan** |

## 7. Checklist Selesai dengan Benar

- [ ] Tiket berada di tahap **Selesai**.
- [ ] Balasan terakhir ke pelanggan ada di riwayat tiket.
- [ ] **Produk** terisi, dan nomor serinya bila ada.
