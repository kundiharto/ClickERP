---
id: ITM-L3-02
title: "Halaman produk rusak atau memuat spesifikasi lama"
summary: "Temukan halaman produk yang rusak atau memuat spesifikasi lama, perbaiki atau tarik halamannya, dan catat hasilnya."
primary_role: it-markom
related_roles: [teknisi-qc, purchasing]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_pi_content, clickerp_pi_dossier]
menu_paths:
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Halaman Produk per Website"
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Pemeriksa Tautan"
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi"
  - "Produk Intelijen ▸ Produk ▸ Dampak Perubahan Spesifikasi"
deep_links:
  - label: "Buka Halaman Produk per Website"
    url: "/odoo/action-clickerp_pi_content.action_pi_product_website"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Pemeriksa Tautan"
    url: "/odoo/action-clickerp_pi_content.action_pi_link_check"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Publikasi"
    url: "/odoo/action-clickerp_pi_content.action_pi_publication"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Dampak Perubahan Spesifikasi"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_spec_impact"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [tautan rusak, website, spesifikasi lama, publikasi, tarik halaman]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Publikasi berstatus terbit. Jangan klik Periksa Sekarang pada alamat website sungguhan saat latihan."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Periksa Sekarang", "Minta Ditarik", "Sudah Ditarik", "Tandai Sudah Diperiksa", "Terbitkan Versi Terbaru"]
evidence_files:
  - addons/clickerp_pi_content/models/publication.py
  - addons/clickerp_pi_content/models/link_target.py
  - addons/clickerp_pi_dossier/models/impact.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Konten & Web | Memperbaiki halaman dan mencatat hasilnya |
| Teknisi | Memastikan spesifikasi yang benar |
| Staf Pembelian | Mengabari perubahan dari pemasok |

**Dipakai saat** tautan produk mati, atau spesifikasinya berubah setelah halamannya terbit. **Hasil akhirnya** pelanggan membaca halaman yang hidup dan isinya benar.

## 2. Skenario Lapangan

Sales mengirim tautan produk ke calon pelanggan. Halamannya tidak ditemukan karena alamatnya diganti bulan lalu.

Halaman lain masih hidup, tetapi ketelitiannya memakai angka lama. Pelanggan membeli berdasarkan angka itu, lalu mengembalikan alatnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi**. Pilih satu yang berstatus terbit.
2. Coba **Minta Ditarik**, lalu **Sudah Ditarik**. Keduanya hanya mengubah catatan di sini, bukan websitenya.
3. **Periksa Sekarang** membuka alamat aslinya lewat internet. Di data latihan, lewati tombol itu.

## 4. Langkah Penyelesaian & Titik Estafet

**Bila tautannya rusak**

1. Buka **Halaman Produk per Website** dan saring **Tautan rusak**. Untuk artikel, lihat **Publikasi** yang berstatus rusak. Pembuatnya juga mendapat tugas perbaikan.
2. Baca **Status HTTP** dan **Hasil Pemeriksaan**. Buka alamatnya di peramban untuk memastikan.
3. Perbaiki halamannya di website, atau catat alamat barunya bila halamannya pindah: di **Halaman Produk per Website** langsung di daftarnya, di **Publikasi** lewat **Ganti Alamat**. Lalu klik **Periksa Sekarang**.

**Bila spesifikasinya berubah**

4. Buka **Dampak Perubahan Spesifikasi**. Daftarnya memuat penawaran dan konten yang masih memakai data lama.

> **Estafet ke Teknisi:** bila angkanya diragukan, minta kepastian sebelum menulis ulang.

5. Buka kontennya, klik **Buat Versi Baru**, perbarui isinya, lalu klik **Ajukan**.
6. Setelah disetujui, klik **Salin Paket Terbit** dan perbarui halaman di website. Buka publikasinya, lalu klik **Terbitkan Versi Terbaru**.
7. Kembali ke daftar dampak, lalu klik **Tandai Sudah Diperiksa**.

**Bila halamannya harus turun**

8. Klik **Minta Ditarik** di publikasinya. Setelah halamannya benar-benar dihapus dari website, klik **Sudah Ditarik**.

> **Estafet ke Sales:** kabari tautan penggantinya, atau bahwa halamannya sudah tidak ada.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem mencatat, website yang menampilkan.** Mengubah status di sini tidak mengubah halaman di internet. Perbaikannya tetap dikerjakan di website.
- **Isi yang sudah disetujui tidak bisa diubah langsung.** Perubahannya lewat versi baru, supaya selalu jelas versi mana yang pernah tayang.
- **Halaman lama tetap tercatat terbit selama versi barunya ditulis.** Bila isinya menyesatkan, tarik dulu halamannya.
- **Tanda dampak hanya dibuat saat spesifikasi resmi produknya direvisi.** Kabar lisan dari pemasok tidak menandai apa pun.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tautan ditandai rusak, tetapi bisa dibuka | Website sedang mati saat diperiksa | Klik **Periksa Sekarang** lagi |
| URL baru ditolak | Alamatnya di luar domain website yang dipilih | Pilih website yang benar, atau perbaiki alamatnya |
| "Masih ada versi yang belum selesai" | Versi sebelumnya masih draf atau ditinjau | Selesaikan versi itu dulu |
| Dampaknya menunjuk penawaran milik sales | Tim konten tidak bisa mengubah penawaran | Kabari sales pemiliknya, lalu tandai setelah ia menjawab |

## 7. Checklist Selesai dengan Benar

- [ ] Alamatnya dibuka sendiri di peramban, dan isinya benar.
- [ ] Tidak ada tautan rusak atau dampak terbuka untuk produk itu.
- [ ] Halaman yang ditarik memang sudah tidak bisa dibuka.
