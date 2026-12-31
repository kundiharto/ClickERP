---
id: GDG-L2-01
title: "Barang datang sebagian, sisanya menyusul minggu depan"
summary: "Terima yang datang hari ini, dan biarkan sistem menyimpan sisanya sebagai penerimaan tersendiri yang tetap ditunggu."
primary_role: gudang
related_roles: [purchasing, finance]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [stock, clickerp_barcode]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
  - "Barcode"
deep_links:
  - label: "Buka Barcode"
    url: "/odoo/action-clickerp_barcode.action_barcode_app"
    required_permissions: [clickerp_barcode.group_barcode_user]
tags: [backorder, datang sebagian, sisa barang, penerimaan, kurang kirim]
required_permissions: [stock.group_stock_user, clickerp_barcode.group_barcode_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penerimaan berstatus Siap dengan jumlah lebih dari satu unit."
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_barcode/static/src/js/barcode_app.js
  - addons/clickerp_quality/models/integration.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Pembelian, untuk memastikan kapan sisanya datang |
| **Dipakai saat** | Jumlah yang datang kurang dari pesanan |
| **Yang harus sudah ada** | Penerimaan berstatus Siap |
| **Hasil akhir** | Yang datang masuk stok, dan sisanya tercatat sebagai penerimaan baru |

## 2. Skenario Lapangan

Sepuluh alat dipesan, enam yang datang. Sopir bilang sisanya minggu depan.

Petugas menerima sepuluh supaya cepat selesai. Sistem mengira stoknya lengkap, sales menjual empat unit yang belum ada, dan tidak ada yang menagih sisanya ke pemasok.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan**, lalu pilih yang berstatus **Siap**.
2. Lihat kolom **Permintaan** dan **Kuantitas** di tab **Operasi**. Selisih keduanya yang menjadi sisa.

Jangan menekan **Validasi** pada penerimaan yang bukan milik latihan Anda, karena stoknya langsung bertambah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Hitung barangnya, lalu cocokkan dengan surat jalan.
2. Buka penerimaannya. Di tab **Operasi**, ubah **Kuantitas** menjadi jumlah yang benar-benar datang.
3. Klik **Validasi**. Jendela **Buat Backorder?** terbuka karena jumlahnya kurang.
4. Pilih **Buat Backorder** bila sisanya masih akan dikirim. Pilih **Tidak Backorder** hanya bila pemasok memastikan sisanya tidak akan datang.
5. Catat nomor penerimaan sisanya. Nomornya tertulis di riwayat penerimaan yang baru Anda selesaikan.

> **Estafet ke Pembelian:** beri tahu berapa yang kurang dan kapan dijanjikan. Order pembeliannya menunjukkan baru diterima sebagian, dan jumlah yang diterima menjadi pembanding tagihan bagi Finance.

## 5. Aturan & Guardrail di Balik Layar

- **Backorder adalah penerimaan tersendiri.** Saat sisanya datang, buka penerimaan itu, bukan membuat yang baru.
- **Memilih Tidak Backorder menghentikan penantian.** Sisanya tidak akan muncul lagi di daftar Gudang.
- **Lewat pemindai barcode hasilnya sama.** Pilihannya bernama **Buat backorder** dan **Tanpa backorder**. Caranya ada di [Terima kiriman pemasok dengan memindai barcode](/help/GDG-L1-01).
- **Pemeriksaan mutu wajib tetap harus diisi dulu**, walaupun yang datang hanya sebagian. Di Barcode, isiannya terbuka sendiri saat **Validasi** diklik. Caranya ada di [Periksa alat datang sebelum masuk stok](/help/QCK-L1-01).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Jendela **Buat Backorder?** tidak muncul | **Kuantitas** belum diubah, jadi sistem mengira semuanya datang | Jangan lanjutkan. Bila terlanjur, hubungi Pembelian untuk membuat retur atas jumlah yang tidak ada |
| Salah memilih **Tidak Backorder** | Terburu-buru | Beri tahu Pembelian supaya sisanya dipesan ulang atau ditagih ke pemasok |
| Sisanya datang, tetapi penerimaannya tidak ditemukan | Dicari dengan nomor lama | Cari dengan nomor order pembeliannya |
| Sisanya datang bertahap lagi | Pemasok mengirim sedikit-sedikit | Ulangi langkah yang sama pada backorder-nya |
| Barang yang datang tidak sesuai pesanan | Salah kirim | Jangan divalidasi. Hubungi Pembelian lebih dulu |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah yang masuk stok sama dengan hitungan di tangan.
- [ ] Sisanya punya penerimaan sendiri berstatus **Siap** atau **Menunggu**.
- [ ] Pembelian tahu jumlah yang kurang dan tanggal janjinya.
