---
id: ITM-L3-06
title: "Listrik, internet, atau server mati: tetap melayani, lalu susulkan datanya"
summary: "Tentukan apa yang boleh jalan di kertas, siapa yang menghidupkan lagi, dan bagaimana mencatatnya tanpa dobel."
primary_role: it-markom
related_roles: [gudang, admin-sales-cs, finance]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [base]
menu_paths:
  - "Ringkasan"
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Pengiriman"
deep_links:
  - label: "Buka Ringkasan"
    url: "/odoo/ringkasan"
    required_permissions: [base.group_user]
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Pengiriman"
    url: "/odoo/action-stock.method_action_picking_tree_outgoing"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
tags: [server mati, internet mati, listrik padam, gangguan, darurat, manual, offline]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - docs/INSTALASI.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Semua bagian, dipandu satu koordinator |
| **Dibantu oleh** | Pengelola server |
| **Dipakai saat** | Aplikasinya tidak bisa dibuka lebih dari lima menit |
| **Yang harus sudah ada** | Buku catatan darurat di tiap bagian, dan nomor pengelola server |
| **Hasil akhir** | Pelanggan tetap terlayani, dan semua catatan kertas sudah masuk tepat satu kali |

## 2. Skenario Lapangan

Listrik kantor padam jam sepuluh pagi. Listriknya kembali setengah jam kemudian, tetapi aplikasinya tetap tidak bisa dibuka.

Gudang mengirim barang dengan catatan kertas. Sorenya, dua orang memasukkan pengiriman yang sama.

## 3. Latihan Langsung di Data Sandbox 2026

Tidak ada latihan di data. Lakukan latihannya di meja: tanyakan ke tiap bagian, "kalau aplikasinya mati sekarang, Anda menulis di mana, dan siapa yang Anda telepon?"

## 4. Langkah Penyelesaian & Titik Estafet

1. **Pastikan masalahnya.** Buka situs lain. Bila situs lain juga mati, masalahnya internet Anda. Bila hanya aplikasi ini, masalahnya di server.
2. **Jangan menutup halaman yang sedang diisi.** Selama halamannya terbuka, tulisannya masih ada. Salin yang penting ke catatan.
3. Satu orang menghubungi pengelola server dan mengumumkan keadaannya. Yang lain tidak perlu ikut menelepon.
4. Selama mati, catat di kertas bernomor urut: jam, pelanggan, barang, jumlah, dan nama Anda. **Yang boleh jalan:** menerima pesanan dan mengirim barang yang surat jalannya sudah tercetak. **Yang ditunda:** pembayaran ke pemasok, perubahan harga, dan janji stok.

> **Estafet ke pengelola server:** pastikan komputer servernya menyala. Database dan aplikasinya menyusul sendiri dalam beberapa menit. Bila tidak, perintah untuk memeriksanya ada di petunjuk pemasangan. Jangan memasang ulang atau menghapus apa pun.

5. Setelah hidup, buka dokumen terakhir sebelum mati dan periksa isinya.
6. **Satu orang per bagian** memasukkan catatan kertasnya, dengan tanggal kejadian yang sebenarnya. Tulis nomor dokumennya di kertas itu, lalu coret.
7. Koordinator mengumpulkan semua kertasnya dan memastikan semuanya sudah dicoret.

## 5. Aturan & Guardrail di Balik Layar

- **Yang belum disimpan bisa hilang.** Yang sudah tersimpan aman di server.
- **Nomor dokumen dibuat aplikasi.** Jangan mengarang nomor faktur atau surat jalan di kertas.
- **Setelah listrik padam, server hidup lagi sendiri** begitu komputernya menyala. Ini berlaku bila sudah dipasang menurut petunjuk pemasangan; pastikan pengelolanya tahu.
- **Cadangan data harus disimpan di luar komputer server** dan pernah dicoba dipulihkan. Cadangan yang belum pernah dicoba belum bisa diandalkan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Hanya satu komputer yang tidak bisa membuka | Masalah di komputer itu | Coba dari HP dengan internet lain |
| Mati lagi setiap servernya ditinggal | Komputernya tidur | Pengelola mematikan mode tidurnya. Caranya ditulis oleh alat pemeriksa di petunjuk pemasangan |
| Aplikasinya terbuka tetapi sangat lambat | Server sedang memulihkan diri | Tunggu beberapa menit. Jangan mengklik tombol simpan berulang kali |
| Ragu apakah dokumennya sempat tersimpan | Mati tepat saat menyimpan | Cari dulu sebelum membuat lagi |
| Datanya rusak atau hilang | Gangguan yang berat | Hentikan semua input. Pengelola memulihkan dari cadangan terakhir, lalu semua orang mengulang catatan setelah jam itu |

## 7. Checklist Selesai dengan Benar

- [ ] Semua kertas catatan sudah bernomor dokumen dan dicoret.
- [ ] Tidak ada pesanan atau pengiriman yang tercatat dua kali.
- [ ] Penyebabnya dan lamanya sudah dicatat pengelola server.
