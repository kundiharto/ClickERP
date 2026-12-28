---
id: GDG-L3-05
title: "Barang rusak atau kedaluwarsa: keluarkan dari stok dengan alasan"
summary: "Barang yang tidak bisa dijual tidak lagi dijanjikan ke pelanggan, dan kerugiannya tercatat."
primary_role: gudang
related_roles: [finance, teknisi-qc]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [stock]
menu_paths:
  - "Inventaris ▸ Operasi ▸ Penyesuaian ▸ Pembuangan"
  - "Inventaris ▸ Produk ▸ Produk"
deep_links:
  - label: "Buka Pembuangan"
    url: "/odoo/action-stock.stock_scrapped_moves_action"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
  - label: "Buka Produk"
    url: "/odoo/action-stock.product_template_action_product"
    required_permissions: [clickerp_roles.group_business_view, stock.group_stock_manager, stock.group_stock_user]
tags: [barang rusak, dibuang, scrap, pecah, kedaluwarsa, larutan standar, limbah]
required_permissions: [stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar Pembuangan bulan ini."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Konfirmasi"]
evidence_files:
  - docs/barcode.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Gudang |
| **Dibantu oleh** | Manajer Pembelian & Gudang, yang menyetujui, dan Keuangan |
| **Dipakai saat** | Barang pecah, rusak, atau lewat masa pakainya dan tidak bisa dijual |
| **Yang harus sudah ada** | Barangnya di tangan, foto, dan persetujuan atasan |
| **Hasil akhir** | Stoknya berkurang, dan alasannya bisa ditelusuri |

## 2. Skenario Lapangan

Tiga botol larutan standar sudah lewat masa pakainya. Botolnya disisihkan di pojok gudang.

Di layar stoknya masih tiga. Sales menjanjikannya ke pelanggan untuk dikirim besok.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pembuangan** dan lihat barang apa saja yang pernah dibuang.
2. Klik **Baru** untuk melihat isiannya, lalu keluar **tanpa mengonfirmasi**.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Pastikan memang tidak bisa dijual atau diperbaiki.** Yang rusak dari pemasok diklaim dulu, lihat [alat rusak saat dibuka](/help/GDG-L3-01).
2. Sisihkan barangnya, foto, lalu minta persetujuan atasan.
3. Buka **Pembuangan ▸ Baru**. Pilih produknya, nomor serinya bila ada, jumlahnya, dan lokasi asalnya.
4. Isi alasannya, lalu lampirkan foto dan persetujuannya.
5. Klik **Konfirmasi**. Stoknya langsung berkurang.
6. Musnahkan barangnya sesuai jenisnya. Bahan kimia tidak boleh dibuang ke saluran air.

> **Estafet ke Keuangan:** kirim daftar pembuangan tiap akhir bulan. Barang bernilai besar butuh berita acara pemusnahan untuk keperluan pajak.

## 5. Aturan & Guardrail di Balik Layar

- **Pembuangan yang sudah dikonfirmasi tidak bisa dibatalkan.** Bila keliru, barangnya dimasukkan lagi lewat penyesuaian stok.
- **Aplikasi belum mencatat tanggal kedaluwarsa.** Tulis di rak atau kemasannya, lalu periksa sebulan sekali.
- **Pisahkan dari penyesuaian stok.** Penyesuaian berarti selisih hitungan, sedangkan pembuangan berarti barangnya ada dan rusak.
- **Alasan yang sama berulang kali adalah petunjuk.** Misalnya kemasan yang lemah atau pembelian yang terlalu banyak.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Barangnya masih bisa dijual murah | Hanya kemasannya yang rusak | Jangan dibuang. Tanyakan ke Penjualan harga khususnya |
| Rusaknya di tangan ekspedisi | Belum diterima pelanggan | Klaim ke ekspedisi dulu, dan simpan fotonya |
| Nomor serinya tidak ada di daftar | Sudah tercatat keluar | Lacak dulu lewat [riwayat nomor seri](/help/GDG-L3-02) |
| Jumlah yang dibuang lebih besar dari stok | Stoknya sudah salah sebelumnya | Hitung ulang rak itu dulu |

## 7. Checklist Selesai dengan Benar

- [ ] Stok di layar tidak lagi memuat barang yang rusak.
- [ ] Setiap pembuangan punya alasan dan foto.
- [ ] Keuangan sudah menerima daftarnya.
