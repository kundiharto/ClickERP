---
id: PUR-L1-02
title: "Dari Perlu Dipesan Ulang sampai order terkirim ke pemasok"
summary: "Pesan barang yang stoknya hampir habis dari satu daftar, minta persetujuan, lalu kirim ordernya."
primary_role: purchasing
related_roles: [gudang, manajer-direksi]
department: "Pembelian & Gudang"
level: L1
category: daily_ops
modules: [clickerp_roles, purchase, stock]
menu_paths:
  - "Pembelian ▸ Order ▸ Perlu Dipesan Ulang"
  - "Pembelian ▸ Order ▸ Permintaan Penawaran"
deep_links:
  - label: "Buka Perlu Dipesan Ulang"
    url: "/odoo/action-clickerp_roles.action_buyer_reorder"
    required_permissions: [purchase.group_purchase_user]
  - label: "Buka Permintaan Penawaran"
    url: "/odoo/purchase"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [pesan ulang, stok habis, stok minimum, saran pesan, order pembelian, replenish]
required_permissions: [purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Barang di Perlu Dipesan Ulang yang tanggal Pesan Sebelum-nya berwarna merah."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Buat Permintaan Pembelian", "Minta Persetujuan", "Konfirmasi Order", "Kirim PO"]
evidence_files:
  - addons/clickerp_roles/models/buyer_reorder.py
  - addons/clickerp_roles/views/buyer_reorder_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Penyetuju pembelian, dan pengelola stok yang mengatur batas minimumnya |
| **Dipakai saat** | Setiap pagi, atau minimal dua kali seminggu |
| **Yang harus sudah ada** | Batas stok minimum dan pemasok di data produknya |
| **Hasil akhir** | Order pembelian terkirim, dan penerimaannya sudah ditunggu Gudang |

## 2. Skenario Lapangan

Sales menjanjikan barang yang biasanya selalu ada. Ternyata stoknya nol sejak minggu lalu.

Barangnya diimpor dan butuh tiga minggu. Seandainya dipesan saat tersisa lima unit, tidak ada pelanggan yang menunggu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pembelian ▸ Order ▸ Perlu Dipesan Ulang**.
2. Cari tanggal **Pesan Sebelum** yang merah. Itu yang sudah lewat waktunya.
3. Bandingkan **Perkiraan Stok** dengan **Stok Sekarang**. Selisihnya barang yang sudah dijanjikan ke pelanggan atau sedang dalam perjalanan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Perlu Dipesan Ulang**. Dahulukan yang **Pesan Sebelum**-nya merah.
2. Centang barangnya, lalu klik **Buat Permintaan Pembelian**. Barang dari pemasok yang sama masuk ke satu draf.
3. Klik nomor order di pemberitahuannya. Bila sudah hilang, buka **Permintaan Penawaran**.
4. Periksa jumlah, harga, mata uang, dan tanggal datangnya. Bila harganya lama, klik **Kirim PPw** untuk meminta harga terbaru, dan tunggu jawabannya.
5. Klik **Minta Persetujuan** bila tombolnya ada.

> **Estafet ke penyetuju:** permintaannya masuk ke daftar persetujuannya. Hubungi langsung bila barangnya mendesak.

6. Setelah disetujui, klik **Konfirmasi Order**.
7. Klik **Kirim PO**. Setelah pemasok membalas, cocokkan tanggal datangnya di order itu.

> **Estafet ke Gudang:** penerimaannya langsung muncul, lengkap dengan tanggal datangnya.

## 5. Aturan & Guardrail di Balik Layar

- **Saran Pesan mengisi stok sampai batas maksimum,** setelah menghitung barang yang sudah dijanjikan dan yang sedang datang.
- **Barang yang sudah dibuatkan permintaan hilang dari daftar,** jadi tidak terpesan dua kali.
- **Yang dibuat hanya draf.** Tidak ada yang sampai ke pemasok sebelum Anda mengirimnya.
- **Order di atas batas nilai tertahan** sampai disetujui orang lain.
- **Barang yang dirakit sendiri tidak dipesan dari sini.** Kekurangannya masuk ke rencana produksi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Barang yang habis tidak ada di daftar | Batas minimumnya belum diatur | Minta pengelola stok mengisinya di Inventaris |
| "Pemasok belum diisi di data produk" | Produknya belum punya pemasok | Isi pemasok dan harganya di tab **Pembelian** produk |
| Saran Pesan terlalu banyak | Batas maksimumnya sudah tidak cocok | Ubah jumlahnya di draf, lalu minta batasnya diperbarui |
| Jumlahnya di bawah minimum pemasok | Pemasok punya pesanan minimum | Ikuti [harga bertingkat dan pesanan minimum](/help/PUR-L2-01) |
| Tombolnya menolak | Perusahaan menyerahkan pemesanan ulang ke pengelola stok | Minta pengelola stok yang memesan |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada tanggal merah yang tertinggal tanpa alasan.
- [ ] Ordernya sudah terkirim ke pemasok, bukan hanya dikonfirmasi.
- [ ] Tanggal datang di order sama dengan janji pemasok.
