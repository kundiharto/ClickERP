---
id: GDG-L2-02
title: "Memindahkan barang antar rak atau gudang dengan catatan"
summary: "Lokasi di layar sama dengan tempat barangnya, sehingga pengambilan berikutnya tidak perlu mencari."
primary_role: gudang
related_roles: [admin-sales-cs, teknisi-qc]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [stock]
menu_paths:
  - "Inventaris ▸ Produk ▸ Produk"
  - "Inventaris ▸ Konfigurasi ▸ Pengaturan"
deep_links:
  - label: "Buka Produk"
    url: "/odoo/action-stock.product_template_action_product"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Buka Pengaturan Inventaris"
    url: "/odoo/action-stock.action_stock_config_settings"
    required_permissions: [base.group_system]
tags: [pindah barang, pindah rak, transfer internal, antar gudang, lokasi stok, unit demo]
required_permissions: [stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Barang yang tersimpan di lebih dari satu rak."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - docs/barcode.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Administrator, yang menyalakannya sekali |
| **Dipakai saat** | Barang dipindah ke rak lain, ke ruang pamer, atau ke gudang lain |
| **Yang harus sudah ada** | Fitur lokasi penyimpanan yang sudah dinyalakan, dan nama lokasi tujuannya |
| **Hasil akhir** | Jumlah di tiap lokasi sesuai dengan keadaan fisiknya |

## 2. Skenario Lapangan

Alat laboratorium dipindah ke rak lain supaya lebih rapi. Orang yang memindahkannya libur keesokan harinya.

Pengiriman pagi itu tertunda satu jam karena barangnya dicari di rak yang lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk**, pilih satu barang, lalu klik jumlah stok di atasnya untuk melihat jumlahnya di tiap lokasi.
2. Lihat juga apakah ada menu **Internal** di **Inventaris ▸ Operasi**. Bila belum ada, fiturnya belum dinyalakan.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sekali di awal:** administrator membuka **Pengaturan** Inventaris, menyalakan **Lokasi Penyimpanan**, lalu menyimpan. Setelah itu muncul menu **Internal** di **Operasi ▸ Transfer**.
2. Buka **Internal ▸ Baru**. Pilih lokasi asal dan tujuannya.
3. Masukkan barang dan jumlahnya. Untuk barang bernomor seri, pilih nomor yang benar-benar dipindah.
4. Klik konfirmasi, pindahkan barangnya, lalu klik **Validasi**. **Kerjakan pada saat yang sama**, jangan ditunda sampai sore.
5. **Antar gudang yang berjauhan:** buat gudang kedua lebih dulu, lalu pakai transfer dengan dua langkah, yaitu dikirim dan diterima.

> **Estafet ke penerima:** untuk gudang lain, kirim nomor transfernya. Penerima menghitung dulu sebelum mengonfirmasi.

6. Buka lagi barangnya di **Produk**, lalu pastikan jumlahnya sudah berpindah.

## 5. Aturan & Guardrail di Balik Layar

- **Memindahkan tidak mengubah jumlah total dan nilai stok.**
- **Barang di lokasi tujuan tetap bisa dijual,** kecuali lokasinya dikecualikan, misalnya karantina mutu.
- **Lokasi unit demo hanya menandai tempatnya.** Aplikasi belum mencatat siapa yang meminjam dan kapan harus kembali.
- **Jangan memakai penyesuaian stok untuk memindahkan.** Itu tercatat sebagai kehilangan di satu tempat dan temuan di tempat lain.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menu **Internal** tidak ada | Fitur lokasinya belum dinyalakan | Minta administrator mengerjakan langkah 1 |
| Jumlahnya tidak cukup di lokasi asal | Pemindahan sebelumnya tidak dicatat | Hitung kedua lokasi, lalu ikuti [opname](/help/GDG-L4-01) |
| Barangnya sudah dipesan untuk pengiriman | Stoknya sudah dicadangkan | Selesaikan pengirimannya dulu, atau lepaskan cadangannya |
| Salah lokasi tujuan | Sudah divalidasi | Buat transfer balik, jangan mengubah yang sudah selesai |

## 7. Checklist Selesai dengan Benar

- [ ] Barangnya ada di lokasi yang tertulis di layar.
- [ ] Tidak ada transfer internal yang masih menggantung.
