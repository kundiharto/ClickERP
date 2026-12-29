---
id: FIN-L2-04
title: "Aset tetap dari dibeli, disusutkan, sampai dijual atau hilang"
summary: "Catat laptop, kendaraan, dan alat kerja sebagai aset, susutkan tiap bulan, lalu lepaskan dengan benar saat dijual atau rusak."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L2
category: variation
modules: [clickerp_account_asset, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Keuangan & Akuntansi ▸ Tinjauan ▸ Kontrol ▸ Item Jurnal"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Aset"
  - "Keuangan & Akuntansi ▸ Konfigurasi ▸ Akuntansi ▸ Model Penyusutan"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Item Jurnal"
    url: "/odoo/items"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Aset"
    url: "/odoo/action-clickerp_account_asset.action_account_asset"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Model Penyusutan"
    url: "/odoo/action-clickerp_account_asset.action_account_asset_model"
    required_permissions: [account.group_account_manager]
tags: [aset tetap, penyusutan, jual aset, aset hilang, aset rusak, inventaris kantor]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Tagihan pemasok untuk barang yang dipakai sendiri, bukan untuk dijual."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Hitung Penyusutan", "Posting Penyusutan Jatuh Tempo", "Jual / Lepas"]
evidence_files:
  - addons/clickerp_account_asset/models/account_asset.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Manajer Keuangan, yang menyiapkan Model Penyusutan |
| **Dipakai saat** | Perusahaan membeli barang yang dipakai lebih dari setahun |
| **Yang harus sudah ada** | Tagihan pembeliannya, dan masa manfaat yang disepakati |
| **Hasil akhir** | Nilai asetnya turun tiap bulan, dan pelepasannya tercatat beserta untung atau ruginya |

## 2. Skenario Lapangan

Perusahaan membeli mobil operasional. Harganya masuk sebagai biaya bulan itu, sehingga labanya anjlok.

Dua tahun kemudian mobilnya dijual. Uangnya dicatat sebagai pendapatan, sementara mobilnya masih tertulis di daftar inventaris di laptop seseorang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Aset**, lalu lihat kolom statusnya.
2. Buka **Item Jurnal**, lalu centang satu baris. Menu **Tindakan** memuat **Buat Aset**.

Berhenti sebelum mengklik **Buat Aset** bila tidak ingin menambah data.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Periksa sekali saja:** Manajer Keuangan membuka **Model Penyusutan**. Tiga belas golongan umum sudah tersedia beserta akunnya. Pastikan masa manfaatnya ke konsultan pajak, lalu arsipkan yang tidak dipakai.
2. Catat dan posting tagihannya seperti biasa. Pilih akun aset tetap di barisnya, bukan akun biaya.
3. Buka **Item Jurnal**, cari nomor tagihannya, centang baris asetnya, lalu klik **Tindakan ▸ Buat Aset**. Aset barunya berstatus draf.
4. **Model Penyusutan** sudah terpilih dari akunnya. Periksa nilai dan tanggal mulainya, lalu klik **Hitung Penyusutan** untuk melihat jadwalnya.
5. Klik **Konfirmasi**.
6. Penyusutan yang jatuh tempo diposting sendiri tiap hari. Tiap akhir bulan, periksa apakah ada yang tertinggal, lalu klik **Posting Penyusutan Jatuh Tempo**.
7. **Dijual:** buat dan posting faktur penjualannya dengan akun aset tetap di barisnya. Buka asetnya, klik **Jual / Lepas**, pilih jual, lalu pilih fakturnya.
8. **Hilang, rusak, atau dibuang:** klik **Jual / Lepas**, pilih lepas, isi tanggal dan akun kerugiannya.

> **Estafet ke bagian umum:** sebutkan nama dan nomor asetnya supaya barangnya ikut diberi label. Barang yang dipegang karyawan dicatat juga di data karyawannya.

## 5. Aturan & Guardrail di Balik Layar

- **Aset tidak bisa dikonfirmasi tanpa akun dan jurnal.** Model Penyusutan mengisinya sekaligus.
- **Model yang sudah Anda ubah atau hapus tidak dikembalikan** saat aplikasinya diperbarui.
- **Tanah, software, dan alat berat besar tidak punya model bawaan.** Buat sendiri bila perlu.
- **Penyusutan yang belum diposting menahan penutupan tahun.** Lihat [tutup tahun buku](/help/FIN-L4-04).
- **Sisa nilainya dihitung sendiri saat dilepas.** Selisihnya dengan harga jual menjadi untung atau rugi.
- **Penyusutan menurut pajak bisa berbeda dengan pembukuan.** Panduan ini hanya mencakup pembukuan. Tanyakan golongan dan tarif pajaknya ke konsultan pajak Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Konfirmasi ditolak karena akun kosong | Akun di tagihannya belum punya model | Pilih model lain, atau isi akun penyusutan, akun beban, dan jurnalnya sendiri |
| Pembeliannya sudah terlanjur masuk biaya | Akun di baris tagihannya keliru | Minta akuntan memindahkannya dengan entri jurnal, lalu buat asetnya |
| Faktur penjualan aset tidak bisa dipilih saat menjual | Baris fakturnya memakai akun pendapatan | Kembalikan fakturnya ke draf, ganti akunnya ke akun aset, lalu posting lagi |
| Aset berhenti dipakai sementara | Misalnya sedang direnovasi | Klik **Jeda**, lalu **Lanjutkan Penyusutan** saat dipakai lagi |
| Masa manfaatnya ternyata salah | Baru ketahuan setelah berjalan | Klik **Ubah Penyusutan**. Yang sudah diposting tidak berubah |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap barang yang dipakai lebih dari setahun tampil di **Aset**, bukan di biaya.
- [ ] Tidak ada penyusutan jatuh tempo yang masih draf.
- [ ] Barang yang sudah dijual atau hilang tidak lagi berstatus berjalan.
