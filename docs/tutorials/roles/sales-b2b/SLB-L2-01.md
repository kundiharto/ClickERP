---
id: SLB-L2-01
title: "Satu penawaran berisi barang ready dan indent"
summary: "Beri tahu pelanggan mana yang bisa dikirim sekarang dan mana yang menunggu impor, lalu pastikan gudang mengirim sesuai janji itu."
primary_role: sales-b2b
related_roles: [purchasing, gudang]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_quotation, sale, sale_stock]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Order"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Order Penjualan"
    url: "/odoo/orders"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [indent, ready, stock status, kirim sebagian, backorder, penawaran]
required_permissions: [sales_team.group_sale_salesman, purchase.group_purchase_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran draf mana pun yang berisi satu barang bertuliskan Ready dan satu barang bertuliskan Indent di kolom Stock Status."
last_verified_at: "2027-01-02"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Kirim", "Konfirmasi"]
evidence_files:
  - addons/clickerp_quotation/models/stock_status.py
  - addons/clickerp_quotation/models/sale_order.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Pembelian (kapan barang impor tiba) dan Gudang (mengirim bertahap) |
| **Dipakai saat** | Pelanggan memesan beberapa barang dan tidak semuanya ada di gudang |
| **Yang harus sudah ada** | Penawaran draf yang sudah berisi produk dan jumlahnya |
| **Hasil akhir** | Pelanggan tahu barang mana yang datang dulu, dan gudang mengirim dengan urutan yang sama |

## 2. Skenario Lapangan

Sebuah pabrik memesan tiga alat. Dua tersedia di gudang, satu lagi masih harus diimpor. Penawarannya dikirim tanpa penjelasan apa pun.

Minggu berikutnya datang dua dus. Bagian penerimaan pabrik menolak menandatangani karena menurut mereka barangnya kurang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penawaran draf yang berisi lebih dari satu produk.
2. Baca kolom **Stock Status** di setiap baris. Cari yang bertuliskan Ready, Indent, atau gabungan keduanya.
3. Naikkan **Kuantitas** satu baris yang Ready sampai melewati stoknya. Tulisannya berubah menjadi sebagian Ready dan sisanya Indent. Kembalikan jumlahnya setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. Isi semua produk dan jumlahnya di tab **Detail Order**.
2. Baca kolom **Stock Status**. Contohnya "Ready 7, sisanya Indent 18 hari" berarti tujuh unit bisa dikirim sekarang.
3. Tanyakan ke pelanggan: barang yang siap dikirim dulu, atau semuanya sekaligus?
4. Bila harus sekaligus, buka tab **Info Lainnya**, lalu ubah **Kebijakan Pengiriman** menjadi **Ketika semua produk siap**. Bila boleh bertahap, biarkan **Secepatnya, dengan pesanan yang tertunda**.
5. Klik **Kirim**. Di emailnya, tulis satu kalimat yang menyebut barang mana yang menyusul dan kira-kira kapan.
6. Setelah pelanggan setuju, klik **Konfirmasi**. Bila **Konfirmasi Order** diaktifkan, tombol itu baru tampil setelah Anda mengklik **Minta Penagihan** dan pelanggan menyetujui datanya.

> **Estafet ke Gudang:** pengirimannya muncul di Inventaris dengan jumlah yang sudah disisihkan. Untuk yang bertahap, gudang mengirim yang siap lalu memilih **Buat Backorder**, sehingga sisanya menjadi pengiriman tersendiri.

> **Estafet ke Pembelian:** kabari bahwa barang indentnya sudah ditunggu pelanggan, beserta tanggal yang Anda janjikan.

## 5. Aturan & Guardrail di Balik Layar

- **Stock Status dihitung sendiri dari stok yang masih bebas.** Barang yang sudah disisihkan untuk pesanan lain tidak dihitung Ready.
- **Lama indent diambil dari data produknya.** Bila angkanya terasa salah, minta Pembelian memperbaikinya di produk, bukan di penawaran Anda.
- **Stok baru disisihkan setelah Konfirmasi.** Selama masih penawaran, barang yang sama masih bisa terjual ke pelanggan lain.
- **Satu pesanan tetap satu pesanan** walaupun dikirim dua kali. Nomor pesanannya tidak berubah.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kemarin Ready, hari ini Indent | Stoknya terpakai pesanan lain yang lebih dulu dikonfirmasi | Kabari pelanggan sebelum mengonfirmasi, lalu tawarkan kirim bertahap |
| Pelanggan mengira kirimannya kurang | Pengiriman bertahap tidak dijelaskan | Balas dengan daftar barang yang menyusul dan tanggalnya |
| Barang yang siap ikut tertahan | Kebijakannya **Ketika semua produk siap** | Minta gudang mengirim yang ada dulu, dan sepakati ulang dengan pelanggan |
| Barang impor mundur dari janji | Pemasok atau pengapalan terlambat | Buka sarannya di **Insights**, lalu kabari pelanggan hari itu juga. Caranya ada di [Barang indent mundur](/help/SLB-L3-03) |

## 7. Checklist Selesai dengan Benar

- [ ] Pelanggan sudah menjawab: bertahap atau sekaligus.
- [ ] **Kebijakan Pengiriman** sesuai dengan jawaban itu.
- [ ] Email penawarannya menyebut barang mana yang menyusul.
- [ ] Pembelian tahu tanggal yang Anda janjikan.
