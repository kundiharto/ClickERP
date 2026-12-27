---
id: PRD-L1-01
title: "Kerjakan perakitan dari layar bengkel sampai produksi ditutup"
summary: "Satu layar untuk memulai kerja, mengikuti langkahnya, mengisi uji wajib, dan menutup produksinya."
primary_role: produksi
related_roles: [teknisi-qc, gudang]
department: "Teknik & Layanan"
level: L1
category: daily_ops
modules: [clickerp_mrp_shopfloor, mrp, clickerp_quality]
menu_paths:
  - "Manufaktur ▸ Operasi ▸ Shop Floor"
  - "Manufaktur ▸ Operasi ▸ Order Produksi"
deep_links:
  - label: "Buka Shop Floor"
    url: "/odoo/action-clickerp_mrp_shopfloor.action_clickerp_shopfloor"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buka Order Produksi"
    url: "/odoo/manufacturing"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
tags: [shop floor, perakitan, bengkel, operator, work order, produksi]
required_permissions: [mrp.group_mrp_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Order di Shop Floor dengan saringan MO Siap menyala."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-SHF-01, FRIC-SHF-02]
key_buttons: []
evidence_files:
  - addons/clickerp_mrp_shopfloor/static/src/shopfloor.js
  - addons/clickerp_mrp_shopfloor/static/src/shopfloor.xml
  - addons/clickerp_mrp_shopfloor/models/workorder.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Operator perakitan |
| **Dibantu oleh** | Teknisi QC untuk uji akhirnya, Gudang untuk bahannya |
| **Dipakai saat** | Ada order produksi yang siap dikerjakan |
| **Yang harus sudah ada** | Order produksi yang sudah dikonfirmasi dan bahannya tersedia |
| **Hasil akhir** | Produksi ditutup dan barang jadinya masuk stok |

## 2. Skenario Lapangan

Urutan perakitannya ada di kertas yang ditempel di dinding. Waktunya dicatat di buku, dan uji akhirnya diingat-ingat.

Saat unitnya sudah dikemas, baru ketahuan uji wajibnya terlewat. Kemasannya dibuka lagi, dan tidak ada yang tahu berapa jam pengerjaannya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Manufaktur ▸ Operasi ▸ Shop Floor**. Bila muncul jendela **Aktifkan Work Center**, centang tempat kerja Anda, lalu klik **Konfirmasi**.
2. Pilih tab tempat kerjanya dan baca langkah di satu kartu.

Jangan menekan **Mulai** pada order yang bukan milik latihan Anda, karena waktunya langsung berjalan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Shop Floor**, lalu pilih nama Anda di panel kiri. Bila belum ada, klik **Edit Operator**, centang nama Anda, dan klik **Selesai**.
2. Pilih tab tempat kerjanya, lalu klik **Mulai** di kartu ordernya. Penghitung waktunya berjalan.
3. Buka langkah pertama dan kerjakan. Klik **Validasi** setelah selesai; layarnya langsung berpindah ke langkah berikutnya.
4. Isi hasil ukur atau foto pada langkah yang memintanya. Langkah yang tidak wajib boleh dilewati dengan **Lewati**.
5. Klik **Jeda** bila berhenti untuk istirahat, lalu **Mulai** lagi saat kembali.
6. Setelah semua langkah selesai, klik **Tandai Selesai**.
7. Buka tab **Ringkasan**. Order yang semua pekerjaannya selesai berstatus **Siap Ditutup**; klik **Tutup Produksi**.

> **Estafet ke Gudang:** setelah produksinya ditutup, barang jadinya bertambah di stok. Serahkan unitnya beserta nomor serinya bila ada.

## 5. Aturan & Guardrail di Balik Layar

- **Langkah wajib menahan Tandai Selesai.** Pesannya menyebut langkah mana yang tertinggal.
- **Waktu dicatat atas nama operator yang dipilih.** Ganti dulu operatornya bila yang mengerjakan berbeda orang.
- **Operator yang memakai PIN harus memasukkannya**, supaya waktu orang lain tidak terisi tanpa izin.
- **Saringan MO Siap menyembunyikan order yang bahannya belum lengkap.** Matikan bila ingin melihat semuanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Ordernya tidak tampil | Bahannya belum lengkap, jadi tersaring oleh **MO Siap** | Matikan saringannya. Bila benar kurang, hubungi Gudang |
| "Masih ada langkah wajib yang belum selesai/sesuai" | Ada uji atau foto yang terlewat | Buka langkah yang disebut dalam pesannya |
| Pesan "tidak ada di stok" saat mencatat nomor komponen | Salah ketik, atau barangnya belum diterima. Nomornya tetap tercatat sebagai nomor baru | Pindai nomornya, jangan diketik. Bila keliru, klik **Catat Lot**, **Lepas**, lalu catat yang benar |
| Mesin atau alat rusak di tengah kerja | Perlu perbaikan | Klik **Opsi**, lalu **Minta Perawatan**. Tulis nama alatnya di keterangan. Pakai **Blokir** bila tempat kerjanya tidak bisa dipakai |
| Hasilnya cacat | Bahan atau perakitannya bermasalah | Klik **Opsi**, lalu **Buat Peringatan Mutu** |
| Lupa menekan **Jeda** | Waktunya terus berjalan | Klik **Jeda** sekarang, lalu beri tahu supervisor supaya jamnya dibetulkan |

## 7. Checklist Selesai dengan Benar

- [ ] Order tidak lagi tampil di tab **Ringkasan**.
- [ ] Semua uji wajib diisi dari hasil sebenarnya, bukan perkiraan.
- [ ] Waktu tercatat atas nama orang yang mengerjakan.
