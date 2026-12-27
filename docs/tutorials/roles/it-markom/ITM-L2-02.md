---
id: ITM-L2-02
title: "Terbitkan artikel produk lalu catat alamat halamannya"
summary: "Artikel sudah disetujui. Pindahkan ke website, lalu catat alamat halamannya supaya sistem bisa memantau tautannya."
primary_role: it-markom
related_roles: [teknisi-qc, sales-b2b]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_pi_content]
menu_paths:
  - "Produk Intelijen ▸ Konten ▸ Kalender Konten"
  - "Produk Intelijen ▸ Konten ▸ Konten"
  - "Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi"
deep_links:
  - label: "Buka Kalender Konten"
    url: "/odoo/action-clickerp_pi_content.action_pi_content_calendar"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Konten"
    url: "/odoo/action-clickerp_pi_content.action_pi_content"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Publikasi"
    url: "/odoo/action-clickerp_pi_content.action_pi_publication"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [artikel, website, terbit, seo, url, publikasi, konten]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Kehadiran Digital ▸ Publikasi. Ada satu artikel yang masih Terjadwal dan 94 yang sudah terbit di dua situs simulasi."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-WEB-01]
key_buttons: ["Jadwalkan", "Buka Publikasi", "Catat Terbit", "Periksa Sekarang", "Buat Versi Baru", "Terbitkan Versi Terbaru", "Minta Ditarik"]
evidence_files:
  - addons/clickerp_pi_content/models/publication.py
  - addons/clickerp_pi_content/models/content.py
  - addons/clickerp_pi_content/models/sources.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Tim IT, Digital & Markom |
| **Dibantu oleh** | Teknisi QC (memastikan isinya benar) dan Sales (memakai tautannya) |
| **Dipakai saat** | Artikel sudah disetujui dan siap tayang di website |
| **Yang harus sudah ada** | Versi artikel yang disetujui, dan akun untuk masuk ke website |
| **Hasil akhir** | Halamannya tayang, dan alamatnya tercatat di ClickERP |

## 2. Skenario Lapangan

Artikel "Cara merawat tachometer" sudah disetujui sejak Selasa. Hari Jumat, Sales bertanya mana tautannya.

Ternyata artikelnya sudah tayang di website, tetapi tidak ada yang mencatatnya. Sistem mengira artikel itu belum terbit, jadi tidak ada yang tahu saat halamannya rusak dua bulan kemudian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kehadiran Digital ▸ Publikasi** dan cari satu yang berstatus **Terjadwal**.
2. Buka kontennya. Bandingkan judul, isi, dan data SEO di versinya.
3. Buka satu publikasi yang sudah terbit dan baca **URL** serta hasil pemeriksaan tautannya. Jangan mencatat terbit saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka kontennya dan pastikan **Website Tujuan** terisi, lalu klik **Jadwalkan**.
2. Buka versi yang disetujui, lalu salin **Judul Terbit** dan **Isi** ke website.
3. Salin juga **Judul SEO**, **Deskripsi SEO**, dan **Slug**. Jangan mengubah kalimatnya di website.
4. Tayangkan halamannya, lalu buka alamatnya di jendela penyamaran untuk memastikan pengunjung bisa membacanya.
5. Kembali ke kontennya dan klik **Buka Publikasi**.
6. Tempel alamat lengkapnya di **URL**, lalu klik **Catat Terbit**.
7. Klik **Periksa Sekarang** untuk memastikan ClickERP bisa membuka halamannya.
8. Bila websitenya lebih dari satu, ulangi untuk tiap publikasi.

> **Estafet ke Teknisi QC:** bila spesifikasinya berubah sebelum terbit, sistem menolak pencatatannya. Minta ia memastikan angka yang baru sebelum Anda menulis versi berikutnya.

> **Estafet ke Sales:** kirim tautannya setelah statusnya **Tayang**, bukan setelah artikelnya disetujui.

## 5. Aturan & Guardrail di Balik Layar

- **ClickERP tidak mengirim artikel ke website.** Menyalin dan menayangkannya tetap pekerjaan Anda.
- **Sumbernya diperiksa ulang saat dicatat.** Produk yang diblokir, spesifikasi yang berubah, atau harga yang berakhir membuat pencatatannya ditolak.
- **Alamatnya harus berada di situs yang dipilih.** Tautan ke situs lain ditolak.
- **Halaman lama digantikan otomatis.** Saat versi baru dicatat di website yang sama, publikasi sebelumnya ditutup.
- **Publikasi yang pernah tayang tidak bisa dihapus.** Riwayatnya dipertahankan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Catat Terbit** meminta URL | Kolomnya masih kosong | Tayangkan dulu halamannya, lalu tempel alamatnya |
| Publikasi ditolak karena sumber berubah | Spesifikasi atau harganya berganti setelah disetujui | Klik **Buat Versi Baru**, perbaiki, lalu ajukan lagi. Turunkan dulu halamannya bila sudah tayang |
| Alamatnya bukan bagian dari website | Situs yang dipilih berbeda, atau salah tempel | Periksa **Website** di publikasinya |
| Status halamannya **Tautan Rusak** | Halamannya pindah atau terhapus | Perbaiki alamatnya. Lihat [Halaman produk rusak atau memuat spesifikasi lama](/help/ITM-L3-02) |
| Isi di website berbeda dari yang disetujui | Diedit langsung di website | Samakan kembali. ClickERP tidak membaca isi halaman Anda |
| Artikelnya harus diturunkan | Produknya ditarik atau isinya salah | Klik **Minta Ditarik**, turunkan halamannya, lalu klik **Sudah Ditarik** |

## 7. Checklist Selesai dengan Benar

- [ ] Halamannya terbuka tanpa masuk akun.
- [ ] **URL** di publikasi sama dengan alamat di peramban.
- [ ] Pemeriksaan tautannya berhasil.
- [ ] Sales sudah menerima tautannya.
