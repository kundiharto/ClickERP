---
id: FIN-L2-01
title: "Tagihan ber-PPN tanpa nomor Faktur Pajak: boleh dikreditkan atau tidak?"
summary: "Kenali tagihan ber-PPN yang belum punya nomor Faktur Pajak, isi nomor dan tanggalnya, lalu hitung ulang masa PPN-nya."
primary_role: finance
related_roles: [purchasing]
department: "Keuangan"
level: L2
category: variation
modules: [account, clickerp_l10n_id_tax]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Faktur Pajak"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Faktur Pajak"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_line"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
  - label: "Buka Masa PPN"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [PPN masukan, faktur pajak, NSFP, kredit pajak, masa PPN, tagihan]
required_permissions: [account.group_account_invoice, clickerp_l10n_id_tax.group_tax_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pajak Indonesia ▸ Faktur Pajak. Baca kolom Kredit dan Catatan/Masalah tanpa mengubah apa pun."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Hitung Ulang dari Pembukuan"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/account_move.py
  - addons/clickerp_l10n_id_tax/models/vat_period.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang memegang pajak |
| **Dibantu oleh** | Pembelian (meminta Faktur Pajak ke pemasok) |
| **Dipakai saat** | Tagihan pemasok memuat PPN, tetapi Faktur Pajaknya belum ada |
| **Yang harus sudah ada** | Tagihannya, dan Faktur Pajak dari pemasok bila sudah terbit |
| **Hasil akhir** | PPN-nya dikreditkan di masa yang benar, atau jelas alasannya bila tidak |

## 2. Skenario Lapangan

Tagihan pemasok masuk tanggal 28 dan segera dicatat. Faktur Pajaknya menyusul seminggu kemudian lewat email, lalu tenggelam di kotak masuk.

Saat masa PPN dihitung, PPN masukannya tidak ikut mengurangi pajak. Perusahaan membayar lebih besar dari seharusnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pajak Indonesia ▸ Faktur Pajak**. Baca kolom **Kredit** dan **Catatan/Masalah**.
2. Buka satu tagihan, lalu tab **Pajak (Indonesia)**. Lihat letak **No. Seri Faktur Pajak** dan **Tanggal Faktur Pajak**.
3. Buka **Masa PPN** bulan berjalan dan baca hasilnya. Jangan menutup masanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat tagihannya seperti biasa. Tanpa Faktur Pajak pun tagihannya boleh direkam, supaya jatuh temponya tidak terlewat.
2. Buka **Pajak Indonesia ▸ Faktur Pajak** dan cari baris yang catatannya menyebut nomornya kosong. Itu daftar yang harus ditagih.
3. Setelah Faktur Pajaknya diterima, buka tagihannya, lalu tab **Pajak (Indonesia)**.
4. Isi **No. Seri Faktur Pajak** dan **Tanggal Faktur Pajak** persis seperti di dokumennya.
5. Buka **Masa PPN** yang sesuai, lalu klik **Hitung Ulang dari Pembukuan**.
6. Pastikan barisnya kini dapat dikreditkan.

> **Estafet ke Pembelian:** kirim daftar tagihan yang nomornya masih kosong, supaya mereka menagih Faktur Pajaknya ke pemasok sebelum masa PPN ditutup.

> **Estafet ke Administrator Pajak:** setelah semua barisnya beres, masanya ditutup olehnya.

## 5. Aturan & Guardrail di Balik Layar

- **Tanpa nomor, PPN tidak dikreditkan otomatis.** Itu disengaja, karena kreditnya tidak bisa dibuktikan.
- **Tanggal Faktur Pajak menentukan masanya.** Bila dikosongkan, yang dipakai tanggal catat tagihannya.
- **Nomor yang sama dari pemasok yang sama ditolak**, supaya satu faktur tidak dikreditkan dua kali.
- **PPN yang memang tidak boleh dikreditkan** ditandai lewat **Kredit Pajak Masukan**, lalu isi alasannya.
- **Faktur yang sudah dikreditkan di masa tertutup terkunci.** Tanggalnya tidak bisa dipindah ke masa lain dan status kreditnya tidak bisa diubah. PPN-nya juga tidak dihitung lagi di masa berikutnya.
- **Faktur yang datang terlambat tetap bisa dikreditkan,** selama belum pernah dikreditkan di masa tertutup.
- **Masa yang sudah ditutup tidak bisa dihitung ulang.** Yang bisa membukanya hanya Administrator Pajak.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nomornya sudah diisi, tetapi tetap tidak dikreditkan | Masanya belum dihitung ulang | Klik **Hitung Ulang dari Pembukuan** di Masa PPN |
| Faktur Pajaknya terbit bulan berikutnya | Pemasok terlambat menerbitkan | Isi tanggal sesuai dokumennya. PPN-nya masuk ke masa itu |
| Tagihannya ditolak karena masanya sudah ditutup | Fakturnya datang terlambat | Tanyakan ke Administrator Pajak masa mana yang dipakai, lalu isi **Tanggal Faktur Pajak** dengan masa itu |
| Tanggal faktur atau status kreditnya ditolak | Fakturnya sudah dihitung di masa yang ditutup | Minta Administrator Pajak membuka kembali masanya bila memang perlu dibetulkan |
| "Nomor" ditolak | Jumlah digitnya salah, atau nomornya sudah dipakai | Cocokkan dengan dokumennya. Tanda titik dan strip boleh ikut |
| Pemasok tidak kunjung mengirim | Pemasoknya bukan pengusaha kena pajak, atau lalai | Tanyakan statusnya. Bila bukan PKP, tagihannya tidak boleh memuat PPN |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor dan tanggalnya sama dengan dokumen Faktur Pajak.
- [ ] Masa PPN-nya sudah dihitung ulang.
- [ ] Tidak ada baris dengan nomor kosong yang belum ditagih ke pemasok.
- [ ] Yang tidak dikreditkan punya alasan tertulis.
