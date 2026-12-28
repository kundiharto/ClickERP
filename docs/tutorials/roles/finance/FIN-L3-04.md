---
id: FIN-L3-04
title: "Pesanan dibatalkan setelah DP dibayar"
summary: "Batalkan pesanannya, lalu selesaikan uang mukanya: dikembalikan atau dipakai untuk pesanan lain."
primary_role: finance
related_roles: [admin-sales-cs, sales-b2b, gudang]
department: "Keuangan"
level: L3
category: edge_case
modules: [sale, account, clickerp_sale_control]
menu_paths:
  - "Penjualan ▸ Order ▸ Order"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Nota Kredit"
deep_links:
  - label: "Penjualan: Order"
    url: "/odoo/orders"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Keuangan: Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Keuangan: Nota Kredit"
    url: "/odoo/customer-credit-notes"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [batal pesanan, dp kembali, refund, nota kredit, uang muka hangus, pembatalan]
required_permissions: [account.group_account_invoice, sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Pesanan dengan Uang Muka berstatus Diterima dan barangnya belum dikirim."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Bayar"]
evidence_files:
  - addons/clickerp_sale_control/models/cancel.py
  - addons/clickerp_roles/models/cancelled_money.py
  - docs/pajak-indonesia.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales yang membatalkan, dan Akuntan yang menyelesaikan uangnya |
| **Dipakai saat** | Pelanggan batal setelah uang mukanya masuk |
| **Yang harus sudah ada** | Pernyataan batal tertulis, dan kesepakatan soal uang mukanya |
| **Hasil akhir** | Pesanannya batal, PPN-nya terkoreksi, dan uang pelanggan jelas nasibnya |

> Boleh tidaknya uang muka ditahan mengikuti perjanjian Anda dengan pelanggan. Perlakuan pajaknya bila uangnya ditahan perlu ditanyakan ke konsultan pajak; panduan ini tidak membahasnya.

## 2. Skenario Lapangan

Pelanggan membatalkan pesanan yang DP-nya sudah dibayar. Sales mengabari Keuangan lewat chat, lalu pesannya tenggelam.

Dua bulan kemudian pelanggan menagih uangnya. Tidak ada nota kredit, dan PPN-nya sudah terlanjur dilaporkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**, lalu cari pesanan yang **Uang Muka**-nya **Diterima**.
2. Klik **Batal** dan baca jendelanya. Jumlah uang yang sudah diterima tertulis di sana.
3. Klik **Tidak Jadi** untuk keluar.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales**

1. Minta pembatalannya tertulis. Sepakati uang mukanya: dikembalikan, dipakai untuk pesanan lain, atau ditahan sesuai perjanjian.
2. Pastikan barangnya belum dikirim dan belum dipesankan ke pemasok. Bila sudah dipesankan, bicarakan dulu dengan Pembelian.
3. Buka pesanannya, lalu klik **Batal**. Pilih nasib uangnya, tulis kesepakatannya di **Catatan**, lalu klik **Batalkan Pesanan**. Surat jalannya ikut batal.

> **Estafet ke Keuangan:** pesanannya langsung tampil di **Pekerjaan Saya** milik Keuangan, dan tetap di sana sampai uangnya selesai.

**Akuntan**

4. Buka pesanannya dari **Pekerjaan Saya**, lalu klik **Buat Nota Kredit**. Periksa drafnya, lalu klik **Konfirmasi**. Bila yang tampil **Minta Persetujuan**, klik itu dulu dan tunggu keputusannya.
5. Selesaikan uangnya menurut pilihan sales:
   - **Dikembalikan:** transfer uangnya. Di nota kreditnya, klik **Bayar**, pilih rekeningnya, lalu klik **Buat Pembayaran**.
   - **Dipakai untuk pesanan lain:** buka faktur pesanan barunya. Di bagian kredit yang belum lunas, klik **Tambah** pada nota kredit itu.
   - **Ditahan:** tidak perlu nota kredit. Cocokkan dengan perjanjiannya, lalu klik **Boleh Ditahan** di pesanannya.
6. Pastikan barisnya hilang dari **Pekerjaan Saya**. Selama masih ada, uangnya belum selesai.

> **Estafet ke Sales:** kabari bahwa uangnya sudah kembali atau sudah dipindahkan, supaya pelanggan diberi tahu.

## 5. Aturan & Guardrail di Balik Layar

- **Faktur yang sudah lunas tidak ikut batal.** Faktur itu bukti uang yang sudah diterima, jadi koreksinya lewat nota kredit.
- **Nota kredit ikut mengoreksi PPN-nya.** Buat di masa yang masih terbuka, dan selesaikan juga pembatalan Faktur Pajaknya di Coretax.
- **Kredit yang belum dipakai tetap atas nama pelanggan** dan ditawarkan di faktur berikutnya.
- **Selesai dihitung dari dokumennya,** bukan dari tanda yang dicentang. Nota kredit yang terbit tetapi belum dibayar masih dihitung terbuka.
- **Pembatalan dari daftar atau impor juga tercatat.** Pilihannya tertulis **Belum diputuskan**, dan Keuangan menanyakannya ke sales.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Barangnya sudah dikirim | Pembatalan tidak menarik barang | Minta Gudang membuat returnya dulu, baru selesaikan uangnya |
| Salah membatalkan | Terpilih pesanan lain | Klik **Tetapkan jadi Penawaran**, lalu konfirmasi lagi |
| Hanya sebagian barang yang batal | Pesanannya tetap jalan | Jangan dibatalkan. Ikuti [mengubah pesanan yang sudah dikonfirmasi](/help/SLB-L3-02) |
| Faktur DP-nya belum dibayar | Tidak ada uang yang harus dikembalikan | Jendelanya tidak menanyakan uangnya. Keuangan cukup membuat nota kreditnya |
| Pelanggan memakai DP untuk pesanan yang belum difakturkan | Kreditnya belum bisa dipasang | Biarkan terbuka, lalu pasang saat faktur barunya terbit |

## 7. Checklist Selesai dengan Benar

- [ ] Pesanannya **Dibatalkan**, dan surat jalannya juga.
- [ ] Nota kreditnya lunas, atau sudah terpasang di faktur lain.
- [ ] Pembatalan tertulis dan bukti transfernya terlampir di nota kreditnya.
