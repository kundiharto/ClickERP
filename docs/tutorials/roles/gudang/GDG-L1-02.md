---
id: GDG-L1-02
title: "Siapkan dan kirim barang pesanan beserta surat jalannya"
summary: "Ambil barang yang benar, kirim sejumlah yang ada, dan bawa surat jalan yang sama dengan isinya."
primary_role: gudang
related_roles: [admin-sales-cs, sales-b2b]
department: "Pembelian & Gudang"
level: L1
category: daily_ops
modules: [stock, clickerp_barcode, clickerp_order_confirm, clickerp_sale_control]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Pengiriman"
  - "Barcode"
deep_links:
  - label: "Buka Pengiriman"
    url: "/odoo/action-stock.method_action_picking_tree_outgoing"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Buka Barcode"
    url: "/odoo/action-clickerp_barcode.action_barcode_app"
    required_permissions: [clickerp_barcode.group_barcode_user]
tags: [kirim barang, surat jalan, pengiriman, ekspedisi, resi, kemas, kirim sebagian]
required_permissions: [stock.group_stock_user, clickerp_barcode.group_barcode_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengiriman berstatus Siap. Urutkan menurut tanggal terjadwalnya."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_order_confirm/models/picking.py
  - addons/clickerp_sale_control/models/delivery.py
  - addons/clickerp_quality/models/integration.py
  - addons/clickerp_barcode/static/src/js/barcode_app.js
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Admin Penjualan, bila uang mukanya belum masuk |
| **Dipakai saat** | Ada pengiriman berstatus **Siap** |
| **Yang harus sudah ada** | Pesanan yang sudah dikonfirmasi dan stoknya cukup |
| **Hasil akhir** | Stok berkurang sejumlah yang berangkat, dan surat jalannya ikut barang |

## 2. Skenario Lapangan

Sopir ekspedisi sudah menunggu. Petugas mengambil barang dari ingatan, menulis surat jalan dengan tangan, lalu berniat mencatatnya di sistem nanti sore.

Sorenya lupa. Sales masih melihat barang itu siap dijual, dan pelanggan menerima dua unit padahal suratnya tertulis tiga.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Inventaris ▸ Operasi ▸ Transfer ▸ Pengiriman**, lalu pilih satu yang berstatus **Siap**.
2. Bandingkan kolom **Permintaan** dan **Kuantitas**, lalu baca alamat yang dibekukan di bagian bawah.
3. Klik **Cetak** untuk melihat bentuk surat jalannya.

Jangan menekan **Validasi** pada pengiriman yang bukan milik latihan Anda, karena stoknya langsung berkurang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka pengirimannya. Baca barang, jumlah, alamat, dan **Ekspedisi**-nya.
2. Ada pita kuning tentang uang muka? Tanyakan ke Penjualan sebelum barangnya berangkat. Tanpa pita itu, langsung lanjut.
3. Ambil barangnya, lalu cocokkan kode produk dan nomor serinya dengan layar. Dengan pemindai, buka nomor pengirimannya di **Barcode** dan pindai setiap barang.
4. Bila yang siap kurang dari pesanan, ubah **Kuantitas** menjadi jumlah yang benar-benar dikirim.
5. Klik **Validasi**. Bila jumlahnya kurang, pilih **Buat Backorder** supaya sisanya tetap ditunggu.
6. Klik **Cetak**, lalu masukkan surat jalannya ke paket. Setelah diserahkan ke ekspedisi, isi **Nomor Resi**.

> **Estafet ke Penjualan:** resinya langsung terbaca di pesanannya, jadi sales bisa mengabari pelanggan tanpa bertanya.

> **Estafet ke Keuangan:** barang yang sudah divalidasi langsung bisa difakturkan dari pesanannya.

## 5. Aturan & Guardrail di Balik Layar

- **Ekspedisinya pilihan yang disetujui pelanggan.** Menggantinya lewat sales, bukan di pengiriman.
- **Uang muka yang belum diterima selalu diberi tahu.** Bila perusahaan memilih menahannya, **Validasi** baru bisa setelah uangnya masuk, atau lewat **Kirim Tanpa DP** dengan alasan yang tercatat di pesanan.
- **Stok baru berkurang setelah Validasi.** Sebelum itu barangnya hanya dipesan untuk pelanggan ini.
- **Alamatnya dibekukan saat pesanan dikonfirmasi.** Perubahan alamat di kontak sesudahnya tidak ikut, jadi pindah alamat harus lewat sales.
- **Pemeriksaan mutu wajib menahan Validasi** sampai hasilnya diisi.
- **Backorder adalah pengiriman tersendiri.** Sisanya dikirim dari dokumen itu, bukan membuat yang baru.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Statusnya **Menunggu** | Stoknya belum cukup atau sudah dipesan untuk pelanggan lain | Tanyakan perkiraan datangnya ke Pembelian. Jangan mengambil jatah pesanan lain |
| Perlu daftar pengambilan, bukan surat jalan | Tombol **Cetak** mencetak surat jalan | Klik tanda titik tiga di samping nomornya, lalu **Cetak ▸ Operasi Picking** |
| "Pengiriman ditahan karena uang muka pelanggan belum diterima" | Perusahaan menahan pengiriman sebelum DP masuk | Hubungi Keuangan. **Kirim Tanpa DP** hanya bila buktinya sudah dilihat |
| Ekspedisinya kosong | Sales belum memilihnya di pesanan | Minta sales mengisinya; pengirimannya ikut terisi |
| Barangnya terlanjur berangkat, belum divalidasi | Dicatat belakangan | Validasi hari itu juga dengan jumlah yang benar |
| Salah jumlah setelah divalidasi | **Kuantitas** tidak diubah | Ikuti [salah kirim ke pelanggan](/help/GDG-L3-04) |
| Alamatnya berbeda dari permintaan pelanggan | Pelanggan pindah alamat setelah pesanan dikonfirmasi | Tahan barangnya, lalu minta sales membetulkan pesanannya |

## 7. Checklist Selesai dengan Benar

- [ ] Pengirimannya berstatus **Selesai**, dan jumlahnya sama dengan isi paket.
- [ ] Surat jalan ikut di dalam paket.
- [ ] **Nomor Resi** terisi.
