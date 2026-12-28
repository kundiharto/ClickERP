---
id: FIN-L2-09
title: "Pinjaman bank: catat pencairannya dan biarkan angsurannya berjalan sendiri"
summary: "Uang yang masuk tercatat sebagai utang, lalu pokok dan bunganya terpisah otomatis setiap bulan."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L2
category: variation
modules: [clickerp_account_loan, clickerp_bank_reconcile]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Pinjaman"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Manajemen ▸ Analisis Pinjaman"
deep_links:
  - label: "Buka Pinjaman"
    url: "/odoo/action-clickerp_account_loan.action_loan"
    required_permissions: [account.group_account_user, clickerp_roles.role_auditor]
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Analisis Pinjaman"
    url: "/odoo/action-clickerp_account_loan.action_loan_analysis"
    required_permissions: [account.group_account_readonly]
tags: [pinjaman, kredit bank, angsuran, bunga, leasing, cicilan kendaraan]
required_permissions: [account.group_account_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Jadwal angsuran dari pinjaman draf yang belum divalidasi."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Hitung", "Validasi", "Tutup"]
evidence_files:
  - addons/clickerp_account_loan/models/loan.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Direktur, yang menandatangani perjanjiannya |
| **Dipakai saat** | Perusahaan mendapat kredit bank atau pembiayaan kendaraan |
| **Yang harus sudah ada** | Perjanjian kredit: jumlah, bunga setahun, lama, dan tanggal mulainya |
| **Hasil akhir** | Utangnya turun tiap bulan sebesar pokoknya, dan bunganya masuk biaya |

## 2. Skenario Lapangan

Perusahaan mengambil kredit untuk mobil pengiriman. Tiap bulan angsurannya dibukukan sebagai biaya kendaraan.

Setahun kemudian bank meminta laporan keuangan. Utangnya masih tertulis penuh, padahal sudah dicicil dua belas kali.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pinjaman ▸ Baru**. Isi jumlah, bunga setahun, dan durasinya, lalu klik **Hitung**.
2. Baca jadwalnya: pokok dan bunga tiap bulan terpisah.
3. **Jangan klik Validasi.** Hapus drafnya setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Pinjaman ▸ Baru**. Isi nama, jumlah, bunga setahun, durasi, dan tanggal mulainya.
2. Pilih metodenya. **Anuitas** berarti angsurannya tetap. **Pokok Tetap** berarti angsurannya makin kecil.
3. Periksa akun utang, akun bunga, dan akun pembayarannya. Untuk akun pembayaran, pilih rekening bank yang menerima pinjaman dan membayar angsurannya.
4. Klik **Hitung**, lalu bandingkan dengan jadwal dari bank. Bila cocok, klik **Validasi**.
5. **Cocokkan pencairannya.** Setelah mutasi banknya diimpor, buka pinjamannya. Di kotak kuning **Pencairan belum dicatat**, klik **Cocokkan**.
6. **Cocokkan angsurannya tiap bulan** dengan cara yang sama. Satu klik membukukan pokok dan bunganya sekaligus. Bila mutasinya Anda bukukan dari **Rekonsiliasi** ke akun utang, angsurannya dikenali sendiri.
7. Setelah lunas, klik **Tutup**.

> **Estafet ke pimpinan:** sebutkan sisa pokok dan total bunganya sekali setahun. Angkanya ada di **Analisis Pinjaman**.

## 5. Aturan & Guardrail di Balik Layar

- **Uangnya dicatat satu kali.** Bila rekeningnya memakai mutasi bank, pencairan dan angsurannya menunggu mutasinya, dan entri drafnya tidak bisa diposting dari samping. Kas dan rekening tanpa mutasi tetap diposting sendiri pada tanggalnya.
- **Pengingatnya satu per pinjaman,** bila angsurannya menunggu lebih dari tiga hari. Jumlah harinya diatur di Pengaturan Akuntansi.
- **Yang ditawarkan hanya mutasi yang jumlahnya pas.** Bila bank memotong provisi, bukukan utangnya penuh dan potongannya ke biaya di **Rekonsiliasi**.
- **Hanya bunganya yang menjadi biaya.** Pokoknya mengurangi utang.
- **Angsuran yang belum jatuh tempo tetap draf** sampai tanggalnya.
- **Pinjaman tidak bisa ditutup** selama masih ada angsuran yang belum dibukukan.
- **Hitungan bank bisa berbeda beberapa rupiah,** misalnya karena bunga harian. Ikuti jadwal bank.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Total angsurannya beda dengan jadwal bank | Metode atau tanggal mulainya berbeda | Ubah selagi masih draf, lalu klik **Hitung** lagi |
| Utangnya minus di neraca | Pencairannya belum dicatat | Pakai saringan **Pencairan Belum Dicatat**, lalu kerjakan langkah 5 |
| Pinjaman lama memakai **Dana Dalam Perjalanan** | Uangnya dibukukan lebih dulu di akun perantara | Cocokkan mutasinya dengan akun itu di **Rekonsiliasi**, jangan ke akun utang |
| Angsurannya lebih besar atau lebih kecil dari jadwal | Bunga bank berubah | Bukukan mutasinya di **Rekonsiliasi**, lalu klik **Sudah Dibukukan** di baris angsurannya |
| Uangnya tidak lewat mutasi bank | Dibayar tunai atau dari rekening lain | Klik **Catat Tanpa Mutasi** |
| Pinjaman lama bertanda **Pencairan belum dicatat** | Uangnya sudah ada di saldo awal | Klik **Sudah Dicatat Sebelumnya** |
| Dilunasi lebih awal | Masih ada angsuran draf | Hapus entri draf yang tersisa, catat pelunasan dan dendanya dengan entri jurnal, lalu klik **Tutup** |
| Bunganya mengambang dan berubah di tengah jalan | Jadwalnya hanya untuk satu bunga | Tutup yang lama sampai bulan perubahan, lalu buat pinjaman baru sebesar sisa pokoknya |

## 7. Checklist Selesai dengan Benar

- [ ] Sisa pokok di layar sama dengan surat dari bank.
- [ ] Pencairannya tercatat di akun utang, bukan pendapatan.
- [ ] Tidak ada angsuran lama yang masih draf.
