---
id: FIN-L4-06
title: "Cukupkah uangnya sampai akhir bulan depan"
summary: "Baca perkiraan saldo 13 minggu ke depan, lalu putuskan sebelum saldonya turun di bawah batas aman."
primary_role: finance
related_roles: [manajer-direksi, sales-b2b, purchasing]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_cash_forecast, clickerp_account_reports, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Laporan ▸ Manajemen ▸ Prakiraan Arus Kas"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Jadwal Pembayaran"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Pengeluaran Rutin"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Partner ▸ Umur Piutang"
deep_links:
  - label: "Buka Prakiraan Arus Kas"
    url: "/odoo/prakiraan-arus-kas"
    required_permissions: [account.group_account_user, account.group_account_readonly]
  - label: "Buka Jadwal Pembayaran"
    url: "/odoo/jadwal-pembayaran"
    required_permissions: [account.group_account_user]
  - label: "Buka Pengeluaran Rutin"
    url: "/odoo/action-clickerp_cash_forecast.action_cash_routine"
    required_permissions: [account.group_account_user]
  - label: "Buka Umur Piutang"
    url: "/odoo/action-clickerp_account_reports.action_report_aged_receivable"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [arus kas, cash flow, prakiraan, saldo bank, likuiditas, bayar pemasok]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Saldo bank hari ini dan minggu dengan saldo terendah."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 2
automation_potential: partial
friction_refs: []
key_buttons: ["Keluarkan", "Kembalikan", "Pengeluaran Rutin"]
evidence_files:
  - addons/clickerp_cash_forecast/models/sources.py
  - addons/clickerp_cash_forecast/models/plan.py
  - addons/clickerp_cash_forecast/static/src/cash_forecast.xml
  - addons/clickerp_cash_forecast/views/cash_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan atau Manajer Keuangan |
| **Dibantu oleh** | Direktur, yang memutuskan prioritasnya |
| **Dipakai saat** | Tiap Senin pagi, dan sebelum pembelian besar |
| **Yang harus sudah ada** | Mutasi bank yang sudah dicocokkan sampai kemarin |
| **Hasil akhir** | Keputusan untuk tiap minggu yang saldonya di bawah batas aman |

## 2. Skenario Lapangan

Penjualan bulan ini tertinggi sepanjang tahun. Tiga hari sebelum gajian, saldo bank ternyata tidak cukup.

Uangnya ada, tetapi masih berupa piutang. Dua tagihan pemasok baru saja dibayar lebih awal dari jatuh temponya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Prakiraan Arus Kas** dan cari minggu dengan saldo terendah.
2. Klik angka **Keluar** di minggu itu. Lihat tagihan mana yang paling besar. Tidak ada data yang berubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Prakiraan Arus Kas**. Kalimat di atasnya langsung menyebut apakah saldonya cukup, dan mulai minggu mana kurangnya.
2. Klik angka **Masuk** atau **Keluar** di minggu yang kurang. Daftar dokumennya terbuka, dari yang terbesar.
3. Anda tahu tanggal yang lebih pasti, misalnya pelanggan sudah berjanji? Klik **Geser**, lalu pilih tanggalnya. Yang tidak akan terjadi: klik **Keluarkan**. Dokumennya sendiri tidak berubah.
4. Banyak tagihan yang perlu digeser? Buka **Jadwal Pembayaran**, centang tagihannya, lalu ubah **Rencana Bayar** di salah satunya. Prakiraannya langsung ikut.
5. Masih kurang? Putuskan hari itu juga: tagih lebih awal, minta DP, geser pembayaran, atau tunda pembelian.

> **Estafet ke Penjualan dan Pembelian:** beri nama pelanggan yang harus ditagih dan pembelian yang ditunda, bukan hanya angkanya.

**Sekali saja di awal:** klik **Pengeluaran Rutin** dan isi yang pasti dibayar tetapi belum ada tagihannya, misalnya sewa kantor, THR, atau pajak tahunan. Isi **Dibayar ke** bila nanti ada tagihannya, supaya tidak terhitung dua kali. Nyalakan **Siapkan Tagihan** bila draf tagihannya ingin dibuatkan tujuh hari sebelumnya.

## 5. Aturan & Guardrail di Balik Layar

- **Yang dihitung hanya yang sudah menjadi janji:** piutang, utang, order pembelian yang belum ditagih, gaji, pesangon yang sudah disetujui, BPJS, pajak, angsuran, dan pengeluaran rutin. Penjualan yang belum terjadi tidak ditebak, jadi minggu-minggu terakhir selalu tampak lebih rendah.
- **Piutang mengikuti kebiasaan bayar pelanggannya,** bukan jatuh temponya. Kolom **Hati-hati** memakai kebiasaan yang lebih lambat.
- **Yang terlambat lebih dari 90 hari tidak dihitung.** Daftarnya ada di bagian **Yang tidak dihitung**.
- **Gaji tampil sebagai satu jumlah.** Nama dan gaji per orang tidak ditampilkan.
- **Batas amannya satu kali gaji sebulan.** Manajer Keuangan bisa mengubahnya di **Pengaturan**, dan ia mendapat tugas di Pekerjaan Saya bila saldonya diperkirakan turun di bawah batas itu dalam enam minggu.
- **Geser dan Keluarkan berlaku untuk semua yang membuka layar ini.** Nama yang mengubahnya tercatat di barisnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Piutangnya tampak terlalu besar | Mutasi bank belum dicocokkan. Jumlahnya disebut di bagian bawah layar | Cocokkan mutasinya dulu, lalu muat ulang |
| Satu pelanggan menentukan semuanya | Piutangnya terlalu besar di satu tempat | Klik **Keluarkan** di barisnya, lihat hasilnya, lalu klik **Kembalikan** |
| THR atau pajak tahunan belum terlihat | Belum ada dokumennya | Tambahkan di **Pengeluaran Rutin** dengan pilihan **Tiap Tahun** |
| Order lama masih terhitung | Barangnya tidak jadi datang | Batalkan sisanya di order pembeliannya, atau klik **Keluarkan** |
| Harus meminjam | Kekurangannya lebih dari sebulan | Siapkan dari sekarang. Bank butuh waktu, dan meminta [data yang sama dengan auditor](/help/MGT-L4-10) |

## 7. Checklist Selesai dengan Benar

- [ ] Mutasi bank sudah dicocokkan sampai kemarin.
- [ ] Minggu yang kurang sudah punya keputusan dan penanggung jawab.
- [ ] Perkiraan minggu lalu dibandingkan dengan kenyataannya.
