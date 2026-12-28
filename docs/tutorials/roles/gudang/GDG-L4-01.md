---
id: GDG-L4-01
title: "Opname gudang: hitung dulu, selisihnya diterapkan orang lain"
summary: "Hitung stok lewat Barcode tanpa melihat angka sistem, lalu selisihnya diperiksa dan diterapkan manajer gudang."
primary_role: gudang
related_roles: [produksi, manajer-direksi]
department: "Pembelian & Gudang"
level: L4
category: control_strategy
modules: [stock, clickerp_barcode]
menu_paths:
  - "Barcode"
  - "Inventaris ▸ Operasi ▸ Penyesuaian ▸ Inventaris Fisik"
deep_links:
  - label: "Buka Barcode"
    url: "/odoo/action-clickerp_barcode.action_barcode_app"
    required_permissions: [clickerp_barcode.group_barcode_user]
  - label: "Buka Inventaris Fisik"
    url: "/odoo/physical-inventory"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
tags: [opname, hitung stok, selisih stok, penyesuaian, barcode]
required_permissions: [clickerp_barcode.group_barcode_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Hitung tiga produk di satu lokasi lewat Barcode, lalu buang hitungannya."
last_verified_at: "2026-12-28"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-INV-02]
key_buttons: []
evidence_files:
  - addons/clickerp_barcode/models/service.py
  - addons/clickerp_barcode/static/src/xml/barcode_app.xml
  - addons/clickerp_barcode/models/stock_quant.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dihitung oleh** | Staf Gudang |
| **Diterapkan oleh** | Manajer gudang, dan bukan penghitungnya |
| **Dipakai saat** | Opname berkala, atau stok di rak berbeda dengan layar |
| **Yang harus sudah ada** | Label lokasi dan barcode produk |
| **Hasil akhir** | Stok sama dengan isi rak, dan setiap selisih punya penjelasan |

## 2. Skenario Lapangan

Rak berisi delapan unit, sistem mencatat sepuluh. Penghitungnya langsung mengubah angka menjadi delapan. Dua unit yang hilang tidak pernah ditanyakan, padahal ternyata sudah dikirim tanpa surat jalan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Barcode**, lalu ketuk **Penyesuaian Inventaris**.
2. Pindai atau ketik kode satu lokasi, lalu kode tiga produk di dalamnya.
3. Ketuk salah satu baris untuk mengubah jumlahnya. Stok belum berubah.
4. Ketuk **Buang** untuk mengakhiri latihan. Hitungan rekan tidak ikut terhapus.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Gudang:** selesaikan dulu penerimaan dan pengiriman yang barangnya sudah berpindah. Sepakati lokasi mana yang tidak disentuh selama dihitung.
2. **Gudang:** buka **Barcode ▸ Penyesuaian Inventaris**, lalu pindai label lokasinya.
3. **Gudang:** pindai setiap barang. Satu pindaian menambah satu. Untuk jumlah banyak, ketuk barisnya dan isi jumlahnya. Jangan menekan **Tampilkan jumlah sistem**, supaya hitungannya tidak mengikuti angka di layar.
4. **Gudang:** kabari manajer gudang. Nama Anda sudah tertulis di setiap baris hitungan.

> **Estafet ke Manajer Gudang:** hitungannya tersimpan dan terlihat di layar yang sama. Sebutkan lokasi yang sudah selesai dan barang yang meragukan.

5. **Manajer:** buka layar yang sama, lalu ketuk **Tampilkan jumlah sistem** untuk melihat selisihnya.
6. **Manajer:** minta orang lain menghitung ulang barang yang selisih. Cari sebabnya di surat jalan, penerimaan, dan pemakaian produksi.
7. **Manajer:** setelah sebabnya jelas, ketuk **Terapkan**.

## 5. Aturan & Guardrail di Balik Layar

- **Hitungan belum mengubah stok.** Stok berubah saat diterapkan, dan nilai persediaannya ikut berubah.
- **Hanya manajer yang bisa menerapkan.** Di Barcode tombolnya untuk Administrator Barcode, dan di Inventaris Fisik untuk Administrator Inventaris. Peran manajer gudang dan manajer produksi memiliki keduanya. Di Inventaris Fisik, hitungan Staf Gudang ditandai **Menunggu**. Ketuk tanda itu untuk melihat penjelasannya.
- **Manajer yang ikut menghitung tetap bisa menerapkan hitungannya sendiri.** Minta orang lain yang menghitung.
- **Terapkan mengenai semua hitungan yang tampil.** Pastikan tidak ada hitungan yang belum selesai.
- **Barang yang tidak dipindai tidak dianggap nol.** Untuk rak kosong, barangnya tetap harus dimasukkan dan jumlahnya diisi 0.
- **Nama penghitung tercatat di setiap baris** dan terbawa ke riwayat stok. Nyalakan kolom **Dihitung Oleh** di **Inventaris ▸ Laporan ▸ Riwayat Pergerakan**. Bila hitungannya diperbaiki orang lain, nama yang tercatat adalah yang terakhir.
- **Buang hanya menghapus hitungan sendiri.** Manajer gudang bisa menghapus semuanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Ada konflik jumlah (stok berubah sejak dihitung)." | Ada barang keluar atau masuk sesudah dihitung | Hitung ulang barang itu dan isi lagi jumlahnya, lalu terapkan |
| Hitungan rekan hilang | Manajer mengetuk **Buang**, yang baginya menghapus semua hitungan | Hitung ulang. Untuk satu barang, ubah jumlah di barisnya, jangan pakai **Buang** |
| "Jumlah stok hanya berubah setelah hitungannya diterapkan manajer gudang." | Staf mengubah jumlah stok langsung | Isi hitungannya di Barcode, lalu kabari manajer |
| Kode barang tidak dikenal | Barcode produknya belum terdaftar | Klik **Minta Didaftarkan** di layar pindai, lalu lanjutkan ke barang berikutnya |
| Selisih sudah diterapkan, lalu barangnya ditemukan | Barang tersimpan di lokasi lain | Hitung lagi kedua lokasi itu. Jangan menghapus riwayat lamanya |

## 7. Checklist Selesai dengan Benar

- [ ] Penghitung dan orang yang menerapkan adalah dua orang berbeda.
- [ ] Setiap selisih sudah dihitung ulang dan punya sebab yang tertulis.
- [ ] Tidak ada lagi hitungan tertunda di halaman awal Barcode.
