---
id: SLB-L2-07
title: "Titip barang di toko dan tagih yang laku"
summary: "Kirim barang titipan, catat yang laku saat toko melapor, lalu pesanannya dibuat dari stok di toko itu."
primary_role: sales-b2b
related_roles: [gudang, admin-sales-cs, finance]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_consignment, sale, stock]
menu_paths:
  - "Penjualan ▸ Order ▸ Titipan ke Pelanggan ▸ Penerima Titipan"
  - "Penjualan ▸ Order ▸ Titipan ke Pelanggan ▸ Barang di Titipan"
deep_links:
  - label: "Buka Penerima Titipan"
    url: "/odoo/action-clickerp_consignment.action_point"
    required_permissions: [clickerp_consignment.group_consign_out_sales]
  - label: "Buka Barang di Titipan"
    url: "/odoo/action-clickerp_consignment.action_stock"
    required_permissions: [clickerp_consignment.group_consign_out_sales]
tags: [titip jual, konsinyasi, toko, komisi toko, hitung stok, barang titipan]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengaturan ▸ Inventaris ▸ Titip Jual. Menunya baru tampil setelah arahnya dinyalakan."
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_consignment/models/note.py
  - addons/clickerp_consignment/views/point_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Mendaftarkan tokonya, mengirim barang, dan mencatat yang laku |
| Gudang | Memvalidasi pengiriman, pengeluaran, dan penarikannya |
| Keuangan | Membuat faktur dari pesanannya |

**Dipakai saat** toko atau pelanggan memajang barang kita dan baru membayar setelah laku. **Hasil akhirnya** jumlah di toko selalu diketahui, dan yang laku langsung menjadi pesanan.

## 2. Skenario Lapangan

Dua puluh termometer dititipkan ke sebuah toko dengan surat jalan tulisan tangan. Setengah tahun kemudian, toko menyebut sisanya sembilan.

Tidak ada yang tahu apakah yang dikirim dulu dua puluh atau delapan belas, dan yang dua itu tidak pernah ditagih.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penerima Titipan** dan pilih satu toko.
2. Buka **Barang di Titipan** untuk melihat apa saja yang ada di sana dan sejak kapan.
3. Klik **Catat yang Laku**, isi sisanya, dan perhatikan jumlah lakunya terhitung sendiri. Tutup tanpa membuat pesanan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Daftarkan tokonya di **Penerima Titipan**, beserta komisinya bila ada.
2. Klik **Kirim Barang**, isi barangnya, lalu klik **Siapkan Transfer**.
3. Saat toko melapor, klik **Catat yang Laku**. Isi jumlah lakunya, atau sisa yang dihitung.
4. Klik **Buat Pesanan**.
5. Barang yang tidak laku diambil lagi dengan **Tarik Kembali**.

> **Estafet ke Gudang:** barangnya baru tercatat di toko setelah Gudang memvalidasi transfernya. Pengeluaran dari toko juga divalidasi Gudang.

## 5. Aturan & Guardrail di Balik Layar

- **Tetap milik perusahaan,** tetapi tidak terhitung siap jual untuk pelanggan lain.
- **Diingatkan menghitung tiap 30 hari.** Barang yang lebih dari 90 hari di toko ditandai.
- **Tidak perlu Konfirmasi Order,** karena tokonya sendiri yang melapor. Bila jumlahnya dinaikkan atau ditambah barang lain, konfirmasinya diminta lagi.
- **Batas harga dan kredit tetap berlaku.** Bila tertahan, pesanannya tetap draf dan sebabnya tertulis di catatannya.
- **Gudang tidak melihat harga dan komisi.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menunya tidak ada | Titip jual masih mati | Minta dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual |
| Pesanannya tertahan batas harga | Komisinya melewati batas diskon | Pakai daftar harga khusus untuk toko itu |
| Sisa di toko lebih sedikit dari catatan | Ada yang laku tetapi belum dilaporkan, atau hilang | Isi sisanya. Pastikan ke toko sebelum membuat pesanan |
| Pelanggan toko mengembalikan barang | | Buat retur. Barangnya kembali menjadi titipan di toko itu |

## 7. Checklist Selesai dengan Benar

- [ ] Sisa di **Barang di Titipan** sama dengan yang dihitung di toko.
- [ ] Yang laku sudah menjadi pesanan.
- [ ] Barang yang lama tidak laku sudah ditarik atau diputuskan.
