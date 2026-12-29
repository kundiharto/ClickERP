---
id: SLB-L3-01
title: "Pelanggan menawar tiga kali: Buat Revisi tanpa nomor baru"
summary: "Ubah harga penawaran yang sudah terkirim tanpa nomor baru, minta persetujuan diskon, dan pastikan hanya versi terakhir yang bisa disetujui."
primary_role: sales-b2b
related_roles: [admin-sales-cs]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_quotation]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Pengajuan Diskon"
deep_links:
  - label: "Buka daftar penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Pantau pengajuan diskon"
    url: "/odoo/action-clickerp_quotation.action_discount"
    required_permissions: [clickerp_pi_pricing.group_discount_approver, clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [revisi, nego, diskon, versi, quotation]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran berstatus Penawaran Terkirim yang belum kedaluwarsa."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Buat Revisi", "Ajukan Diskon", "Kirim", "Batalkan Revisi", "Setujui"]
evidence_files:
  - addons/clickerp_quotation/models/revision.py
  - addons/clickerp_quotation/models/price_hold.py
  - addons/clickerp_quotation/models/discount_wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Diputuskan oleh** | Penyetuju diskon |
| **Dipakai saat** | Penawaran sudah terkirim dan pelanggan meminta harga atau isi yang berbeda |
| **Yang harus sudah ada** | Penawaran berstatus **Penawaran Terkirim** |
| **Hasil akhir** | Nomor yang sama, revisi terbaru, dan riwayat semua versi |

## 2. Skenario Lapangan

Pelanggan menawar tiga kali dalam dua minggu. Setiap kali, sales membuat penawaran baru dan mengirim PDF baru.

Bagian pembelian pelanggan lalu menyetujui PDF pertama, padahal harganya sudah berubah. Di sisi Anda ada tiga dokumen dengan tiga nomor, dan laporan penjualan menghitungnya sebagai tiga peluang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Penawaran**.
2. Pilih satu yang berstatus **Penawaran Terkirim** dan tanggal berlakunya belum lewat.
3. Catat nomornya. Setelah latihan, nomor itu harus tetap sama.

Jangan klik **Kirim** pada kontak yang memakai alamat email sungguhan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka penawarannya, lalu klik **Buat Revisi**. Statusnya kembali draf dan nomornya tetap. **Stock Status** ikut menyesuaikan dengan stok hari ini.
2. Bila jumlah atau barangnya berubah, ubah langsung di barisnya.
3. Untuk menurunkan harga, klik **Ajukan Diskon**. Isi **Disc.%** atau **Harga Baru**, lalu bandingkan dengan **Batas Bawah**.
4. Bila statusnya **Langsung berlaku**, klik **Terapkan Diskon**. Bila **Perlu persetujuan**, pilih alasannya, lalu klik **Ajukan**.

> **Estafet ke penyetuju diskon:** pengajuannya masuk ke **Penjualan ▸ Order ▸ Pengajuan Diskon**. Penyetuju membuka pengajuan itu lalu klik **Setujui** atau **Tolak**. Harga, diskon, dan **Min. Jumlah** boleh ia ubah dulu. Harga di penawaran baru berubah setelah disetujui.

5. Setelah disetujui, klik **Lihat Perubahan** untuk membandingkan dengan versi yang dipegang pelanggan.
6. Klik **Kirim**. Versi baru tercatat, dan versi lama tidak bisa disetujui lagi.
7. Bila pelanggan menawar lagi, ulangi dari langkah 1. Setelah sepakat, klik **Konfirmasi**. Bila **Konfirmasi Order** diaktifkan, tombol itu baru tampil setelah Anda mengklik **Minta Penagihan** dan pelanggan menyetujui datanya.

## 5. Aturan & Guardrail di Balik Layar

- **Penawaran terkirim terkunci.** Mengubah harganya langsung akan ditolak, supaya isi di sistem selalu sama dengan yang dipegang pelanggan.
- **Selama direvisi, pelanggan tidak bisa menyetujui versi lama.** Jangan membiarkan revisi menggantung.
- **Harga di bawah batas menahan pengiriman dan konfirmasi.** Batasnya terlihat di kolom **Batas Bawah** pada jendela Ajukan Diskon.
- **Pengaju tidak bisa memutuskan pengajuannya sendiri.** Bila pengajunya penyetuju diskon, atasannya yang juga penyetuju diskon yang memutuskan. Hanya penyetuju tanpa atasan seperti itu yang boleh memutuskan sendiri. Paket Manajer Penjualan saja belum memuat hak itu; administrator memberikannya terpisah.
- **Termin atau DP yang tertahan ikut diajukan** di jendela diskon yang sama, lalu diputuskan penyetujunya masing-masing.
- **Diskon yang lebih besar bisa naik ke tingkat berikutnya**, terlihat dari status **Perlu persetujuan (besar)**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Sudah disetujui, tetapi harganya belum berubah | Disetujui untuk jumlah yang lebih banyak | Tawarkan jumlah itu ke pelanggan, lalu klik **Pakai Harga Disetujui** |
| "… sudah terkirim, jadi isinya terkunci" | Mengubah baris tanpa revisi | Klik **Buat Revisi** dulu |
| "Harga di bawah batas" saat mengirim | Harga diketik langsung di baris | Klik **Ajukan Diskon**, atau kembalikan harganya |
| **Ajukan Diskon** ditolak karena masih menunggu | Pengajuan sebelumnya belum diputuskan | Buka pengajuannya, lalu klik **Tarik Pengajuan** bila angkanya sudah tidak berlaku |
| Terlanjur klik **Buat Revisi** | Pelanggan batal menawar | Klik **Batalkan Revisi**. Hanya bisa selama isinya belum berubah |
| Penawaran terkirim dengan harga lama | **Kirim** diklik saat diskon masih menunggu | Tunggu keputusan, buat revisi, lalu kirim lagi |
| Pelanggan menawar lagi setelah pesanan dikonfirmasi | Pesanan tidak direvisi seperti penawaran | Klik **Ajukan Diskon** di pesanan itu. Harga barunya berlaku setelah disetujui |
| "Pelanggan sudah membayar …" | Pembayaran untuk versi ini sedang berjalan | Selesaikan pembayarannya bersama Keuangan sebelum merevisi |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor penawaran sama sejak kiriman pertama.
- [ ] Riwayat versi memuat setiap penawaran yang pernah dikirim.
- [ ] Tidak ada pengajuan diskon yang masih menunggu, dan pesanan memakai harga versi terakhir.
