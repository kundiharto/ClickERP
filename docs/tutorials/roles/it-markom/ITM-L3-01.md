---
id: ITM-L3-01
title: "Satu alat tercatat sebagai dua produk"
summary: "Gabungkan dua catatan produk untuk barang yang sama, supaya stok, riwayat, dan harganya berada di satu tempat."
primary_role: it-markom
related_roles: [gudang, purchasing]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_product_dedupe]
menu_paths:
  - "Penjualan ▸ Produk ▸ Produk Ganda ▸ Produk"
  - "Penjualan ▸ Produk ▸ Produk Ganda ▸ Jejak Penggabungan"
deep_links:
  - label: "Buka Produk Ganda"
    url: "/odoo/action-clickerp_product_dedupe.action_product_pairs"
    required_permissions: [clickerp_product_dedupe.group_product_dedupe_manager]
  - label: "Buka Jejak Penggabungan"
    url: "/odoo/action-clickerp_product_dedupe.action_merge_logs"
    required_permissions: [clickerp_product_dedupe.group_product_dedupe_manager]
tags: [produk ganda, gabung, duplikat, stok terpecah]
required_permissions: [clickerp_product_dedupe.group_product_dedupe_manager]
visibility: admin_only
status: verified
sandbox_anchor: "Buat satu produk salinan dengan nama yang hampir sama, beri stok sedikit, lalu cari di Produk Ganda."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Pindai Sekarang", "Bandingkan & Gabung"]
evidence_files:
  - addons/clickerp_product_dedupe/models/pair.py
  - addons/clickerp_product_dedupe/models/merge.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator yang memegang hak penggabungan produk |
| **Diperiksa oleh** | Staf Gudang untuk fisiknya, Staf Pembelian untuk kode pemasoknya |
| **Dipakai saat** | Satu barang ternyata punya dua catatan produk |
| **Yang harus sudah ada** | Kepastian bahwa keduanya memang barang yang sama |
| **Hasil akhir** | Satu produk aktif yang memuat seluruh stok dan riwayatnya |

## 2. Skenario Lapangan

Sales melihat stok nol dan menolak pesanan. Padahal ada tiga unit di gudang, tercatat di produk lain yang namanya hanya berbeda spasi.

Pembelian lalu memesan lagi. Barang yang sama kini tersimpan di dua tempat dengan dua harga.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat produk salinan dengan nama yang hampir sama dengan produk yang ada. Beri stok sedikit.
2. Buka **Penjualan ▸ Produk ▸ Produk Ganda ▸ Produk**, lalu klik **Pindai Sekarang**.
3. Gabungkan keduanya. Latihannya tidak bisa dibatalkan, jadi jangan memakai dua produk yang benar-benar berbeda.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Penjualan ▸ Produk ▸ Produk Ganda ▸ Produk**. Pilih pasangan yang dicurigai.
2. Bandingkan merek, model, satuan, dan rentang ukurnya. Nama yang mirip belum tentu barang yang sama.

> **Estafet ke Gudang dan Pembelian:** minta Gudang melihat fisiknya dan Pembelian memastikan kode pemasoknya. Tunggu jawaban keduanya.

3. Klik **Bandingkan & Gabung**. Pilih **Yang Dipertahankan**, biasanya yang riwayatnya lebih panjang.
4. Baca perbandingannya dan **Yang ikut berubah**, misalnya halaman yang akan diminta ditarik. Yang satu dipertahankan, yang lain diarsipkan.
5. Klik **Gabungkan** di jendela itu.
6. Buka **Jejak Penggabungan**. Periksa apa saja yang dipindahkan dan apa yang tetap tertinggal di produk lama.

> **Estafet ke Gudang:** kabari kode yang berlaku sekarang, supaya label di raknya diganti.

## 5. Aturan & Guardrail di Balik Layar

- **Penggabungan tidak bisa dibatalkan.** Karena itu haknya hanya dipegang sedikit orang.
- **Stoknya dijumlahkan ke produk yang dipertahankan**, di lokasi yang sama.
- **Penggabungan ditahan bila masih ada pekerjaan berjalan**, misalnya pengiriman atau produksi yang belum selesai, atau satuannya berbeda.
- **Kode lama tetap tertulis di jejaknya**, jadi dokumen lama masih bisa ditelusuri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Gabungkan** tertahan | Masih ada pengiriman atau produksi terbuka, atau satuan dan pelacakannya beda | Selesaikan yang disebut di jendelanya, lalu coba lagi |
| Pasangannya tidak muncul | Namanya terlalu berbeda | Cari kedua produk itu sendiri dan bandingkan sebelum digabung |
| Ternyata barangnya berbeda model | Pemeriksaan fisiknya dilewati | Buat ulang produk yang hilang, lalu pindahkan stoknya lewat penyesuaian bersama Gudang |
| Menu **Produk Ganda** tidak ada | Akun Anda belum punya haknya | Minta Administrator |

## 7. Checklist Selesai dengan Benar

- [ ] Stok produk yang dipertahankan sama dengan jumlah keduanya.
- [ ] Mencari nama itu hanya menghasilkan satu produk aktif.
- [ ] Label di rak memakai kode yang dipertahankan.
