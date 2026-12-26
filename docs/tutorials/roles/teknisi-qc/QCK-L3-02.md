---
id: QCK-L3-02
title: "Satu penerimaan berisi 20 unit berseri dan tiap unit harus diukur"
summary: "Ukur setiap unit berseri dalam satu penerimaan dan simpan hasilnya per nomor seri, walau sistem hanya membuat satu pemeriksaan."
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
last_verified_at: "2026-12-26"
friction_level: high_friction
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-QC-02]
key_buttons: ["Konfirmasi Hasil Ukur"]
evidence_files:
  - addons/clickerp_quality/models/quality.py
  - addons/clickerp_quality/models/quarantine.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Teknisi yang mengukur dan Staf Gudang yang menerima |
| **Dipakai saat** | Satu kiriman berisi banyak unit berseri dan tiap unit harus punya hasil sendiri |
| **Yang harus sudah ada** | Pelacakan nomor seri menyala untuk produknya |
| **Hasil akhir** | Hasil ukur setiap unit bisa dicari lewat nomor serinya |

## 2. Skenario Lapangan

Dua puluh alat ukur datang dalam satu penerimaan. Pelanggan meminta hasil uji untuk unit yang ia beli, bukan hasil rata-rata.

Teknisi menulis angkanya di kertas dan hanya mengetik satu di sistem. Tiga bulan kemudian kertasnya hilang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih produk yang dilacak dengan nomor seri. Buat penerimaan berisi tiga sampai lima unit.
2. Isi nomor serinya, lalu ikuti langkah di bawah untuk tiap unit.
3. Jadikan satu unit gagal, supaya terlihat bagaimana ia dipisahkan.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Gudang**

1. Buka penerimaannya. Isi nomor seri semua unit sebelum pengukuran dimulai. Nomor berurutan bisa dibuat sekaligus.

> **Estafet ke Teknisi:** beri tahu nomor penerimaannya. Jangan klik **Validasi** dulu.

**Teknisi**

2. Buka pemeriksaan yang dibuat sistem untuk penerimaan itu. Pilih **Lot/Serial** unit pertama, isi **Hasil Ukur**, lalu klik **Konfirmasi Hasil Ukur**.
3. Di **Mutu ▸ Kontrol ▸ Pemeriksaan Mutu**, buat pemeriksaan baru untuk unit berikutnya: transfer yang sama, produk yang sama, dan nomor seri yang berbeda.
4. Ulangi sampai semua unit punya satu hasil. Urutkan menurut nomor seri supaya tidak ada yang terlewat.
5. Cocokkan jumlah pemeriksaan dengan jumlah unit.

> **Estafet ke Gudang:** sebutkan nomor seri yang gagal.

**Staf Gudang**

6. Klik **Validasi**. Bila ada yang gagal, pilih nomor serinya di jendela **Barang Gagal Pemeriksaan**, lalu klik **Masukkan ke Karantina**.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem hanya membuat satu pemeriksaan per produk dalam satu penerimaan**, berapa pun jumlah unitnya. Sisanya ditambahkan sendiri.
- **Penerimaan tidak menghitung apakah semua unit sudah diukur.** Yang ditahan hanya pemeriksaan yang masih menunggu, jadi langkah 5 adalah satu-satunya pengaman.
- **Unit gagal dipilih menurut nomor serinya**, sehingga yang masuk karantina tepat unit yang menyimpang.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Lot/Serial** tidak bisa dipilih | Nomor serinya belum diisi di penerimaan | Minta Gudang mengisinya dulu |
| Isian nomor seri tidak tampil sama sekali | Pelacakannya belum dinyalakan | Minta Administrator menyalakannya di pengaturan Inventaris |
| Waktunya tidak cukup untuk semua unit | Kiriman terlalu banyak | Sepakati jumlah sampel dengan Manajer Mutu dan tulis kesepakatannya di catatan |
| Hasil terlanjur dicatat untuk seri yang salah | Unit tertukar | Klik **Periksa Ulang**, lalu catat ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah pemeriksaan sama dengan jumlah unit, atau jumlah sampelnya disepakati tertulis.
- [ ] Setiap pemeriksaan memuat nomor seri dan hasil ukurnya.
- [ ] Unit yang gagal ada di karantina dengan nomor seri yang benar.
