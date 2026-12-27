---
id: FIN-L2-07
title: "Bayar DP ke pemasok lalu potongkan dari tagihan akhirnya"
summary: "Uang muka ke pemasok tidak tercecer: tercatat saat dibayar, lalu mengurangi tagihan akhir."
primary_role: finance
related_roles: [purchasing]
department: "Keuangan"
level: L2
category: variation
modules: [account, purchase]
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
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-DP-04]
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/account_move.py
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
2. Buka satu **Tagihan** yang belum lunas dari pemasok yang sama. Bila ada DP yang menganggur, tampil tulisan **Debet belum lunas** di bawah totalnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan ke pemasok: **apakah DP-nya disertai faktur dan Faktur Pajak?** Jawabannya menentukan jalurnya.

**Tanpa faktur DP**

2. Buka **Vendor ▸ Pembayaran ▸ Baru**. Pilih jenis **Kirim**, pemasoknya, jumlahnya, lalu tulis nomor order pembeliannya di memo. Klik **Konfirmasi**.
3. Saat tagihan akhirnya datang, catat dan konfirmasi penuh. Klik **Tambah** pada DP yang tampil di **Debet belum lunas**. Sisanya berkurang.

**Dengan faktur DP**

4. Catat fakturnya sebagai **Tagihan** satu baris, dengan akun **Uang Muka** dan PPN sesuai faktur pajaknya. Konfirmasi, lalu bayar.
5. Saat tagihan akhirnya datang, tambahkan satu baris **bernilai minus** sebesar DP-nya, dengan **akun dan PPN yang sama** seperti di langkah 4. Totalnya menjadi sisa yang harus dibayar.
6. Klik **Konfirmasi**, lalu bayar sisanya.

> **Estafet ke Pembelian:** kabari bahwa DP-nya sudah dibayar beserta tanggalnya, supaya pemasok mulai memproses.

## 5. Aturan & Guardrail di Balik Layar

- **DP bukan biaya dan bukan stok.** Nilainya duduk di Uang Muka sampai barangnya ditagih.
- **PPN DP dikreditkan dari faktur DP-nya.** Karena itu baris minusnya wajib memakai pajak yang sama, supaya tidak dikreditkan dua kali.
- **Mengaitkan faktur DP langsung ke order pembelian hanya bisa dilakukan peran Pembelian.** Akuntan memakai cara baris minus di atas.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Buat Tagihan** dari order menghasilkan nilai nol | Barangnya belum diterima | Itu wajar. Catat DP-nya dengan salah satu jalur di atas |
| DP tidak tampil di tagihan akhir | Pemasok di pembayarannya berbeda, atau sudah dikaitkan ke tagihan lain | Buka pembayarannya dan periksa pemasoknya |
| Total tagihan akhir selisih sebesar PPN | Baris minusnya tanpa pajak | Isi pajak yang sama dengan faktur DP-nya |
| Pesanannya dibatalkan setelah DP dibayar | Pemasok gagal memenuhi | Minta pengembalian. Catat uang masuknya atas nama pemasok itu, lalu cocokkan dengan DP-nya |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor order pembelian tertulis di pembayaran DP-nya.
- [ ] Tagihan akhir hanya menyisakan yang belum dibayar.
- [ ] Tidak ada DP lama yang masih menganggur di pemasok itu.
