---
id: PRD-L3-01
title: "Bahan kurang atau alat kerja rusak di tengah produksi"
summary: "Catat hambatan saat itu juga di Shop Floor, minta perbaikan alat kerja, dan beri tahu perencana sebelum tenggatnya lewat."
primary_role: produksi
related_roles: [purchasing, gudang]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [clickerp_mrp_shopfloor, maintenance, clickerp_mrp_panel]
menu_paths:
  - "Manufaktur ▸ Operasi ▸ Shop Floor"
  - "Manufaktur ▸ Laporan ▸ Panel Kontrol"
  - "Maintenance ▸ Maintenance ▸ Permintaan Maintenance"
deep_links:
  - label: "Buka Shop Floor"
    url: "/odoo/action-clickerp_mrp_shopfloor.action_clickerp_shopfloor"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buka Panel Kontrol"
    url: "/odoo/action-clickerp_mrp_panel.action_clickerp_mrp_panel"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buat permintaan perawatan"
    url: "/odoo/maintenance-requests"
    required_permissions: [base.group_user, maintenance.group_equipment_manager]
tags: [shop floor, bahan kurang, mesin rusak, hambatan, perawatan]
required_permissions: [mrp.group_mrp_user, stock.group_stock_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Order produksi yang sudah dikonfirmasi dan memuat work order. Bila tidak ada, buat satu untuk jumlah kecil."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Blokir", "Opsi"]
evidence_files:
  - addons/clickerp_mrp_shopfloor/models/workorder.py
  - addons/clickerp_mrp_shopfloor/static/src/shopfloor.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Supervisor Produksi | Mencatat hambatan dan melanjutkan pekerjaan |
| Staf Gudang | Mencari bahan pengganti atau sisa di gudang |
| Staf Pembelian | Mempercepat bahan yang kurang |
| Manajer Produksi | Mengatur ulang jadwal |

**Dipakai saat** pekerjaan berhenti karena bahan habis atau alat kerja rusak. **Hasil akhirnya** penyebabnya tercatat, orang yang tepat bergerak, dan waktu berhentinya tidak dihitung sebagai waktu kerja.

## 2. Skenario Lapangan

Perakitan berhenti jam sepuluh karena sensornya kurang dua. Operator menunggu sambil mengerjakan hal lain.

Perencana mengira pekerjaannya berjalan. Keesokan harinya pelanggan menelepon, dan baru saat itu semua orang tahu bahannya belum dipesan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Minta Manajer Produksi membuat order produksi kecil yang memuat work order, lalu mengonfirmasinya.
2. Buka **Manufaktur ▸ Operasi ▸ Shop Floor** dan mulai pekerjaannya.
3. Catat hambatan latihan, lalu lepaskan lagi supaya pusat kerjanya tidak tertinggal dalam keadaan terblokir.

## 4. Langkah Penyelesaian & Titik Estafet

**Supervisor Produksi**

1. Di **Shop Floor**, buka tab tempat kerjanya. Di kartu pekerjaannya, klik **Opsi**, lalu **Blokir**.
2. Pilih alasannya, misalnya **Ketersediaan Material** atau **Kegagalan Peralatan**. Tulis bahan yang kurang beserta jumlahnya, atau gejala alatnya, lalu klik **Kirim**.
3. **Bila alat rusak:** pakai **Opsi ▸ Minta Perawatan** saja, tanpa langkah 1 dan 2. Pilih alatnya, tulis gejalanya, dan lampirkan foto bila membantu. Centang **Alat tidak dapat dipakai, blokir juga pusat kerjanya** bila pekerjaannya terhenti, lalu klik **Kirim**.

> **Estafet ke petugas perawatan:** permintaannya masuk ke petugas alat itu. Untuk alat yang menghentikan produksi, telepon juga.

4. **Bila bahan kurang:** beri tahu Gudang nama bahan, jumlah, dan nomor order produksinya.

> **Estafet ke Gudang:** periksa dulu sisa di lokasi lain sebelum meminta pembelian.

**Staf Gudang**

5. Bila bahannya memang tidak ada, teruskan ke Pembelian dengan tanggal dibutuhkannya.

> **Estafet ke Pembelian:** jawab dengan tanggal datang, bukan "segera".

**Manajer Produksi**

6. Buka **Panel Kontrol**. Lihat order yang lewat tenggat, yang menunggu bahan, dan pusat kerja yang terhambat. Geser jadwalnya bila perlu, lalu kabari sales.

**Supervisor Produksi**

7. Setelah masalahnya selesai, klik **Buka blokir** di kartu yang sama, lalu klik **Mulai**.

## 5. Aturan & Guardrail di Balik Layar

- **Alasan wajib dipilih.** Laporan produksi memakainya untuk membedakan mesin rusak dari bahan yang terlambat.
- **Blokir berlaku untuk pusat kerjanya**, bukan hanya satu pekerjaan. Pekerjaan lain di tempat yang sama ikut terlihat terhambat.
- **Satu alat, satu permintaan.** Bila permintaan untuk alat itu masih terbuka, keterangan Anda ditambahkan ke sana. Nama permintaannya tampil di jendelanya sebelum dikirim.
- **Daftar alat mengikuti isian Pusat Kerja** di data peralatannya. Bila alatnya hanya satu, langsung terpilih.
- **Memblokir tidak mengirim pesan ke siapa pun.** Manajer melihatnya di Panel Kontrol, jadi estafetnya tetap dikerjakan orang.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Alatnya tidak ada di pilihan **Minta Perawatan** | **Pusat Kerja** di data peralatannya masih kosong | Kirim saja dengan menyebut nama alatnya di keterangan. Minta pengelola peralatan mengisi pusat kerjanya |
| Pusat kerja tetap terblokir setelah alatnya beres | Blokirnya lupa dilepas | Klik **Buka blokir** di kartu yang mencatat hambatannya |
| Order yang bahannya kurang tidak tampil di **Ringkasan** | Saringan **MO Siap** menyala sejak awal | Hapus saringannya di kotak pencarian, atau buka tab tempat kerjanya |
| Pekerjaan berjalan padahal masih terblokir | **Mulai** diklik sebelum blokir dilepas | Lepaskan blokirnya, supaya catatan waktunya benar |
| Bahan pengganti tersedia | Resepnya menyebut bahan lain | Minta keputusan Manajer Produksi sebelum memakainya |

## 7. Checklist Selesai dengan Benar

- [ ] Hambatannya tercatat dengan alasan dan keterangan yang bisa ditindaklanjuti.
- [ ] Ada satu orang yang memegang janji tanggal untuk bahan atau perbaikannya.
- [ ] Setelah selesai, pusat kerjanya tidak lagi terblokir.
