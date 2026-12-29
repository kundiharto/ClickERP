---
id: ITM-L3-07
title: "Pindahkan alamat halaman dan tahan produk yang tidak boleh tampil"
summary: "Alamat lama jangan hilang, dan produk yang dilarang prinsipal jangan sampai tayang di website yang salah."
primary_role: it-markom
related_roles: [purchasing, manajer-direksi, sales-b2b]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_pi_content, clickerp_publish]
menu_paths:
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi"
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Riwayat Alamat"
  - "ClickPublish ▸ Website ▸ Tetapkan Rencana Tampil"
deep_links:
  - label: "Buka Publikasi"
    url: "/odoo/action-clickerp_pi_content.action_pi_publication"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Riwayat Alamat"
    url: "/odoo/action-clickerp_pi_content.action_pi_url_history"
    required_permissions: [clickerp_pi_core.group_pi_content]
tags: [ganti alamat, pengalihan, pengalihan 301, jangan ditampilkan, larangan tampil, url]
required_permissions: [clickerp_pi_core.group_pi_content]
visibility: role_restricted
status: verified
sandbox_anchor: "Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi. Buka satu halaman yang sudah terbit, lalu baca tombolnya tanpa mengubah alamat."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_pi_content/models/url_history.py
  - addons/clickerp_pi_content/models/link_target.py
  - addons/clickerp_pi_content/models/publication.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Markom | Mencatat alamat baru dan menarik halaman yang dilarang |
| Purchasing | Memberi tahu batasan dari prinsipal |
| Penanggung jawab website | Memasang pengalihannya di website |

**Dipakai saat** halaman pindah alamat, atau sebuah produk tidak boleh tampil di website tertentu. **Hasil akhirnya** pengunjung dan mesin pencari tidak menemui halaman mati, dan produknya tidak tayang di tempat yang salah.

## 2. Skenario Lapangan

Website dirapikan dan tiga puluh halaman berganti alamat. Alamat lamanya tidak dicatat, jadi tautan di email dan mesin pencari menuju halaman kosong.

Minggu yang sama, prinsipal menegur karena alatnya tampil di website yang tidak punya hak distribusinya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu publikasi yang sudah **Terbit** dan cari tombol **Ganti Alamat**.
2. Baca kedua sebabnya, lalu tutup tanpa menyimpan.
3. Buka **Riwayat Alamat** dan perhatikan kolom **Dialihkan Ke**.

## 4. Langkah Penyelesaian & Titik Estafet

**Halamannya pindah**

1. Pindahkan halamannya di website, lalu buka publikasinya dan klik **Ganti Alamat**.
2. Isi alamat barunya. Pilih *Halamannya dipindah*, atau *Alamatnya salah catat* bila hanya salah ketik.
3. Buka **Riwayat Alamat** dan saring calon pengalihan. Pasang pengalihannya di website.

**Produknya tidak boleh tampil**

4. Buka **Tetapkan Rencana Tampil**, lalu pilih produk dan websitenya.
5. Pilih **Jangan ditampilkan**, tulis alasannya, lalu klik **Tetapkan**.
6. Halamannya sudah tayang? Turunkan di website, lalu klik **Sudah Ditarik** di publikasinya.

> **Estafet ke penanggung jawab website:** halaman yang dilarang tetapi masih tayang langsung menjadi tugasnya.

## 5. Aturan & Guardrail di Balik Layar

- **Larangan tampil menahan semua jalan:** jadwal, salin paket, dan catat terbit.
- **Riwayat alamat tidak bisa diubah atau dihapus siapa pun.**
- **Halaman yang pindah beberapa kali diarahkan langsung ke alamat terakhirnya.** Alamat yang dipakai lagi tidak ikut dialihkan.
- **Alamat yang sedang dipakai halaman lain ditolak,** dan pesannya menyebut halamannya.
- **ClickERP tidak menyentuh website.** Menurunkan halaman dan memasang pengalihan dikerjakan orang.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Ganti Alamat** tidak tampil | Publikasinya belum terbit | Isi **URL**-nya langsung |
| Produknya ditahan padahal boleh | Rencananya masih **Jangan ditampilkan** | Kembalikan ke **Harus tampil**. Permintaan tariknya ikut batal |
| Ditandai dilarang, masih tayang | Alamatnya dicatat langsung, tanpa publikasi | Turunkan halamannya, lalu kosongkan alamatnya di daftar |
| Terbitnya tertahan karena angka | Websitenya menahan angka yang belum terverifikasi | Minta verifikasi, atau ubah menjadi *Peringatkan* di pengaturan websitenya |

## 7. Checklist Selesai dengan Benar

- [ ] Alamat lama sudah dialihkan di website.
- [ ] Alasan larangannya tertulis.
- [ ] Tidak ada baris di saringan **Dilarang, masih tayang**.
