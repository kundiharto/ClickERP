---
id: GDG-L1-01
title: "Terima kiriman pemasok dengan memindai barcode"
summary: "Pindai barang yang benar-benar datang, selesaikan pemeriksaan mutunya, lalu catat kekurangannya sebagai backorder."
primary_role: gudang
related_roles: [purchasing]
department: "Pembelian & Gudang"
level: L1
category: daily_ops
modules: [stock, clickerp_barcode, clickerp_barcode_quality]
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
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_barcode/static/src/js/barcode_app.js
  - addons/clickerp_barcode/models/service.py
  - addons/clickerp_barcode_quality/models/service.py
  - addons/clickerp_barcode_quality/static/src/scan_quality.xml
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

1. Buka **Barcode**, lalu pindai nomor penerimaannya. Bisa juga lewat kartu penerimaan, lalu pilih dari daftar. Bila Pembelian sudah membuat packing list, pindai nomor packing list atau resinya; semua PO di dalamnya terbuka sekaligus.
2. Pindai barang satu per satu. Setiap pindaian menambah satu unit.
3. Bila layarnya meminta nomor seri, pindai nomornya setelah barangnya.
4. Untuk barang yang banyak dan sama, ketuk barisnya, ketik jumlahnya, lalu klik **Simpan**.
5. Cocokkan jumlahnya dengan surat jalan.
6. Klik **Validasi**. Bila ada pemeriksaan mutu yang wajib, daftarnya langsung tampil di layar yang sama. Lakukan ujinya, lalu pilih **Lulus** atau **Gagal**, atau ketik hasil ukurnya lalu klik **Simpan**. Setelah semuanya terisi, validasinya berlanjut sendiri. Bila ada yang gagal, isi jumlah yang gagal, lalu klik **Masukkan Karantina**.
7. Bila barangnya kurang, pilih **Buat backorder** supaya sisanya tetap ditunggu, atau **Tanpa backorder** bila sisanya tidak akan dikirim.

> **Estafet ke Finance:** jumlah yang Anda terima menjadi pembanding tagihan pemasok. Tidak perlu mengirim catatan terpisah; Finance melihatnya di tagihannya.

## 5. Aturan & Guardrail di Balik Layar

- **Pindaian pertama mengganti jumlah rencana menjadi 1.** Yang tercatat adalah barang yang Anda pegang, bukan yang dipesan.
- **Nomor seri yang sama tidak bisa dipindai dua kali** dalam satu penerimaan.
- **Barang di luar pesanan diberi tanda peringatan**, karena bisa jadi salah kirim.
- **Kode yang tidak dikenal tetap tertulis di layar** sampai pindaian berikutnya. **Minta Didaftarkan** membuat tugas untuk orang yang boleh mengubah produk, dan kode yang sama tidak diminta dua kali.
- **Barang yang wajib diperiksa menahan Validasi** sampai pemeriksaannya diisi. Tombol **Isi Pemeriksaan** di atas layar juga membukanya kapan saja. Rinciannya ada di [Periksa alat datang sebelum masuk stok](/help/QCK-L1-01).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Kode … tidak dikenal" | Barcodenya belum tercatat di produk | Klik **Minta Didaftarkan**, lalu lanjutkan dengan **Produk** dan cari namanya |
| Salah memilih **Lulus** atau **Gagal** | Terburu-buru | Selama belum divalidasi, klik **Pemeriksaan** di atas layar, lalu **Periksa Ulang** di barisnya |
| "Nomor serial hanya boleh berjumlah 1" | Jumlahnya diketik untuk barang bernomor seri | Pindai nomor serinya satu per satu |
| "Serial … sudah dipindai pada dokumen ini" | Barang yang sama terpindai dua kali | Lanjutkan ke barang berikutnya |
| Penerimaannya tidak ada di daftar | Pesanannya belum dikonfirmasi | Minta Pembelian memeriksa pesanannya |
| Salah pindai | Barang lain ikut terpindai | Ketuk barisnya, lalu klik **−1** atau **Hapus baris** |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah setiap barang sama dengan yang dihitung di tangan, bukan hanya surat jalan.
- [ ] Setiap barang yang diminta nomor serinya sudah punya nomor.
- [ ] Penerimaan berstatus **Selesai**, dan kekurangannya punya backorder bila masih akan dikirim.
