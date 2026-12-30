---
id: QCK-L3-02
title: "Satu penerimaan berisi 20 unit berseri dan tiap unit harus diukur"
summary: "Ukur semua unit dalam satu tabel: pindai nomor serinya, ketik hasilnya, lalu luluskan yang memenuhi batas sekaligus."
primary_role: teknisi-qc
related_roles: [gudang]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [clickerp_quality, stock]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
  - "Mutu ▸ Kontrol ▸ Pemeriksaan Mutu"
deep_links:
  - label: "Buka Penerimaan"
    url: "/odoo/action-stock.method_action_picking_tree_incoming"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Buka Pemeriksaan Mutu"
    url: "/odoo/action-clickerp_quality.action_quality_check"
    required_permissions: [clickerp_quality.group_quality_user, clickerp_roles.group_business_view, mrp.group_mrp_user, stock.group_stock_user]
tags: [nomor seri, uji per unit, penerimaan, hasil ukur, sertifikat]
required_permissions: [clickerp_quality.group_quality_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Data latihan belum memuat nomor seri. Pakai satu produk yang dilacak per nomor seri dan penerimaan beberapa unit."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Gagal"]
evidence_files:
  - addons/clickerp_quality/models/units.py
  - addons/clickerp_quality/views/unit_views.xml
  - addons/clickerp_quality/models/quarantine.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Teknisi yang mengukur dan Staf Gudang yang menerima |
| **Dipakai saat** | Satu kiriman berisi banyak unit berseri dan tiap unit harus punya hasil sendiri |
| **Yang harus sudah ada** | Produknya dilacak dengan nomor seri, dan **Cara Memeriksa** di titik kontrolnya **Setiap Nomor Seri atau Lot** |
| **Hasil akhir** | Hasil ukur setiap unit bisa dicari lewat nomor serinya |

## 2. Skenario Lapangan

Dua puluh alat ukur datang dalam satu penerimaan. Pelanggan meminta hasil uji untuk unit yang ia beli, bukan hasil rata-rata.

Teknisi menulis angkanya di kertas dan hanya mengetik satu di sistem. Tiga bulan kemudian kertasnya hilang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Minta Manajer Mutu mengatur **Cara Memeriksa** pada titik kontrol untuk satu produk berseri.
2. Buat penerimaan berisi tiga sampai lima unit, isi nomor serinya, lalu ikuti langkah di bawah.
3. Jadikan satu unit gagal, supaya terlihat bagaimana ia dipisahkan.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Gudang**

1. Buka penerimaannya. Isi nomor seri semua unit sebelum pengukuran dimulai. Nomor berurutan bisa dibuat sekaligus.

> **Estafet ke Teknisi:** beri tahu nomor penerimaannya. Jangan klik **Validasi** dulu.

**Teknisi**

2. Di penerimaan itu, klik **Mutu Tertunda**. Semua unit tampil dalam satu tabel.
3. Pindai nomor seri unit pertama, ketik hasil ukurnya, lalu tekan Enter. Ulangi untuk unit berikutnya; kursornya sudah kembali ke kotak pindai. Tanpa pemindai, isi langsung kolom **Hasil Ukur** dari atas ke bawah.
4. Lihat kolom **Dibanding Batas**. Unit yang **Di Luar Batas** diukur ulang, lalu klik **Gagal** bila memang menyimpang.
5. Klik **Konfirmasi Semua yang Lulus**. Baca daftarnya, lalu klik **Tandai Lulus**.

> **Estafet ke Gudang:** sebutkan nomor seri yang gagal.

**Staf Gudang**

6. Klik **Validasi**. Bila ada yang gagal, periksa nomor serinya di jendela **Barang Gagal Pemeriksaan**, lalu klik **Masukkan ke Karantina**.

## 5. Aturan & Guardrail di Balik Layar

- **Setiap nomor seri punya barisnya sendiri.** Barisnya mengikuti nomor yang diisi di penerimaan.
- **Penerimaan ditahan sampai semua unit punya hasil,** dan pesannya menyebut nomor seri yang tertinggal.
- **Yang belum diukur dan yang di luar batas tidak ikut diluluskan sekaligus.** Unit di luar batas harus ditandai **Gagal**.
- **Unit gagal dipisahkan menurut nomor serinya**, sehingga yang masuk karantina tepat unit yang menyimpang.
- **Bila Manajer Mutu memilih sampel,** sistem yang menentukan unitnya secara acak. Pilihannya tidak berganti saat layarnya dibuka lagi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Hanya ada satu pemeriksaan untuk semua unit | **Cara Memeriksa** masih **Sekali per Produk**, atau nomor serinya belum diisi | Isi nomor serinya. Bila tetap satu, minta Manajer Mutu mengubah titik kontrolnya |
| Isian nomor seri tidak tampil sama sekali | Pelacakannya belum dinyalakan | Minta Administrator menyalakannya di pengaturan Inventaris |
| Nomor yang dipindai tidak ditemukan | Labelnya berbeda dari yang diisi Gudang | Cocokkan labelnya, lalu minta Gudang membetulkan nomor di penerimaannya |
| Waktunya tidak cukup untuk semua unit | Kiriman terlalu banyak | Minta Manajer Mutu memilih **Sebagian Nomor Seri atau Lot** dan menentukan persentasenya |
| Hasil terlanjur dicatat untuk seri yang salah | Unit tertukar | Klik **Periksa Ulang** di baris itu, lalu catat ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada lagi baris **Belum Diperiksa**.
- [ ] Unit yang gagal ada di karantina dengan nomor seri yang benar.
- [ ] Hasil satu unit bisa ditemukan dengan mencari nomor serinya di **Pemeriksaan Mutu**.
