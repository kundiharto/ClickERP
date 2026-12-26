---
id: FIN-L1-01
title: "Catat tagihan pemasok dan cocokkan dengan barang yang sudah datang"
summary: "Isi tagihan dari nomor pesanannya, lalu lihat bedanya dengan barang yang diterima sebelum uangnya keluar."
primary_role: finance
related_roles: [purchasing, gudang]
department: "Keuangan"
level: L1
category: daily_ops
modules: [account, purchase, clickerp_purchase_match]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
deep_links:
  - label: "Buka Tagihan pemasok"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [tagihan, pemasok, vendor bill, pencocokan, penerimaan, hutang]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Tagihan dengan saringan Tidak Cocok."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_purchase_match/models/account_move.py
  - addons/clickerp_roles/views/purchase_match_views.xml
  - addons/clickerp_duplicate_guard/models/account_move.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Finance |
| **Dibantu oleh** | Pembelian untuk harga, Gudang untuk jumlah yang diterima |
| **Dipakai saat** | Tagihan pemasok datang |
| **Yang harus sudah ada** | Pesanan pembelian yang sudah dikonfirmasi |
| **Hasil akhir** | Tagihan terkonfirmasi, tertaut ke pesanannya, dengan status pencocokan yang jelas |

## 2. Skenario Lapangan

Pemasok menagih sepuluh unit, padahal gudang baru menerima delapan. Tagihannya rapi dan jatuh temponya dekat, jadi langsung dibayar.

Dua unit sisanya tidak pernah datang. Uangnya sudah keluar, dan tidak ada yang merasa perlu menagihnya kembali.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Keuangan & Akuntansi ▸ Vendor ▸ Tagihan**, lalu pakai saringan **Tidak Cocok**.
2. Buka salah satunya dan baca tab **Pencocokan**. Cukup dibaca; tidak ada yang perlu diubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di **Tagihan**, klik **Baru**. Di isian **Isi Otomatis**, ketik nomor pesanan pembeliannya lalu pilih. Vendor, barang, harga, dan jumlah yang sudah diterima terisi.
2. Isi **Referensi Tagihan** dengan nomor dari pemasok, lalu isi **Tanggal Tagihan**, persis seperti di dokumennya.
3. Samakan jumlah dan harganya dengan dokumen pemasok, bukan sebaliknya. Bila pemasok menagih sepuluh, tulis sepuluh.
4. Buka tab **Pencocokan**. **Cocok** berarti tagihannya sama dengan pesanan dan barang yang diterima.
5. Bila **Tidak Cocok**, baca alasannya di kotak kuning di atas formulir, lalu tanyakan ke bagian yang disebut di bawah ini.
6. Klik **Konfirmasi**. Tagihan yang tidak cocok tetap tercatat.

> **Estafet ke Gudang atau Pembelian:** bila jumlahnya lebih, tanyakan Gudang apakah barangnya sudah datang tetapi belum divalidasi. Bila harganya beda, tanyakan Pembelian. Statusnya berubah sendiri begitu penerimaannya divalidasi.

## 5. Aturan & Guardrail di Balik Layar

- **Yang dibandingkan tiga hal:** pesanan, barang yang diterima, dan tagihan. Barang yang diretur ikut dihitung.
- **Tagihan yang tidak cocok tetap bisa dicatat.** Yang dapat ditahan adalah pembayarannya, bila perusahaan memilih begitu di Pengaturan.
- **Jasa tanpa penerimaan** dibandingkan dengan jumlah pesanannya.
- **Referensi yang sama** dari pemasok dan tanggal yang sama ditolak, supaya tidak dibayar dua kali.
- **Referensi yang terlupa ditanyakan saat Konfirmasi,** bila tagihannya berasal dari pesanan. Isi di jendela itu, lalu klik **Simpan dan Konfirmasi**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Lebih … dari yang diterima" | Barang belum datang, atau penerimaannya belum divalidasi | Tanyakan Gudang. Jangan mengurangi jumlah di tagihan |
| "Harga lebih tinggi … dari order" | Pemasok menaikkan harga, atau ongkos kirimnya digabung | Tanyakan Pembelian |
| **Tanpa Order** | Tagihannya diketik dari kosong | Wajar untuk listrik atau sewa. Untuk barang, buat ulang lewat **Isi Otomatis** |
| Muncul **Nomor Tagihan Pemasok** | **Referensi Tagihan** masih kosong | Isi nomornya. Bila pemasok memang tidak memberi nomor, klik **Konfirmasi Tanpa Nomor**; itu tercatat di riwayat |
| "Pembayaran ditahan" | Perusahaan menahan pembayaran tagihan yang berbeda | Selesaikan bedanya, atau klik **Minta Pengecualian** dengan alasannya |

## 7. Checklist Selesai dengan Benar

- [ ] **Referensi Tagihan** terisi. Nomor itulah yang mencegah tagihan ganda.
- [ ] Nomor dan tanggal tagihan sama dengan dokumen pemasok.
- [ ] Pencocokannya **Cocok**, atau bedanya sudah ada yang menangani.
- [ ] Dokumen pemasok terlampir di tagihan.
