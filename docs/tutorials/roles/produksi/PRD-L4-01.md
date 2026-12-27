---
id: PRD-L4-01
title: "Susun rencana produksi mingguan dari ramalan dan stok pengaman"
summary: "Isi ramalan per minggu, tinjau usulannya, lalu buat order produksi dan permintaan pembelian sebelum terlambat."
primary_role: produksi
related_roles: [purchasing, gudang, manajer-direksi]
department: "Teknik & Layanan"
level: L4
category: control_strategy
modules: [clickerp_mrp_mps, clickerp_mrp_planning]
menu_paths:
  - "Manufaktur ▸ Perencanaan ▸ Jadwal Induk Produksi (MPS)"
  - "Manufaktur ▸ Konfigurasi ▸ Produk Jadwal Induk"
  - "Manufaktur ▸ Perencanaan ▸ Jadwal Produksi (Gantt)"
deep_links:
  - label: "Buka Jadwal Induk Produksi"
    url: "/odoo/action-clickerp_mrp_mps.action_clickerp_mps"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buka Produk Jadwal Induk"
    url: "/odoo/action-clickerp_mrp_mps.action_mps_line"
    required_permissions: [mrp.group_mrp_manager]
  - label: "Buka Jadwal Produksi"
    url: "/odoo/action-clickerp_mrp_planning.action_clickerp_planning"
    required_permissions: [mrp.group_mrp_user]
tags: [rencana produksi, ramalan, stok pengaman, replenish, mps]
required_permissions: [mrp.group_mrp_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Dua belas produk yang sudah terdaftar di Jadwal Induk Produksi dengan stok pengaman."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 9
automation_potential: partial
friction_refs: [FRIC-MPS-04]
key_buttons: ["Replenish Semua", "Atur Produk", "Riwayat Replenish"]
evidence_files:
  - addons/clickerp_mrp_mps/models/mps.py
  - addons/clickerp_mrp_mps/models/mps_run.py
  - addons/clickerp_mrp_mps/views/mps_views.xml
  - addons/clickerp_mrp_mps/static/src/mps.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Produksi | Mengatur produk, mengisi ramalan, dan membuat pasokannya |
| Staf Pembelian | Memproses permintaan pembelian yang terbentuk |
| Gudang | Membereskan transfer yang lewat tanggal |
| Manajer Penjualan | Memberi perkiraan permintaan |

**Dipakai saat** awal minggu. **Hasil akhirnya** kebutuhan beberapa minggu ke depan sudah punya order produksi atau permintaan pembelian.

## 2. Skenario Lapangan

Pesanan 30 paket uji air masuk hari Senin, dan harus dikirim Jumat. Salah satu isinya habis, dan pemasoknya butuh tiga minggu.

Penjualan sebenarnya sudah tahu sejak bulan lalu. Angkanya hanya ada di percakapan, tidak pernah sampai ke Produksi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Manufaktur ▸ Perencanaan ▸ Jadwal Induk Produksi (MPS)** dengan tampilan **Mingguan**.
2. Pilih satu produk, isi **Peramalan** 20 untuk dua minggu lagi, lalu lihat **Usulan** dan **Stok akhir** berubah.
3. Klik **Replenish** di produk itu dan baca pratinjaunya. Klik **Batal** bila hanya ingin melihat.

## 4. Langkah Penyelesaian & Titik Estafet

**Gudang**

1. Bereskan transfer yang bertanda **lewat tanggal** di jadwal induk. Klik tandanya untuk membuka daftarnya. Jumlahnya sudah ikut dihitung di periode berjalan, tetapi penerimaan yang ternyata batal membuat stok tampak lebih banyak.

**Manajer Produksi**

2. Klik **Atur Produk** bila ada produk baru. Isi **Stok Pengaman**, dan **Minimum Replenish** bila pemasoknya punya jumlah minimum.
3. Minta perkiraan permintaan dari Penjualan, lalu isi di baris **Peramalan** per minggu.
4. Baca **Stok akhir**. Angka merah berarti stoknya di bawah stok pengaman.
5. Klik **Replenish Semua**. Di **Tinjau Sebelum Dibuat**, periksa jumlah, jenis pasokan, dan pemasoknya. Yang tercentang dari awal hanya periode terdekat. Barang yang kekurangannya tertutup kiriman menyusul tidak dicentang; centang bila tidak bisa menunggu.
6. Centang juga minggu berikutnya untuk barang yang lama datangnya. Bandingkan waktu kirim pemasoknya dengan tanggal kebutuhannya, lalu klik **Buat … Pasokan**.

> **Estafet ke Staf Pembelian:** permintaan pembeliannya masih draf. Nomor MPS-nya tertulis di **Sumber**. Sebut mana yang paling mendesak.

**Staf Pembelian**

7. Kirim permintaannya ke pemasok, lalu perbarui tanggal datangnya sesuai jawaban mereka.

**Manajer Produksi**

8. Buka **Jadwal Produksi (Gantt)** untuk melihat order produksinya dan memastikan tidak menumpuk di hari yang sama.
9. Bila kebutuhannya bertambah setelah pasokan dibuat, ubah ramalannya saja. **Replenish** menawarkan tambahannya, tanpa mengulang yang sudah dipesan.

## 5. Aturan & Guardrail di Balik Layar

- **Kebutuhan memakai angka yang lebih besar** antara ramalan dan pesanan nyata, bukan jumlah keduanya. Pesanan yang masuk mengurangi ramalan, bukan menambahnya.
- **Pasokan yang sudah dibuat dihitung sekali,** sejak masih draf sampai barangnya masuk. Yang dibatalkan ditawarkan lagi.
- **Pesanan yang mundur tidak dipesan dua kali.** **Stok akhir** tetap merah pada minggu barangnya belum datang.
- **Isi paket dihitung sendiri** bila isinya juga terdaftar di jadwal induk. Yang tidak terdaftar tidak dihitung.
- **Tidak ada yang dibuat sebelum pratinjaunya disetujui.** Bila angkanya berubah sejak pratinjau dibuka, pembuatannya ditolak.
- **Ramalan diisi orang,** belum dihitung dari penjualan yang lalu.
- **Hanya Manajer Produksi yang bisa menambah produk** ke jadwal induk.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Belum ada pemasok pada produknya" | Produknya dibeli, tetapi pemasoknya kosong | Minta Pembelian mengisinya, lalu buka lagi pratinjaunya |
| "Belum ada daftar bahan (BoM)" | Resepnya belum dibuat | Buat resepnya dulu |
| "Angkanya sudah berubah sejak pratinjau dibuka" | Pasokannya baru saja dibuat orang lain | Tutup, lalu buka lagi pratinjaunya |
| Salah membuat pasokan | Jumlah atau minggunya keliru | Buka **Riwayat Replenish**, pilih nomornya, lalu klik **Batalkan yang Belum Berjalan** |
| **Stok akhir** merah, tetapi tidak ada yang bisa dibuat | Pasokannya sudah dipesan, tetapi datangnya mundur | Tagih pemasoknya, atau isi angka lebih besar di baris **Replenish** bila memang perlu pengganti |
| Barang baru akan datang setelah dibutuhkan | Waktu kirim pemasoknya lebih lama dari sisa waktunya | Cari pemasok lain, atau kabari Penjualan hari itu juga |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada **Stok akhir** merah untuk minggu yang masih bisa dikejar.
- [ ] Barang dengan waktu kirim lama sudah dipesan untuk minggu kebutuhannya.
- [ ] Tidak ada tanda **lewat tanggal** yang belum ditindaklanjuti.
