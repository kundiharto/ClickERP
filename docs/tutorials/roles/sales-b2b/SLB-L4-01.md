---
id: SLB-L4-01
title: "Baca scorecard sendiri lalu pilih penawaran yang dikejar minggu ini"
summary: "Lihat kekurangan target bulan ini, lalu pilih penawaran terbuka yang paling mungkin menutupnya."
primary_role: sales-b2b
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [clickerp_sales_marketing_report, clickerp_insights]
menu_paths:
  - "Laporan Penjualan ▸ Scorecard Sales"
  - "Insights ▸ Rekomendasi"
deep_links:
  - label: "Buka Scorecard Sales"
    url: "/odoo/action-clickerp_sales_marketing_report.action_page_user"
    required_permissions: [clickerp_sales_marketing_report.group_self]
  - label: "Buka Rekomendasi"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [target, scorecard, penawaran, tindak lanjut, win rate]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Scorecard satu sales yang punya target bulan ini dan puluhan penawaran terbuka."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 4
automation_potential: partial
friction_refs: []
key_buttons: ["Perbarui"]
evidence_files:
  - addons/clickerp_sales_marketing_report/models/page.py
  - addons/clickerp_sales_marketing_report/lib/metrics.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales, untuk angkanya sendiri |
| **Dibaca juga oleh** | Ketua tim dan Manajer Penjualan |
| **Dipakai saat** | Awal minggu, terutama mulai pertengahan bulan |
| **Yang harus sudah ada** | Target bulan ini sudah diisi oleh manajer |
| **Hasil akhir** | Daftar pendek penawaran yang dikejar minggu ini, masing-masing punya jadwal |

## 2. Skenario Lapangan

Tanggal 28, seorang sales baru membuka angkanya. Penjualannya kurang 40 juta dari target.

Tiga penawaran yang cukup untuk menutupnya sudah dikirim sejak tanggal 5. Dua sudah lewat masa berlaku, dan satu pelanggan sudah membeli di tempat lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Masuk sebagai sales, lalu buka **Laporan Penjualan ▸ Scorecard Sales**.
2. Ganti bulannya beberapa kali. Cari satu bulan yang **Penjualan Bersih**-nya belum mencapai target.
3. Baca kolom **Sisa**. Daftar penawarannya hanya tampil untuk bulan berjalan.

Menyaring dan membaca tidak mengubah data.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Scorecard Sales**. Pastikan periodenya **Bulanan** dan bulannya benar. Klik **Perbarui** bila jamnya sudah lama.
2. Di **Target dan Pencapaian**, baca kolom **Sisa**. Dahulukan metrik yang sisanya besar dan **Bobot**-nya besar.
3. Bagi sisanya dengan **Win Rate** untuk perkiraan kasar nilai penawaran yang perlu dikejar. Sisa 40 juta dengan Win Rate 20% berarti sekitar 200 juta.
4. Di **Penawaran untuk Dikejar**, pilih sampai nilainya cukup. Klik **Jadwalkan Tindak Lanjut** di tiap barisnya, lalu simpan untuk minggu ini.

> **Estafet ke Manajer Penjualan:** bila seluruh penawaran terbuka pun tidak cukup, katakan sekarang. Yang dibutuhkan adalah prospek baru, bukan tindak lanjut.

## 5. Aturan & Guardrail di Balik Layar

- **Penjualan Bersih dihitung dari faktur, bukan pesanan.** Pesanan yang dikonfirmasi tanggal 29 tetapi difakturkan bulan depan masuk ke bulan depan.
- **Win Rate dihitung dari jumlah penawaran, bukan nilainya.** Karena itu hasil bagi di langkah 3 hanya patokan.
- **Urutan daftarnya tetap:** yang masa berlakunya hampir habis, lalu yang barangnya siap, lalu yang nilainya terbesar. Sebabnya ditulis di kolom **Keterangan**.
- **Yang tampil hanya penawaran terkirim,** paling banyak sepuluh, dan hanya selama target uangnya belum tercapai.
- **Skor satu metrik paling tinggi 120%.** Satu metrik yang sangat bagus tidak bisa menutup yang lain sepenuhnya.
- **Sales hanya melihat angkanya sendiri** dan tidak bisa mengubah targetnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Belum ada target" | Target bulan ini belum diisi | Minta Manajer Penjualan mengisinya di menu **Target** |
| Pesanan sudah banyak, tetapi Penjualan Bersih rendah | Barangnya belum dikirim atau belum difakturkan | Tanyakan ke Admin Penjualan. Mungkin yang dikejar adalah pengiriman, bukan penawaran |
| **Penawaran untuk Dikejar** tidak ada | Targetnya sudah tercapai, bulannya bukan bulan berjalan, atau targetnya bukan rupiah | Lihat penawarannya di **Sales ▸ Order ▸ Penawaran** |
| Penawaran terbesar sudah lewat masa berlaku | Terlalu lama tidak ditindaklanjuti | Pastikan pelanggan masih butuh, lalu klik **Buat Revisi** dengan harga dan masa berlaku baru |
| Angkanya terasa salah | Ada dokumen yang tercatat atas nama lain | Klik angkanya di **Semua Metrik** untuk melihat dokumennya |

## 7. Checklist Selesai dengan Benar

- [ ] Kekurangan target sudah diketahui dalam rupiah.
- [ ] Nilai penawaran yang dipilih cukup untuk menutupnya menurut patokan di langkah 3.
- [ ] Setiap penawaran yang dipilih punya aktivitas terjadwal di minggu ini.
