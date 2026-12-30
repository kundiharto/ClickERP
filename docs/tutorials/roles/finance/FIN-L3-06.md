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
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Piutang Dihapus"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
deep_links:
  - label: "Buka Umur Piutang"
    url: "/odoo/action-clickerp_account_reports.action_report_aged_receivable"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [piutang tak tertagih, hapus buku, write off, pelanggan bangkrut, macet]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Faktur yang sudah lewat jatuh tempo lebih dari setahun di Umur Piutang."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 4
automation_potential: partial
friction_refs: []
key_buttons: ["Ekspor XLSX"]
evidence_files:
  - addons/clickerp_account_reports/__manifest__.py
  - addons/clickerp_account_followup/models/bad_debt.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Penyetujunya: atasan, Manajer Keuangan, atau pimpinan |
| **Dipakai saat** | Pelanggan tutup, pailit, atau tidak bisa dihubungi setelah ditagih berkali-kali |
| **Yang harus sudah ada** | Riwayat penagihan, bukti bahwa piutangnya tidak tertagih, dan akun bebannya |
| **Hasil akhir** | Fakturnya lunas lewat penghapusan, dan kerugiannya tercatat |

## 2. Skenario Lapangan

Seorang pelanggan menutup usahanya tahun lalu. Fakturnya masih tampil di daftar tagihan, dan setiap bulan ada orang yang meneleponnya.

Di neraca, piutang itu masih dianggap uang yang akan datang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Umur Piutang** dan urutkan dari yang paling lama.
2. Pilih satu pelanggan, lalu baca riwayat penagihannya di fakturnya. Jangan mengklik **Hapus Piutang** saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Kumpulkan buktinya: riwayat tagihan, surat peringatan, dan keterangan bahwa pelanggannya tutup atau tidak bisa dihubungi.
2. Buka fakturnya, lalu klik **Hapus Piutang**. Pilih **Alasan**, unggah **Bukti**, lalu klik **Minta Persetujuan**.

> **Estafet ke penyetuju:** permintaannya memuat umur piutang, jumlah, alasan, dan buktinya. Pilih **Setujui** atau **Tolak**.

3. Setelah disetujui, jurnalnya dibuat sendiri atas nama pelanggannya, dan fakturnya tidak bersisa lagi.
4. Beri tahu Penjualan supaya pelanggan ini tidak diberi termin lagi. Pelanggan yang piutangnya dihapus tidak lagi terhitung menunggak.

## 5. Aturan & Guardrail di Balik Layar

- **Sebelum disetujui, tidak ada yang dibukukan** dan penagihannya tetap berjalan. Yang dihapus adalah sisa saat disetujui.
- **Dihapus bukan berarti dibayar.** Fakturnya tidak menghasilkan komisi, dan tidak terhitung sebagai uang masuk di laporan mana pun.
- **Akun bebannya dipilih sekali** di Pengaturan Akuntansi, bagian **Piutang Tak Tertagih**. Aplikasi tidak membuat akun sendiri.
- **PPN-nya tidak dibalik.** Jangan mengubahnya sendiri sebelum bertanya ke konsultan pajak.
- **Jangan memakai nota kredit.** Nota kredit berarti penjualannya dibatalkan, dan PPN-nya ikut berubah.
- **Belum tentu boleh dikurangkan dari pajak.** Ada syarat dan daftar yang harus dilaporkan. Tanyakan konsultan pajak Anda sebelum tutup tahun, termasuk soal PPN yang sudah disetor.
- **Yang memutuskan orang lain.** Bila penyetujunya belum diatur, keputusannya di atasan pengaju. Manajer Keuangan tanpa atasan memutuskan sendiri, dan itu ditandai.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Akun bebannya belum dipilih | Baru pertama kali dipakai | Manajer Keuangan memilihnya di Pengaturan Akuntansi |
| Tombolnya tidak ada | Fakturnya belum lewat jatuh tempo, atau sudah tidak bersisa | Periksa tanggal jatuh tempo dan sisanya |
| Pelanggannya ternyata membayar setelah dihapus | Usahanya berjalan lagi | Klik **Pulihkan** di fakturnya, lalu catat pembayarannya seperti biasa |
| Yang bermasalah hanya sebagian | Pelanggan sepakat membayar separuh | Terima pembayarannya dulu, lalu hapus sisanya saja |
| Pelanggannya hanya terlambat | Belum benar-benar macet | Jangan dihapus. Ikuti [penagihan bertingkat](/help/FIN-L4-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Buktinya terlampir di pengajuannya, dan fakturnya berpita **Piutang Dihapus**.
- [ ] Fakturnya tidak lagi tampil di **Umur Piutang**.
- [ ] Penjualan tahu pelanggan ini tidak boleh diberi termin.
