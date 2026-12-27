---
id: MGT-L4-09
title: "Catat pesaing yang memenangkan penawaran kita"
summary: "Catat alasan kalah dan nama pesaing, lalu baca polanya setiap bulan di Laporan Tim."
primary_role: manajer-direksi
related_roles: [sales-b2b, sales-proyek]
department: "Manajemen"
level: L4
category: control_strategy
modules: [crm, sale, clickerp_quotation, clickerp_sales_marketing_report]
menu_paths:
  - "Laporan Penjualan ▸ Laporan Tim"
  - "CRM ▸ Penjualan ▸ Pipeline Saya"
  - "Produk Intelijen ▸ Inquiry ▸ Semua Inquiry"
deep_links:
  - label: "Buka Laporan Tim"
    url: "/odoo/action-clickerp_sales_marketing_report.action_page_team"
    required_permissions: [clickerp_sales_marketing_report.group_self]
  - label: "Buka Pipeline Saya"
    url: "/odoo/crm"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_manager, sales_team.group_sale_salesman]
  - label: "Buka Semua Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_inquiry"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [pesaing, alasan kalah, win rate, penawaran]
required_permissions: [clickerp_sales_marketing_report.group_self]
visibility: management_only
status: verified
sandbox_anchor: "Bagian Alasan Kalah di Laporan Tim berisi contoh alasan dan jumlah yang tidak dicatat."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-CRM-01]
key_buttons: []
evidence_files:
  - addons/clickerp_quotation/models/discount_wizard.py
  - addons/clickerp_quotation/views/discount_views.xml
  - addons/clickerp_sales_marketing_report/models/page.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Mencatat pesaing dan alasan kalah |
| Manajer Penjualan | Merapikan daftar alasan dan memeriksa kelengkapannya |
| Direktur | Membaca polanya dan memutuskan tindakannya |

**Dipakai saat** penawaran kalah, atau pelanggan menyebut harga pesaing. **Hasil akhirnya** setiap kekalahan punya alasan, dan pesaing yang sering muncul diketahui.

> Belum ada daftar pesaing. Namanya diketik di dua tempat: saat mengajukan diskon, dan di catatan peluang yang gagal. Laporan hanya membaca yang pertama.

## 2. Skenario Lapangan

Tiga penawaran untuk rumah sakit kalah dalam sebulan. Semua sales menjawab "harganya kemahalan". Setelah ditelusuri, dua di antaranya kalah karena pesaing punya stok dan bisa mengirim besok.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Laporan Penjualan ▸ Laporan Tim** dan cari bagian **Alasan Kalah**.
2. Bandingkan jumlah **Tidak dicatat** dengan alasan lainnya. Itu ukuran kelengkapan datanya.
3. Buka satu peluang, klik **Gagal**, dan lihat pilihan alasannya. Klik **Buang** untuk keluar tanpa menyimpan.

## 4. Langkah Penyelesaian & Titik Estafet

**Saat pelanggan menyebut harga pesaing**

1. **Sales:** di penawarannya, klik **Ajukan Diskon**. Pilih alasan **Menyamai harga pesaing**, lalu isi **Referensi Pesaing** dengan nama dan harganya. Tulis nama dengan ejaan yang sama setiap kali.

**Saat penawarannya kalah**

2. **Sales:** tanyakan dua hal ke pelanggan: siapa yang dipilih, dan apa yang menentukan. Tanyakan hari itu juga, selagi masih ingat.
3. **Sales:** buka peluangnya di **CRM ▸ Penjualan ▸ Pipeline Saya**, lalu klik **Gagal**. Pilih satu alasan. Di **Tutup Catatan**, tulis nama pesaing, harganya, dan waktu kirimnya.
4. **Sales:** klik **Tandai sebagai Gagal**.
5. **Sales:** bila berasal dari Inquiry, buka Inquiry-nya dan klik **Tandai Kalah** juga. Keduanya tidak saling menutup.

> **Estafet ke Manajer Penjualan:** alasan sudah tercatat. Manajer memeriksa peluang yang ditutup tanpa alasan setiap Jumat.

6. **Manajer Penjualan:** rapikan daftar di **CRM ▸ Konfigurasi ▸ Pipeline ▸ Alasan Gagal**. Arsipkan pilihan yang artinya sama, supaya satu alasan tidak terbagi dua.
7. **Direktur:** setiap bulan, buka **Laporan Penjualan ▸ Laporan Tim** dan baca **Alasan Kalah**. Pesaing dari pengajuan diskon disebut di bawah judulnya.

| Polanya | Keputusan yang masuk akal |
|---|---|
| Kalah karena harga pada produk yang sama | Tawar ulang ke pemasok, atau tentukan harga khusus |
| Kalah karena waktu kirim | Siapkan stok untuk barang yang sering diminta |
| Kalah karena spesifikasi | Cari produk pengganti untuk ditambahkan |
| Tidak ada kabar | Perbaiki tindak lanjutnya, bukan harganya |

## 5. Aturan & Guardrail di Balik Layar

- **Laporan mengambil alasan dari peluang lebih dulu,** lalu dari Inquiry. Bila keduanya kosong, tertulis **Tidak dicatat**.
- **Referensi Pesaing hanya muncul** bila alasan diskonnya **Menyamai harga pesaing**.
- **Pesaing di catatan peluang tidak ikut dihitung.** Catatan itu dibaca satu per satu.
- **Menandai peluang gagal tidak membatalkan penawarannya.** Batalkan penawarannya sendiri bila sudah tidak berlaku.
- **Informasi pesaing berasal dari cerita pelanggan.** Jangan meminta atau menyimpan dokumen penawaran milik pesaing.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Sebagian besar **Tidak dicatat** | Penawaran dibiarkan kedaluwarsa | Manajer meminta sales menutup peluang lama setiap Jumat |
| Semua alasannya harga | Sales memilih yang paling mudah | Tanyakan harga dan waktu kirim pesaingnya. Bila tidak tahu, alasannya belum pasti |
| Pesaing yang sama tertulis berbeda | Namanya diketik bebas | Sepakati daftar ejaannya di Knowledge |
| Peluang sudah gagal, tetapi Inquiry masih terbuka | Keduanya ditutup terpisah | Klik **Tandai Kalah** di Inquiry-nya |
| Pelanggan ternyata jadi membeli | Peluangnya terlanjur ditutup | Buka peluangnya dari saringan gagal, lalu klik **Pulihkan** |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap peluang yang kalah bulan ini punya alasan.
- [ ] Nama pesaing ditulis dengan ejaan yang sama.
- [ ] Bagian **Tidak dicatat** mengecil dibanding bulan lalu.
- [ ] Ada satu keputusan yang diambil dari polanya.
