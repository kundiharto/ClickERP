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
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Jadwalkan", "Salin Paket Terbit", "Buka Publikasi", "Catat Terbit", "Periksa Sekarang", "Buat Versi Baru", "Terbitkan Versi Terbaru", "Minta Ditarik"]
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

1. Buka kontennya, lalu klik **Jadwalkan**. **Website Tujuan** dipilih sebelum artikelnya diajukan, karena ikut disetujui.
2. Klik **Salin Paket Terbit**. Judul, isi, dan data SEO tersalin sekaligus. Tempel di editor website, pindahkan data SEO ke kolomnya, lalu hapus dari isi halaman.
3. Tayangkan halamannya, lalu buka alamatnya di jendela penyamaran untuk memastikan pengunjung bisa membacanya.
4. Klik **Buka Publikasi** dan cocokkan **URL**-nya. Alamatnya sudah diusulkan; betulkan bila berbeda.
5. Klik **Catat Terbit**. ClickERP membuka halamannya dan mencocokkan judulnya. Bila websitenya lebih dari satu, ulangi untuk tiap publikasi.

> **Estafet ke Teknisi QC:** bila spesifikasinya berubah sebelum terbit, sistem menolak pencatatannya. Minta ia memastikan angka yang baru sebelum Anda menulis versi berikutnya.

> **Estafet ke Sales:** kirim tautannya setelah statusnya **Tayang**, bukan setelah artikelnya disetujui.

## 5. Aturan & Guardrail di Balik Layar

- **ClickERP tidak mengirim artikel ke website.** Menempel dan menayangkannya tetap pekerjaan Anda. Gambarnya diunggah sendiri.
- **Hanya versi yang disetujui yang bisa disalin.**
- **Pemeriksaan halamannya tidak menahan pekerjaan.** Bila halamannya belum bisa dibuka atau judulnya berbeda, pilih **Perbaiki Dulu** atau **Tetap Catat Terbit**. Peringatannya ikut tercatat.
- **Sumbernya diperiksa ulang saat dicatat.** Produk yang diblokir, spesifikasi yang berubah, atau harga yang berakhir membuat pencatatannya ditolak.
- **Alamatnya harus berada di situs yang dipilih.** Tautan ke situs lain ditolak.
- **Halaman lama digantikan otomatis.** Saat versi baru dicatat di website yang sama, publikasi sebelumnya ditutup.
- **Publikasi yang pernah tayang tidak bisa dihapus.** Riwayatnya dipertahankan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Halaman Belum Bisa Dipastikan** muncul, padahal halamannya benar | Halamannya di balik login, memakai http, atau judulnya dibuat skrip | Periksa sendiri, lalu klik **Tetap Catat Terbit** |
| Alamat usulannya salah | Artikel di website Anda berada di folder tertentu | Isi **Folder Artikel** di pengaturan websitenya |
| Publikasi ditolak karena sumber berubah | Spesifikasi atau harganya berganti setelah disetujui | Klik **Buat Versi Baru**, perbaiki, lalu ajukan lagi. Turunkan dulu halamannya bila sudah tayang |
| Alamatnya bukan bagian dari website | Situs yang dipilih berbeda, atau salah tempel | Periksa **Website** di publikasinya |
| Status halamannya **Tautan Rusak** | Halamannya pindah atau terhapus | Perbaiki alamatnya. Lihat [Halaman produk rusak atau memuat spesifikasi lama](/help/ITM-L3-02) |
| Isi di website berbeda dari yang disetujui | Diedit langsung di website | Samakan kembali. ClickERP tidak membaca isi halaman Anda |
| Website tujuannya perlu ditambah | Website ikut disetujui bersama isinya | Klik **Buat Versi Baru**, tambahkan websitenya, lalu ajukan lagi |
| Produknya tidak boleh tampil di website itu | Rencananya **Jangan ditampilkan** | Lihat [Pindahkan alamat halaman dan tahan produk yang tidak boleh tampil](/help/ITM-L3-07) |
| Artikelnya harus diturunkan | Produknya ditarik atau isinya salah | Klik **Minta Ditarik**, turunkan halamannya, lalu klik **Sudah Ditarik** |

## 7. Checklist Selesai dengan Benar

- [ ] Halamannya terbuka tanpa masuk akun.
- [ ] **URL** di publikasi sama dengan alamat di peramban.
- [ ] Pemeriksaan tautannya berhasil.
- [ ] Sales sudah menerima tautannya.
