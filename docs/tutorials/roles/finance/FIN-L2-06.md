---
id: FIN-L2-06
title: "Menagih instansi atau BUMN yang memungut PPN sendiri"
summary: "Atur sekali di kontak pelanggan supaya fakturnya memakai kode transaksi yang benar dan PPN-nya tidak ikut ditagih."
primary_role: finance
related_roles: [sales-proyek, admin-sales-cs]
department: "Keuangan"
level: L2
category: variation
modules: [account, clickerp_l10n_id_tax]
menu_paths:
  - "Kontak ▸ Kontak"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN"
deep_links:
  - label: "Buka Kontak"
    url: "/odoo/contacts"
    required_permissions: [base.group_partner_manager, base.group_user_regular]
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Masa PPN"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [pemungut ppn, wapu, bendahara, bumn, kode transaksi 02, kode transaksi 03, instansi]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Pelanggan instansi atau BUMN yang membayar tanpa PPN."
last_verified_at: "2026-12-30"
friction_level: moderate
current_step_count: 5
automation_potential: partial
friction_refs: [FRIC-TAX-07]
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/account_move.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Keuangan yang membuat faktur |
| **Dibantu oleh** | Sales, yang memastikan status pelanggannya |
| **Dipakai saat** | Pelanggannya bendahara pemerintah, BUMN, atau badan lain yang memungut PPN |
| **Yang harus sudah ada** | Kepastian tertulis dari pelanggan bahwa mereka pemungut, dan jenisnya |
| **Hasil akhir** | Tagihannya tanpa PPN, dan Faktur Pajaknya berkode 02 atau 03 |

## 2. Skenario Lapangan

Rumah sakit daerah membayar tagihan tanpa PPN-nya, karena mereka menyetor PPN itu sendiri.

Di pembukuan, faktur itu tampak kurang bayar. Setiap bulan bagian penagihan menagih sisa yang tidak akan pernah dibayar, dan Faktur Pajaknya ditolak karena kodenya salah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu kontak perusahaan. Cari **Posisi Fiskal** di tab **Sales & Purchase**, lalu **Kode Transaksi Faktur** di tab **Penagihan**.
2. Lihat pilihannya, lalu tinggalkan tanpa menyimpan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan ke pelanggan: apakah mereka memungut PPN, dan sebagai apa? Bendahara pemerintah memakai kode **02**, BUMN dan pemungut lain memakai kode **03**.
2. Buka kontak perusahaannya. Di tab **Sales & Purchase**, isi **Posisi Fiskal** dengan **Pemungut PPN**.
3. Buat fakturnya. Pajak di barisnya berganti menjadi versi pemungut, dan totalnya tanpa PPN.
4. Bila muncul kotak kuning **Kode Faktur Pajaknya belum sesuai**, klik **Instansi Pemerintah (02)** atau **BUMN atau Pemungut Lain (03)**. Pilihan itu diingat di kontaknya, jadi faktur berikutnya langsung benar. Setelah itu klik **Konfirmasi**.
5. Saat pembayarannya masuk, cocokkan dengan nilai tanpa PPN itu. Fakturnya langsung lunas.

> **Estafet ke petugas pajak:** minta bukti setor PPN dari pelanggan dan simpan bersama fakturnya, karena PPN itu tampil di kolom **PPN Dipungut Pemungut** pada Masa PPN.

## 5. Aturan & Guardrail di Balik Layar

- **Pajaknya mengikuti Posisi Fiskal, kodenya mengikuti kontak.** Kotak kuning muncul selama keduanya belum sejalan.
- **Kotak kuningnya tidak menahan konfirmasi.** Faktur yang terlanjur dikonfirmasi masih bisa dibetulkan dengan tombol yang sama, selama Faktur Pajaknya belum dibuat.
- **Penawaran yang sudah dibuat sebelum kontaknya diatur tidak berubah sendiri.** Periksa pajaknya sebelum difakturkan.
- **Batas nilai dan daftar pemungut diatur peraturan pajak dan bisa berubah.** Pastikan dengan konsultan pajak Anda sebelum memakai kode 02 atau 03.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol 02 dan 03 ditolak | Faktur Pajaknya sudah dibuat dengan kode lama | Ganti dulu di Coretax, lalu terbitkan ulang fakturnya |
| Total fakturnya masih termasuk PPN | Kontaknya diatur setelah fakturnya dibuat | Pilih lagi pelanggannya di faktur draf, atau ganti pajak di barisnya |
| Pelanggan membayar penuh dengan PPN | Ternyata bukan pemungut, atau nilainya di bawah batas | Jangan diterima sebagai kelebihan. Betulkan fakturnya lewat nota kredit |
| Sisa piutang sebesar PPN sudah terlanjur ada | Faktur lama ditagih dengan PPN | Buat nota kredit, lalu terbitkan ulang dengan kode yang benar |

## 7. Checklist Selesai dengan Benar

- [ ] Kode transaksi di fakturnya 02 atau 03.
- [ ] Total tagihannya sama dengan yang akan dibayar pelanggan.
- [ ] Bukti setor PPN dari pelanggan sudah diminta.
