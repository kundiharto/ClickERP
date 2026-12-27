---
id: FIN-L3-06
title: "Pelanggan bangkrut atau menghilang: hapus piutang tak tertagih"
summary: "Keluarkan piutang yang tidak akan dibayar dari daftar tagihan, dengan persetujuan dan bukti yang bisa ditelusuri."
primary_role: finance
related_roles: [manajer-direksi, sales-b2b]
department: "Keuangan"
level: L3
category: edge_case
modules: [account, clickerp_account_reports]
menu_paths:
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Umur Piutang"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Entri Jurnal"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
deep_links:
  - label: "Buka Umur Piutang"
    url: "/odoo/action-clickerp_account_reports.action_report_aged_receivable"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Entri Jurnal"
    url: "/odoo/entries"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [piutang tak tertagih, hapus buku, write off, pelanggan bangkrut, macet]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Faktur yang sudah lewat jatuh tempo lebih dari setahun di Umur Piutang."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-BAD-01]
key_buttons: ["Ekspor XLSX", "Konfirmasi"]
evidence_files:
  - addons/clickerp_account_reports/__manifest__.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Direktur atau pemilik, yang memutuskan |
| **Dipakai saat** | Pelanggan tutup, pailit, atau tidak bisa dihubungi setelah ditagih berkali-kali |
| **Yang harus sudah ada** | Riwayat penagihan, dan keputusan tertulis untuk menghapusnya |
| **Hasil akhir** | Fakturnya lunas lewat penghapusan, dan kerugiannya tercatat |

## 2. Skenario Lapangan

Seorang pelanggan menutup usahanya tahun lalu. Fakturnya masih tampil di daftar tagihan, dan setiap bulan ada orang yang meneleponnya.

Di neraca, piutang itu masih dianggap uang yang akan datang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Umur Piutang** dan urutkan dari yang paling lama.
2. Pilih satu pelanggan, lalu baca riwayat penagihannya di fakturnya. Tidak perlu membuat jurnal apa pun untuk latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Kumpulkan buktinya: riwayat tagihan, surat peringatan, dan keterangan bahwa pelanggannya tutup atau tidak bisa dihubungi.
2. Minta keputusan tertulis dari direktur atau pemilik, lalu lampirkan di fakturnya.

> **Estafet ke pimpinan:** sertakan umur piutang, jumlahnya, dan apa saja yang sudah dicoba.

3. Tentukan akun bebannya bersama Manajer Keuangan. Bila belum ada akun khusus piutang tak tertagih, minta dibuatkan sekali, supaya tidak tercampur dengan beban lain.
4. Buka **Entri Jurnal ▸ Baru**. Baris pertama: debit akun beban itu. Baris kedua: kredit **Piutang Dagang** dengan **nama pelanggannya**. Lampirkan keputusannya, lalu konfirmasi.
5. Buka fakturnya, lalu klik **Tambah** pada kredit yang tampil di bawah totalnya. Fakturnya menjadi lunas.
6. Tulis di catatan faktur bahwa lunasnya karena dihapus, bukan dibayar.
7. Beri tahu Penjualan supaya pelanggan ini tidak diberi termin lagi.

## 5. Aturan & Guardrail di Balik Layar

- **Nama pelanggan di baris piutang wajib diisi.** Tanpa itu kreditnya tidak muncul di fakturnya.
- **Jangan memakai nota kredit.** Nota kredit berarti penjualannya dibatalkan, dan PPN-nya ikut berubah.
- **Belum tentu boleh dikurangkan dari pajak.** Ada syarat dan daftar yang harus dilaporkan. Tanyakan konsultan pajak Anda sebelum tutup tahun, termasuk soal PPN yang sudah disetor.
- **Pisahkan yang memutuskan dan yang mencatat.** Orang yang menagih jangan menghapus sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kreditnya tidak tampil di faktur | Nama pelanggan kosong atau berbeda | Balikkan entrinya, lalu buat lagi dengan nama yang sama persis |
| Pelanggannya ternyata membayar setelah dihapus | Usahanya berjalan lagi | Batalkan pengaitan kredit di fakturnya dan balikkan entrinya, lalu cocokkan uangnya dengan fakturnya |
| Yang bermasalah hanya sebagian | Pelanggan sepakat membayar separuh | Terima pembayarannya dulu, lalu hapus sisanya saja |
| Pelanggannya hanya terlambat | Belum benar-benar macet | Jangan dihapus. Ikuti [penagihan bertingkat](/help/FIN-L4-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Keputusan tertulisnya terlampir di jurnal dan fakturnya.
- [ ] Fakturnya tidak lagi tampil di **Umur Piutang**.
- [ ] Penjualan tahu pelanggan ini tidak boleh diberi termin.
