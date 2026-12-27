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
  - "Pembelian ▸ Order ▸ Klaim Pemasok"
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
  - label: "Pembelian: Klaim Pemasok"
    url: "/odoo/action-clickerp_return_claim.action_vendor_claims"
    required_permissions: [purchase.group_purchase_user]
tags: [barang rusak, penerimaan, karantina, retur pemasok, pembuangan]
required_permissions: [stock.group_stock_user, clickerp_quality.group_quality_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penerimaan yang belum divalidasi dan produknya wajib diperiksa."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Gagal"]
evidence_files:
  - addons/clickerp_quality/models/quarantine.py
  - addons/clickerp_return_claim/models/alert.py
  - docs/modul/manufaktur-mutu.md
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Gudang | Mencatat kerusakan dan memisahkan barangnya |
| Staf Pembelian | Mengajukan klaim ke pemasok dan menyampaikan jawabannya |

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

> **Estafet ke Pembelian:** kirim nomor penerimaan, jumlah yang rusak, dan fotonya. Pembelian membuka kasusnya di **Pembelian ▸ Order ▸ Klaim Pemasok**.

**Staf Pembelian**

5. Buka kasusnya, lalu di halaman **Klaim** klik **Tulis Email Klaim**. Setelah ada jawaban tertulis, klik **Disetujui Pemasok** atau **Ditolak Pemasok**, lalu sampaikan ke Gudang: dikembalikan atau dibuang.

> **Estafet ke Gudang:** sebutkan jumlahnya dan nomor penerimaan aslinya. Barangnya tetap di karantina sampai langkah berikutnya, jadi tidak perlu dilepas dulu.

**Staf Gudang**

6. Buka penerimaan aslinya. **Dikembalikan:** klik **Retur**, isi hanya jumlah yang rusak, lalu klik **Validasi**. **Dibuang:** klik tanda titik tiga di samping nomornya, pilih **Pembuangan**, isi produk, jumlah, dan alasannya, lalu klik **Konfirmasi**.

## 5. Aturan & Guardrail di Balik Layar

- **Barang gagal ditahan di karantina**, jadi tidak ikut terhitung sebagai stok yang bisa dijual.
- **Retur dan pembuangan dari penerimaan mengambil yang dikarantina lebih dulu.** Bila jumlahnya melebihi yang dikarantina, sisanya diambil dari stok. Riwayat transfer dan Peringatan Mutu mencatat berapa yang keluar dari karantina.
- **Pembuangan yang dibuka dari menu Inventaris mengambil dari stok utama,** karena tidak tahu penerimaannya. Untuk barang di karantina, mulai dari penerimaannya.
- **Hak melepas karantina ke stok jual hanya ada pada peran Manajer Produksi.** Orang yang menerima barang tidak bisa meluluskannya sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rusaknya baru ketahuan setelah divalidasi | Barang sudah masuk stok utama | Buat Peringatan Mutu, lalu klik **Retur** di penerimaannya atau catat di **Pembuangan** |
| Unit rusak masih di karantina setelah dibuang | Pembuangannya dibuat dari menu Inventaris, jadi yang berkurang stok utama | Minta Manajer Mutu melepas unit itu dari karantina supaya jumlahnya kembali cocok, lalu cek fisiknya |
| Ternyata alatnya masih baik | Kerusakannya hanya di kemasan | Minta Manajer Mutu klik **Lepas dari Karantina** dan menulis alasannya |
| Tidak ada pemeriksaan di penerimaan | Produknya tidak diatur wajib diperiksa | Buat pemeriksaannya sendiri sebelum memvalidasi |
| Pemasok meminta barangnya dimusnahkan di tempat | Tidak perlu dikirim balik | Catat **Pembuangan** dari penerimaannya, dan simpan bukti dari pemasok |

## 7. Checklist Selesai dengan Benar

- [ ] Stok jual bertambah hanya sebanyak barang yang bagus.
- [ ] Setelah retur atau pembuangan, tidak ada sisa unit itu di karantina.
- [ ] Klaim ke pemasok punya foto dan nomor penerimaan.
