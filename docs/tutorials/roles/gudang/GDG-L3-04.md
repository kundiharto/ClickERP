---
id: GDG-L3-04
title: "Kita salah kirim ke pelanggan: tarik kembali dan tukar"
summary: "Catat barang yang kembali, lalu kirim penggantinya tanpa membuat pesanan baru."
primary_role: gudang
related_roles: [admin-sales-cs, finance]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [stock, sale_stock]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Pengiriman"
deep_links:
  - label: "Buka Pengiriman"
    url: "/odoo/action-stock.method_action_picking_tree_outgoing"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
tags: [salah kirim, tukar barang, retur pelanggan, exchange, kirim ulang]
required_permissions: [stock.group_stock_user, sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengiriman berstatus Selesai. Lihat tombol Retur di atasnya, tanpa mengkliknya."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-RET-04]
key_buttons: []
evidence_files:
  - docs/modul/penjualan-layanan.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Admin Penjualan atau CS, yang mengatur dengan pelanggan |
| **Dipakai saat** | Barang yang sampai bukan yang dipesan, padahal surat jalannya benar |
| **Yang harus sudah ada** | Pengiriman berstatus **Selesai** |
| **Hasil akhir** | Pelanggan menerima barang yang benar, dan stoknya cocok lagi |

> Barangnya benar tetapi rusak atau cacat? Ikuti [alat cacat kembali dari pelanggan](/help/E2E-L3-04).

## 2. Skenario Lapangan

Surat jalannya tertulis alat A. Yang masuk ke kardus alat B, karena kotaknya mirip.

Gudang mengirim alat A begitu saja tanpa mencatat apa pun. Di sistem alat A hanya keluar satu kali, sedangkan di rak berkurang dua kali pada opname berikutnya bila alat B tidak pernah kembali.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu pengiriman berstatus **Selesai**.
2. Lihat tombol **Retur** di atasnya, dan baca **Dokumen Sumber**-nya.
3. Jangan mengklik **Retur**. Dokumennya langsung terbentuk, walaupun belum memindahkan stok.

## 4. Langkah Penyelesaian & Titik Estafet

**Admin Penjualan**

1. Minta foto barang dan nomor serinya dari pelanggan. Sepakati cara barangnya kembali dan siapa yang menanggung ongkosnya.

> **Estafet ke Gudang:** sebut nomor surat jalan, barang yang keliru, dan kapan kembalinya.

**Staf Gudang**

2. Buka pengiriman aslinya, lalu klik **Retur**.
3. Isi **Permintaan** hanya untuk barang di surat jalan yang belum benar-benar diterima pelanggan. **Kembalikan Semua** mengisi semuanya sekaligus.
4. Klik **Tandai sebagai To Do**. Bila muncul peringatan jumlah nol, klik **Hapus baris** supaya barang yang memang benar tidak ikut diretur.
5. Klik **Validasi** setelah barang yang keliru sampai dan Anda cocokkan. Kembalikan barang itu ke raknya.
6. Klik **Exchange**. Pengiriman penggantinya terbentuk dengan barang dan jumlah yang sama. Ambil barang yang benar, cocokkan kodenya, lalu klik **Validasi**.
7. Cetak surat jalannya, lalu kirim.

> **Estafet ke Admin Penjualan:** kirim nomor surat jalan pengganti dan resinya.

## 5. Aturan & Guardrail di Balik Layar

- **Yang diretur adalah barang di surat jalan, bukan barang yang keliru.** Sistem mengira barang itulah yang keluar, jadi returnya mengembalikan catatannya. Barang yang keliru tidak pernah tercatat keluar.
- **Pesanannya tetap satu.** Retur dan penggantinya terhubung ke pesanan yang sama, jadi jumlah terkirimnya kembali utuh.
- **Fakturnya tidak perlu diubah** selama barang yang benar akhirnya dikirim.
- **Pengganti boleh dikirim lebih dulu.** **Exchange** sudah tampil sejak returnya ditandai, sebelum barangnya kembali.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Penggantinya memuat barang berjumlah nol | Baris yang tidak diretur dipertahankan | Hapus baris itu di pengiriman penggantinya, lalu klik **Validasi** lagi |
| **Exchange** tidak ada | Returnya masih draf | Klik **Tandai sebagai To Do** dulu |
| Pelanggan mau menyimpan barang yang keliru | Ternyata cocok juga | Tetap buat returnya, lalu minta sales membuat pesanan untuk barang itu |
| Pelanggan tidak jadi membeli | Terlanjur kecewa | Selesaikan returnya tanpa **Exchange**, lalu minta Keuangan membuat nota kredit |
| Barang yang keliru tidak pernah kembali | Hilang atau ditahan | Laporkan ke atasan, dan catat kekurangannya saat opname |
| Nomor serinya sudah tercatat atas nama pelanggan | Barangnya berseri | Pilih nomor seri yang sama saat meretur |

## 7. Checklist Selesai dengan Benar

- [ ] Returnya **Selesai**, dan pengirimannya juga.
- [ ] Jumlah terkirim di pesanan sama dengan yang dipesan.
- [ ] Barang yang keliru sudah kembali ke raknya.
