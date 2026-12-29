---
id: SLB-L2-05
title: "Barang dikirim pemasok langsung ke pelanggan"
summary: "Tandai barisnya di penawaran. PO disiapkan sendiri, dan posisinya terlihat di pesanan sampai pelanggan menerima."
primary_role: sales-b2b
related_roles: [purchasing]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_dropship, sale, purchase]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Pembelian ▸ Order ▸ Permintaan Penawaran"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Permintaan Penawaran"
    url: "/odoo/purchase"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [kirim langsung, dropship, pemasok, resi, bukti terima, nomor seri]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Pilih produk yang sudah punya pemasok dan lama kirim di data latihan."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-DRP-01]
key_buttons: ["Kiriman ke Pelanggan"]
evidence_files:
  - addons/clickerp_dropship/models/sale.py
  - addons/clickerp_dropship/models/purchase.py
  - addons/clickerp_dropship/wizard/receive.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Menandai barang yang dikirim langsung, dan mengabari pelanggan |
| Staf Pembelian | Mengonfirmasi PO, lalu mencatat resi dan bukti terimanya |

**Dipakai saat** barang besar atau jauh lebih cepat dikirim pemasok ke lokasi pelanggan. **Hasil akhirnya** pesanan terkirim tanpa pernah masuk stok gudang.

## 2. Skenario Lapangan

Pelanggan di luar pulau memesan alat berat. Mengirimnya ke gudang lalu ke pelanggan berarti dua kali ongkos.

Pembelian memesan lewat telepon dan mencatatnya di berkas sendiri. Saat pelanggan bertanya, sales tidak tahu barangnya sudah sampai di mana, dan nomor serinya tidak pernah tercatat.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat penawaran untuk satu produk yang sudah punya pemasok.
2. Tampilkan kolom **Kirim Langsung**, centang, lalu lihat status stoknya berubah menjadi indent.
3. Konfirmasi, lalu minta Pembelian membuka draf PO-nya.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales**

1. Di daftar barang penawaran, klik tombol kolom di kanan, lalu tampilkan **Kirim Langsung**.
2. Centang di baris yang dikirim pemasok. Status stoknya mengikuti lama kirim pemasok.
3. Kirim dan konfirmasi seperti biasa. Draf PO ke pemasoknya langsung tersedia, dengan alamat pelanggan sebagai tujuannya.

> **Estafet ke Pembelian:** drafnya ada di **Permintaan Penawaran**. Harga beli diperiksa di sana sebelum dikonfirmasi.

**Staf Pembelian**

4. Konfirmasi PO-nya. Setelah pemasok berangkat, klik **Kiriman ke Pelanggan**, isi **Nomor Resi**, lalu klik **Baru Dikirim**.
5. Setelah pelanggan menerima, klik **Kiriman ke Pelanggan** lagi. Isi tanggal diterima, nama penerima, nomor seri, dan bukti terimanya, lalu klik **Sudah Diterima Pelanggan**.

> **Estafet ke Sales:** kabar kirim dan terima masuk ke pesanannya, tanpa nama pemasok. Bukti terimanya ikut bila Pembelian mencentang **Bukti Boleh Dilihat Sales**.

**Sales**

6. Teruskan nomor resinya ke pelanggan.

## 5. Aturan & Guardrail di Balik Layar

- **Stok gudang tidak berubah.** Barangnya tercatat dari pemasok ke pelanggan, dan nilai pokoknya tetap terhitung.
- **Nama pemasok dan harga beli tidak tampil ke sales.**
- **Garansi mulai dari tanggal diterima pelanggan,** bukan dari tanggal kirim.
- **Yang datang sebagian dicatat sebagian.** Sisanya tetap ditunggu.
- **DP yang belum dibayar terlihat di PO.** Pembelian meminta pemasok menunggu, atau menulis alasan bila barangnya telanjur berangkat.
- **Bukti terima disimpan Pembelian,** karena surat jalan pemasok biasanya memuat namanya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Konfirmasi ditolak karena belum punya pemasok | Produknya belum punya daftar harga pemasok | Minta Pembelian mengisinya di produk |
| **Kirim Langsung** tidak bisa diubah | Pesanannya sudah dikonfirmasi | Tentukan sebelum konfirmasi. Bila sudah telanjur, batalkan pesanannya dan buat yang baru |
| **Sudah Diterima Pelanggan** ditolak | Jumlah nomor seri tidak sama dengan jumlah barangnya | Isi semua nomor seri, dipisahkan dengan koma |
| Diminta mengisi alasan sebelum dibayar | DP atau pelunasan yang disyaratkan belum masuk | Tunggu pembayarannya. Bila barangnya sudah berangkat, tulis alasannya |
| Barangnya telanjur dikirim ke gudang | Pemasok salah alamat | Hubungi Gudang dan Pembelian sebelum mencatat apa pun |

## 7. Checklist Selesai dengan Benar

- [ ] Status barang di pesanan tertulis terkirim.
- [ ] Nomor seri dan bukti terimanya tersimpan.
- [ ] Pelanggan sudah menerima nomor resinya.
