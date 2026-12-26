---
id: GDG-L3-01
title: "Alat rusak saat kardusnya dibuka"
summary: "Tahan alat yang rusak sebelum masuk stok jual, kembalikan ke pemasok dengan urutan yang benar, atau buang dengan catatan."
primary_role: gudang
related_roles: [teknisi-qc, purchasing]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [stock, clickerp_quality]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan"
  - "Mutu ▸ Kontrol ▸ Pemeriksaan Mutu"
  - "Mutu ▸ Kontrol ▸ Peringatan Mutu"
  - "Inventaris ▸ Operasi ▸ Penyesuaian ▸ Pembuangan"
deep_links:
  - label: "Buka Penerimaan"
    url: "/odoo/action-stock.method_action_picking_tree_incoming"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Buka Pemeriksaan Mutu"
    url: "/odoo/action-clickerp_quality.action_quality_check"
    required_permissions: [clickerp_quality.group_quality_user, clickerp_roles.group_business_view, mrp.group_mrp_user, stock.group_stock_user]
  - label: "Buka Peringatan Mutu"
    url: "/odoo/action-clickerp_quality.action_quality_alert"
    required_permissions: [clickerp_quality.group_quality_user, clickerp_roles.group_business_view, mrp.group_mrp_user, stock.group_stock_user]
  - label: "Buka Pembuangan"
    url: "/odoo/action-stock.stock_scrapped_moves_action"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
tags: [barang rusak, penerimaan, karantina, retur pemasok, pembuangan]
required_permissions: [stock.group_stock_user, clickerp_quality.group_quality_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penerimaan yang belum divalidasi dan produknya wajib diperiksa."
last_verified_at: "2026-12-26"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-RET-01, FRIC-RET-02, FRIC-RET-03]
key_buttons: ["Gagal", "Lepas dari Karantina"]
evidence_files:
  - addons/clickerp_quality/models/quarantine.py
  - docs/modul/manufaktur-mutu.md
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Gudang | Mencatat kerusakan dan memisahkan barangnya |
| Manajer Mutu | Memutuskan barang di karantina |
| Staf Pembelian | Mengajukan klaim ke pemasok |

**Dipakai saat** kardus dibuka dan alatnya pecah, penyok, atau tidak lengkap. **Hasil akhirnya** stok jual hanya berisi barang bagus, dan unit yang rusak punya tujuan yang jelas.

## 2. Skenario Lapangan

Dua puluh alat datang. Dua layarnya retak. Petugas memvalidasi semuanya supaya cepat, lalu menaruh yang retak di rak belakang.

Di sistem stoknya tetap dua puluh. Sales menjanjikan semuanya, dan kekurangannya baru ketahuan saat barang disiapkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan**. Pilih satu yang belum divalidasi.
2. Catat stok tersedia produknya sebelum mulai.
3. Setelah langkah 4, stok jualnya harus bertambah hanya sebanyak barang yang bagus.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Gudang**

1. Foto kardus dan alatnya sebelum dipindahkan. Jangan validasi dulu.
2. Buka pemeriksaan mutu di penerimaan itu. Bila tidak ada, buat sendiri di **Mutu ▸ Kontrol ▸ Pemeriksaan Mutu** dan pilih transfernya.
3. Tulis kerusakannya di catatan, lalu klik **Gagal**.
4. Kembali ke penerimaan, klik **Validasi**. Di jendela **Barang Gagal Pemeriksaan**, isi jumlah yang gagal, lalu klik **Masukkan ke Karantina**.

> **Estafet ke Pembelian:** kirim nomor penerimaan, jumlah yang rusak, dan fotonya. Pembelian bisa membaca Peringatan Mutu, tetapi tidak mengubahnya.

**Staf Pembelian**

5. Ajukan klaim ke pemasok. Setelah ada jawaban tertulis, sampaikan ke Manajer Mutu: dikembalikan atau dibuang.

**Manajer Mutu**

6. Buka peringatannya, lalu klik **Lepas dari Karantina** dan tulis alasannya. Lakukan hanya saat Gudang siap mengerjakan langkah 7.

> **Estafet ke Gudang:** kerjakan langkah berikutnya pada hari yang sama. Selama jeda ini, barang rusak terhitung sebagai stok bagus.

**Staf Gudang**

7. **Dikembalikan:** buka penerimaan aslinya, klik **Retur**, isi hanya jumlah yang rusak, lalu validasi. **Dibuang:** buka **Pembuangan**, isi produk, jumlah, dan alasannya, lalu klik **Konfirmasi**.

## 5. Aturan & Guardrail di Balik Layar

- **Barang gagal ditahan di karantina**, jadi tidak ikut terhitung sebagai stok yang bisa dijual.
- **Retur dan pembuangan mengambil barang dari stok utama, bukan dari karantina.** Bila karantinanya belum dilepas, stok barang bagus yang berkurang, sedangkan unit rusaknya tetap tercatat. Karena itu langkah 6 tidak boleh dilewati.
- **Hak melepas karantina hanya ada pada peran Manajer Produksi.** Orang yang menerima barang tidak bisa meluluskannya sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rusaknya baru ketahuan setelah divalidasi | Barang sudah masuk stok utama | Buat Peringatan Mutu, lalu klik **Retur** di penerimaannya atau catat di **Pembuangan** |
| Stok produk menjadi minus setelah retur | Retur dibuat sebelum karantina dilepas | Beri tahu Manajer Mutu supaya unit di karantina dilepas. Stoknya kembali cocok |
| Tidak ada pemeriksaan di penerimaan | Produknya tidak diatur wajib diperiksa | Buat pemeriksaannya sendiri sebelum memvalidasi |
| Pemasok meminta barangnya dimusnahkan di tempat | Tidak perlu dikirim balik | Lepas dari karantina, lalu catat di **Pembuangan** dengan bukti dari pemasok |

## 7. Checklist Selesai dengan Benar

- [ ] Stok jual bertambah hanya sebanyak barang yang bagus.
- [ ] Setelah retur atau pembuangan, tidak ada sisa unit itu di karantina.
- [ ] Klaim ke pemasok punya foto dan nomor penerimaan.
