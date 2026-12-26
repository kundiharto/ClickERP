---
id: GDG-L1-01
title: "Terima kiriman pemasok dengan memindai barcode"
summary: "Pindai barang yang benar-benar datang, selesaikan pemeriksaan mutunya, lalu catat kekurangannya sebagai backorder."
primary_role: gudang
related_roles: [purchasing]
department: "Pembelian & Gudang"
level: L1
category: daily_ops
modules: [stock, clickerp_barcode]
menu_paths:
  - "Barcode"
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
deep_links:
  - label: "Buka Barcode"
    url: "/odoo/action-clickerp_barcode.action_barcode_app"
    required_permissions: [clickerp_barcode.group_barcode_user]
tags: [penerimaan, barcode, pindai, scan, backorder, stok, nomor seri]
required_permissions: [clickerp_barcode.group_barcode_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Kartu Penerimaan di Barcode yang angka siapnya lebih dari nol."
last_verified_at: "2026-12-26"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-SCAN-01, FRIC-SCAN-02]
key_buttons: []
evidence_files:
  - addons/clickerp_barcode/static/src/js/barcode_app.js
  - addons/clickerp_barcode/models/service.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Pembelian, bila barangnya berbeda dari pesanan |
| **Dipakai saat** | Kiriman pemasok tiba di gudang |
| **Yang harus sudah ada** | Pesanan pembelian yang sudah dikonfirmasi dan barcode di barangnya |
| **Hasil akhir** | Penerimaan berstatus Selesai dan stok bertambah sesuai barang yang benar-benar datang |

## 2. Skenario Lapangan

Tiga kardus alat ukur datang menjelang jam pulang. Petugas menghitungnya di kertas, lalu mengetiknya besok pagi.

Dua tipe caliper hanya beda satu huruf di belakang. Yang diketik tipe yang salah, dan stoknya baru ketahuan tertukar saat pelanggan menerima barang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Barcode**, lalu kartu penerimaan yang angka **siap**-nya lebih dari nol.
2. Tanpa alat pemindai pun bisa: ketik kode barang di kolom bawah, lalu tekan Enter.

Jangan menekan **Validasi** pada penerimaan yang bukan milik latihan Anda, karena stoknya langsung bertambah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Barcode**, lalu pindai nomor penerimaannya. Bisa juga lewat kartu penerimaan, lalu pilih dari daftar.
2. Pindai barang satu per satu. Setiap pindaian menambah satu unit.
3. Untuk barang bernomor seri, pindai nomor serinya setelah barangnya.
4. Untuk barang yang banyak dan sama, ketuk barisnya, ketik jumlahnya, lalu klik **Simpan**.
5. Cocokkan jumlahnya dengan surat jalan.
6. Selesaikan pemeriksaan mutunya bila ada. Buka penerimaan yang sama di **Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan**, klik **Mutu Tertunda**, buka barisnya, lalu pilih **Lulus** atau **Gagal**.
7. Kembali ke **Barcode** dan klik **Validasi**. Bila barangnya kurang, pilih **Buat backorder** supaya sisanya tetap ditunggu, atau **Tanpa backorder** bila sisanya tidak akan dikirim.

> **Estafet ke Finance:** jumlah yang Anda terima menjadi pembanding tagihan pemasok. Tidak perlu mengirim catatan terpisah; Finance melihatnya di tagihannya.

## 5. Aturan & Guardrail di Balik Layar

- **Pindaian pertama mengganti jumlah rencana menjadi 1.** Yang tercatat adalah barang yang Anda pegang, bukan yang dipesan.
- **Nomor seri yang sama tidak bisa dipindai dua kali** dalam satu penerimaan.
- **Barang di luar pesanan diberi tanda peringatan**, karena bisa jadi salah kirim.
- **Barang yang wajib diperiksa menahan Validasi** sampai pemeriksaannya diisi. Rinciannya ada di [Periksa alat datang sebelum masuk stok](/help/QCK-L1-01).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Kode … tidak dikenal", lalu tulisannya hilang | Barcodenya belum tercatat di produk | Klik **Produk** dan cari namanya. Setelah itu minta Pembelian mencatat barcodenya |
| "Pemeriksaan mutu wajib yang belum dilakukan" | Pemeriksaannya diisi di layar lain, bukan di Barcode | Kerjakan langkah 6. Pindaian Anda tidak hilang |
| "Nomor serial hanya boleh berjumlah 1" | Jumlahnya diketik untuk barang bernomor seri | Pindai nomor serinya satu per satu |
| "Serial … sudah dipindai pada dokumen ini" | Barang yang sama terpindai dua kali | Lanjutkan ke barang berikutnya |
| Penerimaannya tidak ada di daftar | Pesanannya belum dikonfirmasi | Minta Pembelian memeriksa pesanannya |
| Salah pindai | Barang lain ikut terpindai | Ketuk barisnya, lalu klik **−1** atau **Hapus baris** |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah setiap barang sama dengan yang dihitung di tangan, bukan hanya surat jalan.
- [ ] Setiap barang bernomor seri punya nomornya.
- [ ] Penerimaan berstatus **Selesai**, dan kekurangannya punya backorder bila masih akan dikirim.
