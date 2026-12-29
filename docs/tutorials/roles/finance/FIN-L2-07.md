---
id: FIN-L2-07
title: "Bayar DP ke pemasok lalu potongkan dari tagihan akhirnya"
summary: "Uang muka ke pemasok tidak tercecer: tercatat saat dibayar, lalu mengurangi tagihan akhir."
primary_role: finance
related_roles: [purchasing]
department: "Keuangan"
level: L2
category: variation
modules: [account, clickerp_purchase_match]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Pembayaran"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
deep_links:
  - label: "Buka Pembayaran Vendor"
    url: "/odoo/vendor-payments"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [dp pemasok, uang muka, down payment, indent, pelunasan, faktur dp]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Order pembelian yang pemasoknya meminta DP sebelum mengirim."
last_verified_at: "2026-12-29"
friction_level: moderate
current_step_count: 5
automation_potential: partial
friction_refs: [FRIC-DP-04]
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_purchase_match/models/down_payment.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Staf Pembelian, yang meminta DP dibayar dan mengirim dokumennya |
| **Dipakai saat** | Pemasok meminta uang muka sebelum barang dikirim |
| **Yang harus sudah ada** | Order pembelian yang sudah dikonfirmasi, dan permintaan DP dari pemasok |
| **Hasil akhir** | Tagihan akhir hanya menyisakan yang benar-benar belum dibayar |

## 2. Skenario Lapangan

Pemasok meminta DP untuk alat yang diindent. Uangnya ditransfer hari itu juga.

Dua bulan kemudian barangnya datang beserta tagihan penuh. Orang yang mentransfer DP sedang cuti, dan tagihannya dibayar penuh.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pembayaran** vendor dan cari yang belum dikaitkan ke tagihan.
2. Buka satu **Tagihan** yang belum lunas dari pemasok yang sama. DP yang berfaktur tampil di kotak kuning, dan DP tanpa faktur tampil di **Debet belum lunas** di bawah totalnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan ke pemasok: **apakah DP-nya disertai faktur dan Faktur Pajak?** Jawabannya menentukan jalurnya.

**Tanpa faktur DP**

2. Buka **Vendor ▸ Pembayaran ▸ Baru**. Pilih jenis **Kirim**, pemasoknya, jumlahnya, lalu tulis nomor order pembeliannya di memo. Klik **Konfirmasi**.
3. Saat tagihan akhirnya datang, catat dan konfirmasi penuh. Klik **Tambah** pada DP yang tampil di **Debet belum lunas**. Sisanya berkurang.

**Dengan faktur DP**

4. Catat fakturnya sebagai **Tagihan** satu baris, dengan akun **Uang Muka** dan PPN sesuai faktur pajaknya. Konfirmasi, lalu bayar.
5. Saat tagihan akhirnya datang, kotak kuning di atasnya menampilkan DP yang belum dipotong. Klik **Potong**. Baris potongannya terisi sendiri dengan akun dan PPN yang sama, dan totalnya menjadi sisa yang harus dibayar. Klik **Konfirmasi**, lalu bayar.

> **Estafet ke Pembelian:** kabari bahwa DP-nya sudah dibayar beserta tanggalnya, supaya pemasok mulai memproses.

## 5. Aturan & Guardrail di Balik Layar

- **DP bukan biaya dan bukan stok.** Nilainya duduk di Uang Muka sampai barangnya ditagih.
- **PPN dan PPh DP tidak dihitung dua kali.** Baris potongannya memakai pajak yang sama, jadi tagihan akhir hanya memuat sisanya.
- **DP yang lebih besar dari tagihannya dipotong sebagian.** Sisanya tetap tampil di tagihan vendor itu berikutnya.
- **Kotak kuningnya hanya mengingatkan.** Vendor yang punya beberapa pesanan bisa punya DP untuk pesanan lain, jadi Anda yang memutuskan. DP yang menyebut nomor order yang sama tampil lebih dulu.
- **DP yang sudah dipotong tidak bisa dikembalikan ke draf** sebelum potongannya dihapus.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Buat Tagihan** dari order menghasilkan nilai nol | Barangnya belum diterima | Itu wajar. Catat DP-nya dengan salah satu jalur di atas |
| DP tidak tampil di tagihan akhir | Pemasok di pembayarannya berbeda, atau sudah dikaitkan ke tagihan lain | Buka pembayarannya dan periksa pemasoknya |
| Kotak kuningnya tidak muncul | Faktur DP-nya memakai akun lain, belum dikonfirmasi, atau dari vendor yang berbeda | Periksa faktur DP-nya. Akun uang mukanya diatur di Pengaturan ▸ Purchase ▸ Penagihan |
| DP-nya dalam mata uang lain | Tidak bisa dipotong otomatis | Tambahkan sendiri baris minusnya, dengan akun dan pajak yang sama |
| Pesanannya dibatalkan setelah DP dibayar | Pemasok gagal memenuhi | Minta pengembalian. Catat uang masuknya atas nama pemasok itu, lalu cocokkan dengan DP-nya |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor order pembelian tertulis di pembayaran DP-nya.
- [ ] Tagihan akhir hanya menyisakan yang belum dibayar.
- [ ] Tidak ada DP lama yang masih menganggur di pemasok itu.
