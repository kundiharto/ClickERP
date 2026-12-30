---
id: PRD-L2-02
title: "Membuat resep (BOM) untuk produk rakitan baru"
summary: "Daftar komponen yang benar sejak awal, supaya biaya, kebutuhan stok, dan order produksinya ikut benar."
primary_role: produksi
related_roles: [purchasing, teknisi-qc]
department: "Teknik & Layanan"
level: L2
category: variation
modules: [mrp, clickerp_plm]
menu_paths:
  - "Manufaktur ▸ Produk ▸ Daftar Kebutuhan Material (BOM)"
  - "Manufaktur ▸ Operasi ▸ Order Produksi"
deep_links:
  - label: "Buka BOM"
    url: "/odoo/boms"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
  - label: "Buka Order Produksi"
    url: "/odoo/manufacturing"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
tags: [bom, resep, komponen, produk rakitan, paket, biaya produksi]
required_permissions: [mrp.group_mrp_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "BOM yang sudah ada, untuk melihat susunan dan biayanya."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_plm/__manifest__.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Produksi |
| **Dibantu oleh** | Staf Pembelian, yang membuat data barangnya |
| **Dipakai saat** | Perusahaan mulai menjual paket atau unit rakitan baru |
| **Yang harus sudah ada** | Produk jadi dan semua komponennya sudah terdaftar |
| **Hasil akhir** | Resep yang bisa langsung dipakai untuk order produksi |

## 2. Skenario Lapangan

Tim merakit paket uji baru. Daftar komponennya ditulis di kertas.

Di unit ketiga baru disadari kabel dan kotaknya tidak pernah dihitung. Harga jualnya ternyata lebih rendah dari biayanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **BOM**, pilih satu yang sudah ada, lalu klik **Gambaran Umum BoM**.
2. Lihat biaya tiap komponen dan **Biaya Satuan** di bawahnya. Ubah angka kuantitas di atas untuk melihat kebutuhan sepuluh unit. Tidak ada yang tersimpan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Pastikan produk jadi dan semua komponennya sudah ada.

> **Estafet ke Pembelian:** produk yang belum terdaftar dibuat oleh Pembelian, lengkap dengan harga beli dan pemasoknya.

2. Buka **BOM ▸ Baru**, lalu pilih produk jadinya. Isi kuantitas **1**, kecuali sekali rakit memang menghasilkan beberapa unit.
3. Pilih jenisnya. **Produksi produk ini** bila dirakit lewat order produksi. **Set** bila hanya dijual sepaket dan komponennya dikirim apa adanya.
4. Di tab **Komponen**, masukkan semua barangnya, termasuk kabel, baut, kotak, dan label.
5. Bila waktu kerjanya perlu dihitung, isi tab **Operasi**.
6. Klik **Gambaran Umum BoM**, lalu periksa **Biaya Satuan**. Kabari angkanya ke Penjualan sebelum harganya ditetapkan.
7. Buat order produksi untuk **satu unit** dulu. Setelah rakitannya cocok dengan daftarnya, baru produksi banyak.

## 5. Aturan & Guardrail di Balik Layar

- **Biaya di sini memakai harga pokok komponennya saat ini.** Komponen tanpa harga pokok dihitung nol.
- **Supervisor dan staf produksi hanya bisa melihat resepnya.** Yang mengubah Manajer Produksi.
- **Order produksi yang sudah dibuka tidak ikut berubah** saat resepnya diedit. Untuk mengganti komponen setelah berjalan, pakai [perubahan lewat ECO](/help/PRD-L3-02).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Produknya tidak bisa dipilih | Belum terdaftar, dan Anda tidak berhak membuatnya | Minta Pembelian membuatkannya |
| **Biaya Satuan** terlalu kecil | Ada komponen yang harga pokoknya kosong | Cari yang nilainya nol, lalu minta Pembelian melengkapinya |
| Pelanggan menerima komponen terpisah, bukan unit rakitan | Jenisnya **Set** | Ganti ke **Produksi produk ini** untuk pesanan berikutnya |
| Unit jadinya harus bernomor seri | Pelacakannya belum diatur | Atur sebelum produksi pertama, lalu ikuti [mencatat nomor seri saat merakit](/help/PRD-L2-01) |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada komponen bernilai nol di **Gambaran Umum BoM**.
- [ ] Satu unit percobaan sudah dirakit tanpa tambahan barang di luar daftar.
- [ ] Penjualan sudah menerima angka biayanya.
