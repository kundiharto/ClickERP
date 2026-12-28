---
id: FIN-L1-06
title: "Kas kecil: catat pengeluaran tunai dan isi ulang tanpa selisih"
summary: "Bensin, parkir, dan materai tercatat dengan bukti, dan uang di laci selalu sama dengan saldonya."
primary_role: finance
related_roles: [hr-ga, manajer-direksi]
department: "Keuangan"
level: L1
category: daily_ops
modules: [clickerp_petty_cash, clickerp_bank_reconcile]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Kas Kecil"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
  - "Keuangan & Akuntansi ▸ Dashboard"
deep_links:
  - label: "Buka Kas Kecil"
    url: "/odoo/kas-kecil"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Dashboard Akuntansi"
    url: "/odoo/accounting"
    required_permissions: [account.group_account_basic]
tags: [kas kecil, petty cash, uang tunai, bensin, parkir, isi ulang kas]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Layar Kas Kecil: saldo dan mutasinya bulan ini."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 3
automation_potential: partial
friction_refs: [FRIC-CASH-01]
key_buttons: ["Catat Pengeluaran", "Isi Ulang", "Hitung Laci"]
evidence_files:
  - addons/clickerp_petty_cash/models/journal.py
  - docs/modul/keuangan.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Orang yang memegang laci kas, dan Manajer Keuangan untuk selisihnya |
| **Dipakai saat** | Ada pengeluaran tunai kecil, dan saat uang di laci hampir habis |
| **Yang harus sudah ada** | Jurnal Kas Kecil, dan bon tiap pengeluaran |
| **Hasil akhir** | Saldo Kas Kecil sama dengan uang yang dihitung di laci |

## 2. Skenario Lapangan

Laci kas diisi dua juta tiap bulan. Bonnya ada yang hilang, dan sebagian ditulis di kertas kosong.

Saat laci dihitung, uangnya kurang tiga ratus ribu. Tidak ada yang tahu hari mana mulai selisih.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kas Kecil**. Baca saldonya, lalu lihat kolom **Saldo** di tiap baris.
2. Klik **Belum Ada Bon** untuk melihat pengeluaran yang bonnya belum dilampirkan. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Uang keluar:** klik **Catat Pengeluaran**. Isi untuk apa dan jumlahnya, lalu lampirkan foto bonnya. Jenis biayanya terisi sendiri bila keperluannya pernah dicatat. Bonnya banyak? Klik **Simpan & Catat Lagi**.
2. **Laci diisi lagi:** klik **Isi Ulang** setelah uangnya benar-benar masuk ke laci. Jumlahnya terisi sebesar yang terpakai, bila **Isi Laci Penuh** sudah diatur.
3. **Seminggu sekali:** klik **Hitung Laci**, lalu isi uang yang ada. Bila sama, selesai. Bila berbeda, isi penyebabnya.

> **Estafet ke Manajer Keuangan:** selisihnya menunggu keputusan orang lain. Bila bonnya ketemu, klik **Hitung Ulang**, catat pengeluarannya, lalu hitung lagi. Bila memang hilang, ia mengklik **Setujui Selisih**.

Saat penarikan uangnya muncul di mutasi bank, pasangannya ditawarkan di **Rekonsiliasi**. Cukup dicocokkan.

## 5. Aturan & Guardrail di Balik Layar

- **Membayar tagihan dengan jurnal Kas Kecil langsung mengurangi saldonya.** Manajer Keuangan bisa mematikannya di **Atur Laci**.
- **Pengeluaran yang melebihi isi laci ditolak.** Biasanya artinya isi ulangnya belum dicatat.
- **Yang menghitung tidak menyetujui selisihnya sendiri,** kecuali tidak ada Manajer Keuangan lain. Selisih kecil bisa langsung dibukukan bila batasnya diisi di **Atur Laci**.
- **Selisih yang sudah usang tidak bisa disetujui.** Bila saldonya berubah setelah dihitung, lacinya harus dihitung lagi.
- **Yang memegang uang dan yang mencatat sebaiknya dua orang.** Aplikasi tidak memaksakannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Uangnya kurang | Bon hilang atau belum diganti | Cari hari itu juga. Bila tidak ketemu, simpan hitungannya beserta penyebabnya |
| Jumlahnya salah dicatat | Salah ketik | Klik barisnya untuk membuka entrinya, kembalikan ke draf, lalu batalkan. Catat ulang dari layar Kas Kecil |
| Tidak ada bon, misalnya parkir | Memang tidak diberi | Tetap catat. Barisnya ditandai **Belum ada**, dan slip pengganti bon bisa dilampirkan di entrinya |
| Penarikan di mutasi bank tidak menawarkan pasangan | Isi ulangnya belum dicatat, atau jumlahnya berbeda | Catat **Isi Ulang** sebesar uang yang ditarik, lalu buka lagi mutasinya |
| Karyawan memakai uang sendiri | Bukan uang kas | Pakai [penggantian biaya](/help/FIN-L1-03), bukan kas kecil |

## 7. Checklist Selesai dengan Benar

- [ ] Hitungan laci minggu ini sudah disimpan, dan tidak ada selisih yang menunggu.
- [ ] Angka di **Belum Ada Bon** sudah dijelaskan.
- [ ] Isi laci sudah kembali ke batasnya.
