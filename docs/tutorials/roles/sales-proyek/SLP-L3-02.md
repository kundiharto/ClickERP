---
id: SLP-L3-02
title: "Sewa alat ukur per hari dengan deposit dan jadwal kembali"
summary: "Pilih alat dan tanggalnya di penawaran. Bentrok langsung terlihat, tanggal kembali diingatkan, dan depositnya dicatat sebagai titipan."
primary_role: sales-proyek
related_roles: [gudang, teknisi-qc, finance]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_rental, sale, maintenance, clickerp_money_control]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Sewa Alat ▸ Kalender Sewa"
  - "Penjualan ▸ Sewa Alat ▸ Alat dan Tarif"
  - "Inventaris ▸ Operasi ▸ Sewa Alat"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Kalender Sewa"
    url: "/odoo/kalender-sewa"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman, account.group_account_invoice]
tags: [sewa, deposit, jadwal kembali, terlambat]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Belum ada alat sewa di data latihan. Tandai satu alat di Alat dan Tarif lebih dulu."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 3
automation_potential: partial
friction_refs: [FRIC-RNT-01]
key_buttons: ["Serahkan", "Terima Kembali", "Perpanjang", "Kembalikan Deposit"]
evidence_files:
  - addons/clickerp_rental/models/rental.py
  - addons/clickerp_rental/models/deposit.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Menambah sewa di penawaran, memperpanjang, dan memutuskan hari tambahan |
| Gudang | Menyerahkan alat dan menerimanya kembali, dengan foto |
| Finance | Mencatat deposit masuk dan mengembalikannya |
| Manajer Penjualan | Mengisi tarif alat dan aturan sewanya |

**Dipakai saat** pelanggan ingin menyewa alat, bukan membelinya. **Hasil akhirnya** alat kembali tepat waktu, sewanya tertagih, dan depositnya dikembalikan.

## 2. Skenario Lapangan

Sebuah kontraktor menyewa alat ukur ketebalan selama lima hari. Alatnya kembali tiga hari terlambat, padahal sudah dijanjikan ke penyewa lain. Kini tanggal yang sudah terpakai tidak bisa dipesan lagi, dan keterlambatannya terlihat sebelum penyewa berikutnya datang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Data latihan belum punya alat sewa. Minta Manajer Penjualan menandai satu alat dulu, seperti di **Persiapan sekali saja**.
2. Buat penawaran untuk satu pelanggan, klik **Tambah Sewa**, lalu pilih alat itu untuk lima hari. Konfirmasi pesanannya.
3. Buat penawaran kedua dengan alat dan tanggal yang sama. Lihat peringatannya, lalu klik **Pakai Tanggal Itu**.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali saja**

- **Manajer Penjualan** membuka **Penjualan ▸ Sewa Alat ▸ Alat dan Tarif** lalu mengisi tarif per hari pada alat yang disewakan. **Disewakan** menyala sendiri. Tarif per minggu dan deposit boleh kosong.
- Bila alatnya belum ada di daftar itu, pengelola perawatan menambahkannya di **Maintenance ▸ Peralatan**.

**Setiap ada sewa**

1. **Sales:** di penawaran, klik **Tambah Sewa** di bawah daftar barang. Pilih alat, tanggal keluar, dan tanggal kembali. Harga dan depositnya terisi sendiri. Setelah pelanggan setuju, konfirmasi seperti biasa.

> **Estafet ke Gudang:** jadwalnya muncul sendiri di **Inventaris ▸ Operasi ▸ Sewa Alat**. Tidak perlu surat jalan.

2. **Gudang:** foto alat dan kelengkapannya, lalu klik **Serahkan**.
3. **Gudang:** saat alatnya datang, bandingkan dengan foto waktu keluar. Klik **Terima Kembali**, lalu lampirkan foto dan catatannya.

**Bila ada deposit**

- **Finance** membuka sewanya dan mengklik **Catat Deposit Masuk**. Yang masuk lewat bank tetap dicocokkan dengan mutasinya di Rekonsiliasi.
- Setelah alatnya kembali, **Finance** mengklik **Kembalikan Deposit**. Transfernya berjalan lewat pengajuan pengembalian. Deposit tunai langsung menjadi pembayaran keluar.

**Bila waktunya berubah**

- **Diperpanjang:** sales membuka sewanya dan mengklik **Perpanjang**. Selisih harganya menjadi baris baru di pesanan.
- **Terlambat:** sales memilih **Tagihkan Hari Tambahan**, atau **Tidak Ditagih** dengan alasan.

## 5. Aturan & Guardrail di Balik Layar

- **Satu alat hanya untuk satu penyewa pada satu tanggal.** Penawaran yang bentrok masih bisa dibuat, tetapi tidak bisa dikonfirmasi.
- **Alat yang belum kembali tetap dianggap terpakai**, walau tanggal kembalinya sudah lewat.
- **Deposit adalah titipan, bukan penjualan.** Jumlahnya tertulis di uraian baris sewa, tetapi tidak masuk total pesanan, omzet, atau komisi.
- **Sales diingatkan sehari sebelum tanggal kembali, lalu setiap hari bila lewat.**
- **Biaya terlambat hanya diusulkan.** Tidak ada yang masuk ke pesanan sebelum sales memutuskan.
- **Kalibrasi yang habis selama disewa diperingatkan**, tetapi tidak ditahan.
- Cara menghitung hari, biaya terlambat, jeda antar sewa, wajib foto, dan penahanan sebelum deposit masuk diatur di **Penjualan ▸ Konfigurasi ▸ Aturan Sewa**.
- **Gudang tidak melihat harga dan jumlah deposit.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Tambah Sewa** tidak ada | Belum ada alat yang ditandai disewakan | Minta Manajer Penjualan mengisi tarifnya di Alat dan Tarif |
| Pesanan tidak bisa dikonfirmasi | Alatnya sudah dipesan pada tanggal itu | Klik ikon kalender di baris sewa, lalu pilih tanggal atau alat lain |
| Pesanan tidak bisa dibatalkan | Alatnya masih di pelanggan | Terima dulu alatnya, lalu batalkan pesanannya |
| **Catat Deposit Masuk** ditolak | Akun titipan belum dipilih | Minta Manajer Keuangan mengisinya di Uang Masuk & Pengembalian ▸ Pengaturan |
| **Kembalikan Deposit** ditolak | Penerimaannya belum cocok dengan mutasi bank | Cocokkan dulu di Rekonsiliasi |
| Alat kembali rusak | Kerusakan terjadi saat disewa | Centang **Ada kerusakan** dan tulis rinciannya. Tagih tersendiri, jangan dipotong diam-diam dari deposit |

## 7. Checklist Selesai dengan Benar

- [ ] Sewanya berstatus **Sudah Kembali**, dengan foto keluar dan foto kembali.
- [ ] Hari tambahan sudah ditagih, atau alasannya tertulis.
- [ ] Deposit berstatus **Sudah Dikembalikan**.
