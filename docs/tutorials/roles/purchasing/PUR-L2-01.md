---
id: PUR-L2-01
title: "Harga pemasok bertingkat dan ada pesanan minimum"
summary: "Catat harga pemasok per tingkat jumlah beserta minimum pesannya, verifikasi, lalu biarkan pesanan pembelian memakai harga yang tepat."
primary_role: purchasing
related_roles: [sales-b2b]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [clickerp_pi_sourcing]
menu_paths:
  - "Produk Intelijen ▸ Sourcing ▸ Kutipan Pemasok"
  - "Produk Intelijen ▸ Sourcing ▸ Harga Beli per Produk"
  - "Pembelian ▸ Order ▸ Permintaan Penawaran"
deep_links:
  - label: "Buka Kutipan Pemasok"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_quotation"
    required_permissions: [clickerp_pi_core.group_pi_cost]
  - label: "Buka Harga Beli per Produk"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_quotation_line"
    required_permissions: [clickerp_pi_core.group_pi_cost]
  - label: "Buka Permintaan Penawaran"
    url: "/odoo/purchase"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [harga bertingkat, MOQ, minimum pesan, kutipan pemasok, harga beli, tingkat harga]
required_permissions: [clickerp_pi_core.group_pi_cost, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Sourcing ▸ Harga Beli per Produk. Cari produk yang punya lebih dari satu Jumlah Minimal."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Verifikasi", "Buat Permintaan Pembelian", "Buat Revisi", "Tarik"]
evidence_files:
  - addons/clickerp_pi_sourcing/models/quotation_order.py
  - addons/clickerp_pi_sourcing/models/quotation.py
  - addons/clickerp_pi_sourcing/models/quotation_parser.py
  - addons/clickerp_pi_sourcing/models/integration.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Penjualan (menyebut jumlah yang dibutuhkan pelanggan) |
| **Dipakai saat** | Pemasok memberi harga berbeda untuk jumlah yang berbeda |
| **Yang harus sudah ada** | Penawaran dari pemasok, dan produknya sudah terdaftar |
| **Hasil akhir** | Semua tingkat harga tercatat, dan pesanan pembelian memakai yang sesuai jumlahnya |

## 2. Skenario Lapangan

Pemasok menulis: 1 unit 900 dolar, 20 unit 780 dolar, minimal pesan 5. Yang diingat hanya angka 900 dari obrolan bulan lalu.

Pesanan berikutnya 25 unit, dan tetap dibeli dengan harga satuan. Selisihnya ribuan dolar, dan tidak ada yang sadar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Sourcing ▸ Harga Beli per Produk**. Perhatikan kolom **Jumlah Minimal (tingkat harga)**.
2. Buka satu kutipan yang masih berlaku. Bedakan kolom **Jumlah Minimal (tingkat harga)** dan **MOQ (minimal pesan)**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Kutipan Pemasok**, lalu klik **Baru**. Pilih pemasoknya.
2. Tempel isi emailnya di **Isian Cepat**, lalu klik **Baca Teks**. Bila hasilnya kurang pas, isi barisnya sendiri.
3. Buat satu baris untuk setiap tingkat harga. Produknya sama, **Jumlah Minimal (tingkat harga)** berbeda.
4. Isi **MOQ (minimal pesan)**, **Lead Time (hari)**, dan **Berlaku Sampai**.
5. Bandingkan setiap baris dengan dokumen pemasoknya, lalu centang **Sudah Saya Periksa**.
6. Klik **Verifikasi**. Harganya mulai dipakai selama masa berlakunya.
7. Saat memesan, klik **Buat Permintaan Pembelian** di kutipan itu. Barang, harga, lama kirim, dan jumlah terkecil yang diterima pemasok sudah terisi. Ubah jumlahnya bila perlu; harganya mengikuti tingkatnya.

> **Estafet ke Penjualan:** sebutkan pada jumlah berapa harganya turun. Sales sering bisa mengajak pelanggan menambah beberapa unit untuk mencapai tingkat berikutnya.

## 5. Aturan & Guardrail di Balik Layar

- **Jumlah Minimal berbeda dari MOQ.** Yang pertama menentukan harga mana yang berlaku, yang kedua batas pesanan terkecil yang diterima pemasok.
- **Harga dipilih sendiri dari jumlah pesanan.** Untuk tingkat 1, 10, dan 50, pesanan 10 unit memakai harga tingkat 10.
- **Pesanan di bawah MOQ diperingatkan, tidak ditahan.** Barang yang sama di beberapa baris dijumlahkan dulu. Bila tetap dikonfirmasi, peringatannya tercatat di riwayat pesanan. Hanya kutipan yang masih berlaku yang dipakai.
- **Satu kutipan, satu permintaan yang belum dikonfirmasi.** Selama permintaannya masih terbuka, tombolnya berubah menjadi **Buka Permintaan Pembelian**.
- **Kutipan yang sudah lewat masanya diperingatkan di pesanannya** sebelum Anda mengonfirmasi.
- **Kutipan terkunci setelah diverifikasi.** Untuk harga baru, klik **Buat Revisi**, supaya harga lamanya tetap bisa ditelusuri.
- **Harga berhenti dipakai setelah masa berlakunya lewat.**
- **Sales tidak melihat harga beli.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pesanan memakai harga satuan | Tingkat harganya belum dicatat, atau kutipannya belum diverifikasi | Lengkapi kutipannya, klik **Verifikasi**, lalu periksa lagi pesanannya |
| Pemasok menolak jumlah pesanannya | Jumlahnya di bawah MOQ | Baca peringatan kuning di pesanannya, lalu tambah jumlahnya atau tanyakan dulu ke pemasok |
| Ada barang kutipan yang tidak ikut ke pesanan | Produknya belum boleh dibeli | Catatan di atas pesanan menyebut barangnya. Selesaikan tinjauan produknya dulu |
| Produknya tidak ada di pilihan | Barang baru | Ajukan dulu lewat Kandidat Produk |
| Harganya salah ketik dan sudah diverifikasi | Kutipannya terkunci | Klik **Buat Revisi**, perbaiki, lalu verifikasi lagi |
| Pemasok membatalkan penawarannya | Stok atau kursnya berubah | Klik **Tarik** dan tulis alasannya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap tingkat harga punya baris sendiri.
- [ ] MOQ, lama kirim, dan masa berlakunya terisi.
- [ ] Harga di pesanan sama dengan tingkat jumlahnya.
- [ ] Penjualan tahu di jumlah berapa harganya turun.
