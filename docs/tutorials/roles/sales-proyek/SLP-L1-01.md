---
id: SLP-L1-01
title: "Siapkan spesifikasi dan dokumen alat untuk berkas pengadaan"
summary: "Lihat apa yang masih kurang dari sebuah alat, minta spesifikasinya diperiksa, dan simpan dokumennya di produknya."
primary_role: sales-proyek
related_roles: [purchasing]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_pi_dossier]
menu_paths:
  - "Produk Intelijen ▸ Produk ▸ Dossier Produk"
  - "Produk Intelijen ▸ Produk ▸ Spesifikasi Produk"
deep_links:
  - label: "Buka Dossier Produk"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_dossier_products"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Spesifikasi Produk"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_product_spec"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [spesifikasi, datasheet, sertifikat, dokumen produk, pengadaan, tender, dossier]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Dossier Produk dengan saringan Dossier kurang dari 50%."
last_verified_at: "2026-12-26"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-DOC-01]
key_buttons: ["Product 360°"]
evidence_files:
  - addons/clickerp_pi_dossier/models/dossier_service.py
  - addons/clickerp_pi_dossier/models/product360.py
  - addons/clickerp_documents/wizard/wizard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan yang menyiapkan berkas pengadaan |
| **Dibantu oleh** | Pembelian yang mengisi spesifikasi, dan Verifikator Teknis yang memeriksanya |
| **Dipakai saat** | Panitia meminta spesifikasi dan sertifikat alat |
| **Yang harus sudah ada** | Produknya sudah terdaftar |
| **Hasil akhir** | Spesifikasi terverifikasi dan dokumennya tersimpan di produk, siap dilampirkan |

## 2. Skenario Lapangan

Panitia meminta spesifikasi tiga alat beserta sertifikatnya, paling lambat besok siang. Satu berkas ada di komputer rekan yang sedang cuti. Satu lagi versi lama dari obrolan setahun lalu.

Berkas yang terkirim ternyata milik tipe sebelumnya. Penawarannya gugur di pemeriksaan administrasi, sebelum harganya sempat dibaca.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Produk ▸ Dossier Produk**, lalu pasang saringan **Dossier kurang dari 50%**.
2. Klik **Product 360°** pada satu produk dan baca kotak **Langkah Anda**. Isinya bagian yang masih kurang.

Jangan mengunggah berkas percobaan, karena rekan Anda bisa mengiranya dokumen asli.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Dossier Produk**, cari alatnya, lalu klik **Product 360°**.
2. Baca **Langkah Anda**, lalu buka tab **Teknis**. Di sana ada spesifikasi, sumbernya, dan tanda sudah diverifikasi atau belum.
3. Bandingkan spesifikasinya dengan permintaan panitia, satu per satu.
4. Bila ada yang kurang atau belum diverifikasi, minta Pembelian melengkapinya. Sebutkan nama alat dan spesifikasi yang diminta.
5. Klik **Kelola Dokumen**, lalu **Unggah File**. Pilih datasheet atau sertifikatnya, lalu klik **Unggah**.
6. Buka dokumennya dan isi **Jenis Dokumen Produk**, misalnya datasheet atau sertifikat kalibrasi. Setelah itu berkasnya bisa diunduh siapa pun yang memerlukan, lewat tombol **Unduh**.

> **Estafet ke Pembelian:** spesifikasi diisi di tab **Product Intelligence** pada produknya. Tabel dari datasheet bisa ditempel sekaligus di **Isian Cepat**. Setelah itu Verifikator Teknis mengklik **Verifikasi** pada setiap barisnya.

## 5. Aturan & Guardrail di Balik Layar

- **Penjualan membaca spesifikasi, tidak mengubahnya.** Angka teknis hanya diubah oleh yang memegang sumbernya.
- **Mengubah nilai membatalkan verifikasinya.** Tanda terverifikasi selalu berlaku untuk angka yang sedang Anda baca.
- **Persentase dossier menilai kelengkapan**, bukan mutu alatnya. Alat dengan angka rendah tetap boleh ditawarkan selama syarat lainnya terpenuhi.
- **Sertifikat bisa punya masa berlaku.** Tab **Teknis** menampilkannya di samping nama dokumen.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Berkas sudah diunggah, tetapi tidak tampil di Product 360° | Diunggah lewat menu Dokumen, bukan dari produknya | Unggah lagi lewat **Kelola Dokumen** di Product 360°, lalu buang yang salah tempat |
| Tombol **Dokumen** di atas halaman produk menampilkan daftar kosong | Tombol itu untuk lampiran penjualan, bukan dokumen teknisnya | Pakai **Kelola Dokumen** di Product 360° |
| "Berkas dengan isi yang sama sudah ada" | Rekan Anda sudah mengunggahnya | Pakai yang sudah ada |
| Spesifikasinya belum diverifikasi, padahal tenggatnya hari ini | Verifikator Teknis belum memeriksa | Hubungi langsung. Jangan menyalin angka dari situs lain ke berkas pengadaan |
| Alatnya tidak ditemukan | Belum terdaftar, atau dicari dengan nama dagang | Cari dengan tipe atau nomor modelnya, lalu tanyakan Pembelian |

## 7. Checklist Selesai dengan Benar

- [ ] Tipe di datasheet sama persis dengan tipe yang ditawarkan.
- [ ] Setiap spesifikasi yang diminta panitia sudah terverifikasi.
- [ ] Sertifikatnya masih berlaku pada tanggal pemasukan berkas.
- [ ] Semua dokumennya tersimpan di produk, bukan hanya di komputer Anda.
