---
id: PUR-L2-06
title: "Barang titipan pemasok: terima dulu, bayar setelah laku"
summary: "Terima barang titipan tanpa PO, jual seperti biasa, lalu tagihkan hanya yang sudah terkirim ke pelanggan."
primary_role: purchasing
related_roles: [gudang, finance, sales-b2b]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [clickerp_consignment, purchase, stock, account]
menu_paths:
  - "Pembelian ▸ Order ▸ Titipan Pemasok ▸ Pemasok Penitip"
  - "Pembelian ▸ Order ▸ Titipan Pemasok ▸ Barang Laku"
deep_links:
  - label: "Buka Pemasok Penitip"
    url: "/odoo/action-clickerp_consignment.action_vendor"
    required_permissions: [clickerp_consignment.group_consign_in_buyer]
  - label: "Buka Barang Laku"
    url: "/odoo/action-clickerp_consignment.action_sold"
    required_permissions: [clickerp_consignment.group_consign_in_buyer]
tags: [titip jual, konsinyasi, barang titipan, pemasok, harga titip, tagihan]
required_permissions: [purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengaturan ▸ Inventaris ▸ Titip Jual. Menunya baru tampil setelah arahnya dinyalakan."
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_consignment/models/settlement.py
  - addons/clickerp_consignment/views/vendor_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Pembelian | Mendaftarkan pemasok penitip, mengisi harga titip, dan menagihkan yang laku |
| Gudang | Menerima barangnya tanpa PO dan mengirimnya seperti biasa |
| Keuangan | Memeriksa dan memposting tagihannya |

**Dipakai saat** pemasok menaruh barangnya di gudang kita dan baru dibayar setelah laku. **Hasil akhirnya** pemasok ditagihkan sebanyak yang terkirim ke pelanggan, tidak kurang dan tidak dua kali.

## 2. Skenario Lapangan

Pemasok menitipkan sepuluh pH meter. Gudang mencatatnya lewat PO biasa, jadi tagihannya terbit penuh dan persediaannya naik.

Tiga bulan kemudian baru empat yang laku, dan enam sisanya sudah terlanjur dibayar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pemasok Penitip** dan lihat harga titip tiap barangnya.
2. Buat penerimaan baru tanpa PO dan pilih pemasok itu. Perhatikan **Barang Titipan** tercentang sendiri.
3. Buka **Barang Laku** untuk melihat yang sudah terkirim tetapi belum ditagihkan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Daftarkan pemasoknya di **Pemasok Penitip**, lalu isi harga titip tiap barang.
2. Gudang menerima barangnya lewat penerimaan biasa tanpa PO.
3. Sales menjualnya seperti barang lain.
4. Buka **Barang Laku**, lalu klik **Tagihkan yang Laku**.
5. Periksa draf tagihannya bersama laporan pemasok, lalu serahkan ke Keuangan.

> **Estafet ke Keuangan:** tagihannya masih draf. Posting sebelum tutup bulan supaya pokok penjualannya jatuh di bulan yang sama.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak masuk nilai persediaan.** Barangnya tetap milik pemasok sampai terkirim ke pelanggan.
- **Satu pengiriman ditagihkan satu kali.** Retur pelanggan mengurangi jumlahnya, dan bila returnya lebih besar, yang dibuat nota kredit.
- **Tagihan yang dibatalkan melepas barangnya,** jadi bisa ditagihkan lagi. Salinan tagihannya tidak bisa dikonfirmasi.
- **PO barang laku berdiri sendiri,** tidak bisa digabung atau ditambahi barang lain.
- **Titip jual tidak bisa dimatikan** selama masih ada yang belum selesai.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menunya tidak ada | Titip jual masih mati | Nyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual |
| Penerimaannya ditolak | Dibuat dari PO, tetapi pemiliknya pemasok penitip | Buat penerimaan baru tanpa PO |
| Selisih tampil di tagihan | Jumlah atau harganya diubah tangan | Cocokkan dengan laporan pemasok. Selisihnya tidak ditagihkan lagi |
| Barang titipannya hilang atau rusak | Tidak pernah terkirim ke pelanggan | Selesaikan langsung dengan pemasok. Tidak ikut ditagihkan |

## 7. Checklist Selesai dengan Benar

- [ ] Daftar **Barang Laku** kosong setelah ditagihkan.
- [ ] Jumlah di tagihan sama dengan yang terkirim dikurangi retur.
- [ ] Laporannya sudah diterima pemasok.
