---
id: FIN-L4-06
title: "Cukupkah uangnya sampai akhir bulan depan"
summary: "Susun perkiraan empat minggu dari piutang, utang, dan gaji, lalu putuskan sebelum saldonya menipis."
primary_role: finance
related_roles: [manajer-direksi, sales-b2b, purchasing]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_account_reports, clickerp_account_reports_extra, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Umur Piutang"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Umur Hutang"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Statement ▸ Laporan Arus Kas"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Manajemen ▸ Analisis Arus Kas"
deep_links:
  - label: "Buka Umur Piutang"
    url: "/odoo/action-clickerp_account_reports.action_report_aged_receivable"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Umur Hutang"
    url: "/odoo/action-clickerp_account_reports.action_report_aged_payable"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Laporan Arus Kas"
    url: "/odoo/action-clickerp_account_reports_extra.action_report_cash_flow"
    required_permissions: [account.group_account_basic, account.group_account_readonly]
  - label: "Buka Analisis Arus Kas"
    url: "/odoo/cashflow-analysis"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [arus kas, cash flow, prakiraan, saldo bank, likuiditas, bayar pemasok]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Saldo bank hari ini, Umur Piutang, dan Umur Hutang."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-FCS-01]
key_buttons: ["Ekspor XLSX"]
evidence_files:
  - docs/modul/keuangan.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan atau Manajer Keuangan |
| **Dibantu oleh** | Direktur, yang memutuskan prioritasnya |
| **Dipakai saat** | Tiap Senin pagi, dan sebelum pembelian besar |
| **Yang harus sudah ada** | Mutasi bank yang sudah dicocokkan sampai kemarin |
| **Hasil akhir** | Satu lembar berisi perkiraan saldo empat minggu ke depan |

## 2. Skenario Lapangan

Penjualan bulan ini tertinggi sepanjang tahun. Tiga hari sebelum gajian, saldo bank ternyata tidak cukup.

Uangnya ada, tetapi masih berupa piutang. Dua tagihan pemasok baru saja dibayar lebih awal dari jatuh temponya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Analisis Arus Kas**, lalu lihat uang masuk dan keluar dua belas bulan terakhir.
2. Buka **Umur Hutang** dan jumlahkan yang jatuh tempo dalam 30 hari. Tidak ada data yang berubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat saldo semua rekening hari ini dari **Dashboard** akuntansi.
2. Buka **Umur Piutang**, lalu **Ekspor XLSX**. Bagi ke empat minggu menurut jatuh temponya.
3. **Kurangi dengan kebiasaan nyata.** Pelanggan yang biasanya terlambat dua minggu dipindahkan dua minggu ke belakang. Yang sudah macet tidak dihitung.
4. Buka **Umur Hutang**, lalu bagi dengan cara yang sama.
5. Tambahkan yang tidak ada di laporan: gaji, BPJS, pajak, angsuran, sewa, dan DP ke pemasok yang sudah dijanjikan.
6. Hitung saldo akhir tiap minggu. Tandai minggu yang di bawah batas aman, misalnya satu kali gaji sebulan.
7. Bila ada yang merah, putuskan hari itu: tagih lebih awal, minta DP, geser pembayaran, atau tunda pembelian.

> **Estafet ke Penjualan dan Pembelian:** beri nama pelanggan yang harus ditagih dan pembelian yang ditunda, bukan hanya angkanya.

## 5. Aturan & Guardrail di Balik Layar

- **Aplikasi belum membuat prakiraannya sendiri.** Laporan arus kas dan analisisnya hanya memperlihatkan yang sudah terjadi.
- **Laba bukan uang.** Faktur menambah laba saat diterbitkan, sedangkan uangnya datang saat dibayar.
- **Bayar pada jatuh temponya,** bukan saat tagihannya datang, kecuali ada potongan.
- **Angkanya hanya sebaik pencocokan banknya.** Mutasi yang belum dicocokkan membuat piutang tampak lebih besar.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Perkiraannya selalu terlalu bagus | Piutang dianggap masuk tepat waktu | Pakai rata-rata keterlambatan tiap pelanggan |
| Satu pelanggan menentukan semuanya | Piutangnya terlalu besar di satu tempat | Buat dua versi: bila ia membayar, dan bila tidak |
| THR atau pajak tahunan terlupa | Tidak muncul di Umur Hutang | Simpan daftar kewajiban tahunan dan salin tiap menyusun |
| Harus meminjam | Kekurangannya lebih dari sebulan | Siapkan dari sekarang. Bank butuh waktu, dan meminta [data yang sama dengan auditor](/help/MGT-L4-10) |

## 7. Checklist Selesai dengan Benar

- [ ] Ada satu angka saldo perkiraan untuk tiap minggu.
- [ ] Minggu yang kurang sudah punya keputusan dan penanggung jawab.
- [ ] Perkiraan minggu lalu dibandingkan dengan kenyataannya.
