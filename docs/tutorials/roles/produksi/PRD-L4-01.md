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
friction_level: smooth
current_step_count: 9
automation_potential: partial
friction_refs: []
key_buttons: ["Isi Usulan", "Replenish Semua", "Atur Produk", "Riwayat Replenish"]
evidence_files:
  - addons/clickerp_mrp_mps/models/mps.py
  - addons/clickerp_mrp_mps/models/mps_forecast.py
  - addons/clickerp_mrp_mps/models/mps_run.py
  - addons/clickerp_mrp_mps/views/mps_views.xml
  - addons/clickerp_mrp_mps/static/src/mps.xml
  - addons/clickerp_mrp_mps/static/src/preview.xml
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
3. Klik **Isi Usulan**. Pilih berapa minggu ke belakang yang dirata-rata, periksa angkanya, lalu klik **Isi … Produk**. Setelah itu tanyakan ke Penjualan apa yang akan berbeda, misalnya proyek besar, dan ketik angkanya di baris **Peramalan**.
4. Baca **Stok akhir**. Angka merah berarti stoknya di bawah stok pengaman.
5. Klik **Replenish Semua**. Di **Tinjau Sebelum Dibuat**, periksa jumlah, jenis pasokan, dan pemasoknya. Yang tercentang dari awal adalah periode terdekat dan semua yang **Pesan Paling Lambat**-nya jatuh di periode ini atau sudah lewat. Barang yang kekurangannya tertutup kiriman menyusul tidak dicentang; centang bila tidak bisa menunggu.
6. Baca baris yang bertanda merah **lewat … hari**. Barangnya tidak akan sampai pada waktunya dengan pemasok itu, dan perkiraan datangnya tertulis di bawahnya. Cari pemasok lain, atau kabari Penjualan dengan tanggal itu. Lalu klik **Buat … Pasokan**.

> **Estafet ke Staf Pembelian:** permintaan pembeliannya masih draf. Nomor MPS-nya tertulis di **Sumber**. Sebut mana yang paling mendesak.

**Staf Pembelian**

7. Kirim permintaannya ke pemasok. Tanggal datangnya sudah terisi dari waktu kirim mereka; ubah bila jawabannya berbeda, dan jadwal induk mengikutinya.

**Manajer Produksi**

8. Buka **Jadwal Produksi (Gantt)** untuk melihat order produksinya dan memastikan tidak menumpuk di hari yang sama.
9. Bila kebutuhannya bertambah setelah pasokan dibuat, ubah ramalannya saja. **Replenish** menawarkan tambahannya, tanpa mengulang yang sudah dipesan.

## 5. Aturan & Guardrail di Balik Layar

- **Kebutuhan memakai angka yang lebih besar** antara ramalan dan pesanan nyata, bukan jumlah keduanya. Pesanan yang masuk mengurangi ramalan, bukan menambahnya.
- **Pasokan yang sudah dibuat dihitung sekali,** sejak masih draf sampai barangnya masuk. Yang dibatalkan ditawarkan lagi.
- **Pesanan yang mundur tidak dipesan dua kali.** **Stok akhir** tetap merah pada minggu barangnya belum datang.
- **Tanggal datang tidak lebih cepat dari waktu kirim pemasok.** Bila tenggatnya sudah lewat, order memakai hari ini ditambah waktu kirim. Kebutuhan mendesak yang digabung ke order draf lama memajukan tanggal order itu.
- **Isi paket dihitung sendiri** bila isinya juga terdaftar di jadwal induk. Yang tidak terdaftar tidak dihitung.
- **Pesan Paling Lambat dihitung mundur** dari tanggal kebutuhan: waktu kirim pemasok yang akan dipakai, ditambah hari persiapan pembelian. Barang produksi memakai waktu produksi dan hari persiapan bahannya.
- **Tidak ada yang dibuat sebelum pratinjaunya disetujui.** Bila angkanya berubah sejak pratinjau dibuka, pembuatannya ditolak.
- **Usulan ramalan adalah rata-rata barang yang terkirim** ke pelanggan, dikurangi retur. Periode berjalan dikurangi yang sudah terkirim. Usulannya tidak mengenal musim, promosi, atau proyek besar.
- **Angka yang Anda ketik tidak ditimpa usulan,** termasuk nol. Kotak bergaris putus-putus berisi usulan, dan bisa diisi ulang kapan saja.
- **Hanya Manajer Produksi yang bisa menambah produk** ke jadwal induk.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Belum ada pemasok pada produknya" | Produknya dibeli, tetapi pemasoknya kosong | Minta Pembelian mengisinya, lalu buka lagi pratinjaunya |
| "Belum ada daftar bahan (BoM)" | Resepnya belum dibuat | Buat resepnya dulu |
| "Angkanya sudah berubah sejak pratinjau dibuka" | Pasokannya baru saja dibuat orang lain | Tutup, lalu buka lagi pratinjaunya |
| Usulannya terlalu besar atau terlalu kecil | Ada pesanan besar yang tidak berulang, atau penjualannya sedang berubah | Klik **Urungkan**, lalu pilih rentang yang lain. Bisa juga ketik angkanya sendiri |
| Produknya tidak punya usulan | Belum ada yang terkirim pada rentang itu | Isi **Peramalan** sendiri |
| Salah membuat pasokan | Jumlah atau minggunya keliru | Buka **Riwayat Replenish**, pilih nomornya, lalu klik **Batalkan yang Belum Berjalan** |
| **Stok akhir** merah, tetapi tidak ada yang bisa dibuat | Pasokannya sudah dipesan, tetapi datangnya setelah dibutuhkan | Tagih pemasoknya, atau isi angka lebih besar di baris **Replenish** bila memang perlu pengganti |
| Barisnya bertanda merah **lewat … hari** | Waktu kirim pemasoknya lebih lama dari sisa waktunya | Cari pemasok lain, atau kabari Penjualan hari itu juga |
| **Pesan Paling Lambat** terasa keliru | Waktu kirim di pemasok produknya belum sesuai kenyataan | Minta Pembelian membetulkannya di produk, lalu buka lagi pratinjaunya |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada **Stok akhir** merah untuk minggu yang masih bisa dikejar.
- [ ] Tidak ada **Pesan Paling Lambat** di minggu ini yang belum dipesan.
- [ ] Tidak ada tanda **lewat tanggal** yang belum ditindaklanjuti.
