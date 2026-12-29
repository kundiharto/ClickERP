---
id: FIN-L3-05
title: "Transfer masuk tanpa keterangan atau lebih dari tagihannya"
summary: "Cari pemilik uangnya tanpa menebak, dan simpan kelebihannya atas nama pelanggan yang benar."
primary_role: finance
related_roles: [sales-b2b, admin-sales-cs]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_bank_reconcile, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
deep_links:
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [transfer tidak dikenal, lebih bayar, kelebihan transfer, kredit pelanggan, mutasi bank, uang masuk]
required_permissions: [account.group_account_invoice, account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Mutasi yang belum dicocokkan di Rekonsiliasi, bila ada."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Rekonsiliasi otomatis", "Validasi"]
evidence_files:
  - addons/clickerp_bank_reconcile/models/bank_rec.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Penjualan, untuk mengenali pengirimnya |
| **Dipakai saat** | Ada uang masuk yang tidak jelas pemiliknya, atau jumlahnya melebihi faktur |
| **Yang harus sudah ada** | Mutasi bank yang sudah diimpor |
| **Hasil akhir** | Setiap rupiah tercatat atas nama pemiliknya, dan kelebihannya bisa dipakai lagi |

## 2. Skenario Lapangan

Ada setoran tunai Rp 1,5 juta tanpa nama. Karena akhir bulan sudah dekat, uangnya dicatat sebagai pendapatan lain-lain.

Pemiliknya pelanggan yang fakturnya sudah lewat jatuh tempo. Ia ditagih dua kali, lalu mengirim foto bukti setornya dengan kesal.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Rekonsiliasi**, lalu pilih rekeningnya.
2. Klik **Rekonsiliasi** di satu baris. Lihat **Saran**, lalu coba ketik jumlahnya di kotak **Cari**.
3. Klik **Tutup** tanpa menekan **Validasi**.

## 4. Langkah Penyelesaian & Titik Estafet

**Pengirimnya tidak dikenal**

1. Buka barisnya di **Rekonsiliasi**. Cari dengan jumlahnya, lalu dengan potongan nama atau nomor di keterangannya.
2. Bila tidak ketemu, klik **Selidiki** di barisnya. Kasusnya terbuka dengan daftar kandidat dan tenggat. Jangan memilih akun pendapatan.

> **Estafet ke Penjualan:** di kasus itu, klik **Tanyakan ke Penjualan**. Pertanyaannya tampil di Pekerjaan Saya orang yang Anda pilih, dan jawabannya kembali ke kasus.

3. Setelah ada bukti, klik **Konfirmasi Pemilik** dan isi dasarnya. Pilih **Catat pemiliknya saja** untuk langsung memilih fakturnya di Rekonsiliasi, lalu klik **Validasi**.

**Jumlahnya lebih dari tagihan**

4. Buka barisnya di **Rekonsiliasi**, lalu pilih fakturnya.
5. Klik **Lunasi, sisanya kredit** yang diikuti nama pelanggannya. Fakturnya lunas, dan kelebihannya tercatat atas nama pelanggan itu.

> **Estafet ke Penjualan:** tanyakan ke pelanggan, kelebihannya dipakai untuk tagihan lain atau dikembalikan.

6. **Dipakai:** buka faktur lainnya, lalu klik **Tambah** pada kredit yang belum lunas. **Dikembalikan:** transfer uangnya. Setelah mutasinya diimpor, cocokkan dengan kredit itu di **Rekonsiliasi**.

## 5. Aturan & Guardrail di Balik Layar

- **Mutasi yang belum dicocokkan tetap tercatat di bank.** Uangnya duduk di rekening perantara, jadi saldo banknya tetap benar walau pemiliknya belum ketemu.
- **Kelebihannya mengikuti pemilik fakturnya.** Karena itu kreditnya tampil di faktur pelanggan itu berikutnya.
- **Uang tanpa pemilik tidak bisa dicatat sebagai piutang.** Layarnya meminta Anda memilih fakturnya dulu.
- **Tutup bulan menunggu mutasi yang belum dicocokkan,** bila perusahaan memakai tutup buku bulanan. Karena itu cari pemiliknya sejak awal.
- **Pencocokan bisa dibatalkan.** Barisnya terbuka lagi dan fakturnya kembali belum lunas.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Lunasi, sisanya kredit** tidak ada | Yang dipilih milik lebih dari satu pelanggan, atau uangnya tidak lebih | Pilih faktur dari satu pelanggan saja |
| Kelebihan lama tidak muncul di faktur lain | Dulu dibukukan lewat **Selisih / akun** tanpa nama pelanggan | Klik **tampilkan semua**, cari barisnya, klik **Batalkan**, lalu ulangi dari langkah 4 |
| Kelebihannya hanya beberapa ratus rupiah | Pelanggan membulatkan | Isi akun selisih pembulatan di **Selisih / akun**, sesuai kebijakan perusahaan |
| Satu transfer ternyata untuk beberapa faktur | Bukan kelebihan | Klik **Pilih** pada gabungan yang ditawarkan |
| Dua pelanggan mengaku mengirim | Jumlahnya sama | Klik **Sengketakan** di kasusnya, lalu minta bukti transfer yang memuat tanggal dan jam |
| Uangnya salah kirim, bukan pelanggan kita | Salah nomor rekening | Jangan ditransfer balik ke rekening yang disebut lewat chat. Minta pengirim mengurusnya lewat banknya |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada uang masuk yang dicatat sebagai pendapatan hanya karena pemiliknya belum diketahui.
- [ ] Kelebihannya tampil sebagai kredit di faktur pelanggan itu.
- [ ] Setiap baris yang masih terbuka punya kasus dengan penanggung jawab di **Dana Belum Dikenal**.
