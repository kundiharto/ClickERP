---
id: FIN-L2-03
title: "Bayar banyak pemasok sekaligus lewat satu berkas bank"
summary: "Kumpulkan pembayaran pemasok ke satu batch, periksa rekening penerimanya, lalu unggah berkasnya ke internet banking."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L2
category: variation
modules: [clickerp_payment_batch]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Pembayaran"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Pembayaran Batch"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Pembayaran Vendor"
    url: "/odoo/vendor-payments"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Pembayaran Batch"
    url: "/odoo/action-clickerp_payment_batch.action_batch_payment_outbound"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [pembayaran batch, transfer massal, berkas bank, rekening pemasok, internet banking]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Vendor ▸ Pembayaran Batch. Buka satu batch yang sudah direkonsiliasi dan lihat isinya."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Bayar", "Validasi", "Buat Ulang File Ekspor"]
evidence_files:
  - addons/clickerp_payment_batch/models/batch_payment.py
  - addons/clickerp_payment_batch/models/batch_reset.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang menyiapkan pembayaran |
| **Dibantu oleh** | Manajer yang menyetujui dan melepas transfernya di bank |
| **Dipakai saat** | Ada banyak tagihan pemasok yang jatuh tempo pada hari yang sama |
| **Yang harus sudah ada** | Tagihan yang sudah direkam dan nomor rekening setiap pemasok |
| **Hasil akhir** | Satu berkas bank berisi semua transfer, dan semua pembayarannya tercatat |

## 2. Skenario Lapangan

Hari Kamis ada tiga puluh tagihan yang harus dibayar. Nomor rekening, nama, dan jumlahnya diketik satu per satu di situs bank.

Pada transfer ke-22, dua angka tertukar. Uangnya masuk ke rekening orang lain, dan pemasoknya menagih lagi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Vendor ▸ Pembayaran Batch**, lalu pilih satu yang sudah direkonsiliasi.
2. Cocokkan **Jumlah** batch dengan jumlah semua pembayaran di dalamnya.
3. Lihat **Format File Bank** yang dipakai. Jangan membuat berkasnya lagi.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Vendor ▸ Tagihan**, lalu pilih tagihan yang akan dibayar.
2. Klik **Bayar**. Pilih bank dan metode pembayaran yang sama untuk semuanya. Bila perusahaan menyalakan **Kendali Keuangan**, pembayaran yang mencapai batas langsung menjadi satu batch yang menunggu persetujuan; lanjutkan dari langkah 5.
3. Buka **Vendor ▸ Pembayaran** dan centang pembayaran yang baru dibuat.
4. Klik **Tindakan**, lalu **Buat pembayaran batch**.
5. Periksa daftarnya: nama pemasok, nomor rekening, dan jumlah.
6. Pilih **Format File Bank** yang diterima bank Anda.
7. Klik **Validasi**. Berkasnya dibuat dan batch-nya menjadi **Dikirim**. Bila ada rekening yang kosong, nama penerimanya disebutkan dan berkasnya belum dibuat.
8. Unduh berkasnya, lalu unggah ke internet banking.

> **Estafet ke Manajer:** cocokkan jumlah dan banyaknya transfer di situs bank dengan batch-nya, baru lepaskan. ClickERP tidak mengirim uang; yang mengirim adalah bank Anda.

> **Estafet kembali ke Keuangan:** setelah mutasi bank masuk, cocokkan dengan batch-nya. Lihat [Mutasi bank digabung: satu transfer melunasi banyak tagihan](/help/FIN-L3-01).

## 5. Aturan & Guardrail di Balik Layar

- **Satu batch untuk satu bank, satu metode, dan satu mata uang.** Pembayaran yang berbeda harus dipisah.
- **Satu pembayaran hanya bisa masuk satu batch**, supaya tidak ditransfer dua kali.
- **Berkas tidak dibuat selama ada penerima tanpa rekening,** untuk format apa pun. Isi rekeningnya di kontak penerima, lalu klik **Validasi** lagi. Bila rekeningnya lebih dari satu, pilih sendiri di pembayarannya.
- **Format ISO 20022 juga meminta nomor rekening bank perusahaan** Anda.
- **Batch yang sudah dikirim terkunci.** Yang bisa mengembalikannya ke draf hanya Administrator Akuntansi, dengan alasan dan pernyataan bahwa bank belum memproses berkasnya.
- **Persetujuan bisa diwajibkan** sebelum berkasnya dibuat, mengikuti aturan perusahaan Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Buat pembayaran batch** ditolak | Bank, metode, atau mata uangnya berbeda | Pilih hanya yang sama, lalu buat batch kedua untuk sisanya |
| Bank menolak berkasnya | Formatnya tidak sesuai, atau ada rekening yang salah | Periksa format dan rekening penerimanya. Minta batch-nya dikembalikan ke draf bila isinya harus diubah |
| Berkasnya hilang | Terhapus sebelum diunggah | Klik **Buat Ulang File Ekspor**. Pastikan yang lama belum sempat diunggah |
| Satu transfer gagal, sisanya berhasil | Rekening penerima tutup atau salah | Jangan mengunggah ulang seluruh berkasnya. Bayar yang gagal saja setelah rekeningnya diperbaiki |
| Rekening pemasok tiba-tiba berubah | Bisa jadi penipuan | Telepon pemasok lewat nomor lama yang sudah Anda kenal sebelum mengubahnya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris punya nomor rekening penerima.
- [ ] Jumlah dan banyaknya transfer di bank sama dengan batch-nya.
- [ ] Berkasnya diunggah satu kali.
- [ ] Batch-nya dicocokkan setelah mutasi bank masuk.
