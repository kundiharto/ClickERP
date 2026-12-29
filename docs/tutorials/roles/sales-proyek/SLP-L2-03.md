---
id: SLP-L2-03
title: "Catat proyek tender sebelum pembelinya diketahui"
summary: "Daftarkan proyeknya beserta bukti, supaya nama Anda tetap tercatat walau pemenangnya nanti menghubungi sales lain."
primary_role: sales-proyek
related_roles: [sales-b2b, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_market_project, clickerp_pi_inquiry, crm]
menu_paths:
  - "CRM ▸ Penjualan ▸ Proyek Pasar ▸ Proyek"
  - "CRM ▸ Penjualan ▸ Proyek Pasar ▸ Kecocokan"
  - "CRM ▸ Penjualan ▸ Proyek Pasar ▸ Daftar Proyek Perusahaan"
  - "Produk Intelijen ▸ Inquiry ▸ Semua Inquiry"
deep_links:
  - label: "Buka Proyek Pasar"
    url: "/odoo/action-clickerp_market_project.action_project"
    required_permissions: [sales_team.group_sale_salesman]
  - label: "Buka Kecocokan Proyek"
    url: "/odoo/action-clickerp_market_project.action_match"
    required_permissions: [sales_team.group_sale_salesman]
  - label: "Buka Daftar Proyek Perusahaan"
    url: "/odoo/action-clickerp_market_project.action_board"
    required_permissions: [sales_team.group_sale_salesman]
  - label: "Buka Semua Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_inquiry"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [tender, proyek, pengadaan, instansi, pemenang, kontraktor, penemu, paket]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Belum ada proyek di data latihan. Buat satu proyek contoh, lalu buat Inquiry yang menyebut pengguna akhir dan kebutuhannya."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Ajukan Pemeriksaan", "Verifikasi", "Ada Pemenang"]
evidence_files:
  - addons/clickerp_market_project/models/project.py
  - addons/clickerp_market_project/models/match.py
  - addons/clickerp_market_project/lib/matching.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek & Instansi | Mencatat proyek, menambah bukti, dan mengembangkannya |
| Manajer Penjualan | Memeriksa buktinya dan memutuskan dugaan proyek ganda |
| Sales lain | Menjawab apakah permintaan yang ia terima termasuk proyek itu |

**Dipakai saat** Anda mengetahui sebuah proyek, tetapi belum tahu siapa yang akan membeli. **Hasil akhirnya** proyek terverifikasi dengan penemu yang tidak bisa dihapus.

## 2. Skenario Lapangan

Anda enam bulan menemani sebuah instansi menyusun kebutuhan alatnya. Tendernya dimenangkan sebuah kontraktor, dan kontraktor itu menghubungi nomor kantor. Permintaannya masuk ke sales lain.

Tanpa catatan, tidak ada yang tahu proyek itu berasal dari Anda. Sales lain mengulang dari awal, dan rekomendasi yang sudah Anda berikan tidak terpakai.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat proyek contoh dengan pengguna akhir, kota, dan kebutuhannya, lalu tambahkan dua bukti.
2. Dengan akun lain, buat Inquiry yang menyebut pengguna akhir dan kebutuhan yang sama.
3. Lihat pita di Inquiry itu, lalu jawab.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales Proyek & Instansi**

1. Buka **Daftar Proyek Perusahaan** dan cari proyeknya. Bila sudah ada, hubungi PJ-nya.
2. Bila belum ada, buka **Proyek**, klik **Baru**, lalu isi nama, pengguna akhir atau kotanya, dan kebutuhannya. Dari peluang yang sudah ada, cukup klik **Jadikan Proyek**.
3. Di tab **Bukti**, tambahkan satu pengumuman resmi beserta tautan atau nomornya. Bila belum diumumkan, tambahkan dua catatan kegiatan, misalnya rapat dan spesifikasi yang diminta.
4. Klik **Ajukan Pemeriksaan**.

> **Estafet ke Manajer Penjualan:** ia mendapat aktivitas, membaca buktinya, lalu mengklik **Verifikasi** atau **Perlu Bukti Tambahan**. Yang memeriksa bukan penemu, PJ, atau pengajunya.

5. Setelah terverifikasi, isi nomor pengadaan dan tonggak berikutnya. Bila pemenangnya diumumkan, klik **Ada Pemenang**.

**Sales yang menerima permintaan dari pemenangnya**

6. Baca pita di Inquiry, lalu klik **Termasuk Proyek Itu** atau **Bukan**. Anda tetap yang melayani pelanggan itu.

> **Estafet ke PJ proyek:** ia dikabari begitu permintaannya ditautkan, dan bisa membagikan spesifikasi yang sudah disepakati.

## 5. Aturan & Guardrail di Balik Layar

- **Penemu terkunci.** Mengganti PJ proyek tidak mengganti penemunya.
- **Tidak ada yang ditautkan sendiri.** Sistem hanya menduga dan menyebut sebabnya; orang yang memutuskan.
- **Instansi, kota, atau nomor lot yang jelas berbeda berarti proyek lain,** walau alatnya sama.
- **Permintaan yang datang lebih dulu ikut diperiksa,** sampai enam bulan sebelum proyeknya didaftarkan.
- **Sales lain hanya melihat nama, tahap, dan PJ-nya.** Isi, bukti, dan nilainya hanya untuk anggota proyek dan manajer.
- **Dokumen yang belum diumumkan dan penawaran pesaing tidak boleh disimpan.** Catat hanya yang memang boleh Anda ketahui.
- **Ini pengakuan di dalam perusahaan,** bukan hak atas proyek atau pengadaannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Ajukan Pemeriksaan** ditolak | Buktinya belum cukup | Tambahkan pengumuman resmi beserta tautannya, atau satu catatan kegiatan lagi |
| Nomor pengadaannya ditolak | Sudah terdaftar di proyek lain | Cari di **Daftar Proyek Perusahaan**, lalu hubungi PJ-nya |
| Inquiry tidak menampilkan pita | Permintaannya tidak menyebut pengguna akhir, nomor, atau nama proyeknya | Isi **Proyek Pasar** langsung di Inquiry |
| **Verifikasi** menunggu | Ada dugaan proyek ganda | Manajer Penjualan memutuskannya di tab **Kecocokan** |
| Proyeknya masuk tahap **Tidur** | Lama tanpa bukti, tautan, atau perubahan tahap | Klik **Mulai Pengembangan** bila masih berjalan, atau **Buka Lagi** bila belum terverifikasi |
| Proyek berganti nama | Nama resminya baru terbit | Ganti namanya. Nama lama tersimpan di **Sebutan Lain** dan tetap dicocokkan |

## 7. Checklist Selesai dengan Benar

- [ ] Proyeknya terverifikasi dan nama Anda tertulis sebagai penemu.
- [ ] Nomor pengadaan dan tonggak berikutnya sudah terisi.
- [ ] Setiap permintaan yang cocok sudah dijawab **Termasuk** atau **Bukan**.
