---
id: PUR-L2-05
title: "Sertifikat kalibrasi bawaan produk hampir habis masa berlakunya"
summary: "Lihat dokumen produk yang segera berakhir, minta yang baru ke pemasok, lalu perbarui masa berlakunya sebelum dipakai menawar."
primary_role: purchasing
related_roles: [it-markom]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [clickerp_pi_dossier, clickerp_pi_core, clickerp_documents]
menu_paths:
  - "Produk Intelijen ▸ Komersial ▸ Masa Berlaku & Revalidasi"
  - "Produk Intelijen ▸ Produk ▸ Dossier Produk"
deep_links:
  - label: "Buka Masa Berlaku & Revalidasi"
    url: "/odoo/action-clickerp_pi_core.action_pi_validity"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Dossier Produk"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_dossier_products"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [sertifikat kalibrasi, masa berlaku, kedaluwarsa, dokumen produk, revalidasi, pengingat]
required_permissions: [clickerp_pi_core.group_pi_purchasing, clickerp_pi_core.group_pi_product_admin]
visibility: role_restricted
status: verified
sandbox_anchor: "Komersial ▸ Masa Berlaku & Revalidasi. Data latihan belum berisi sertifikat dengan masa berlaku, jadi atur satu contoh di produk mana pun."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Perbarui", "Cabut"]
evidence_files:
  - addons/clickerp_pi_core/models/validity.py
  - addons/clickerp_pi_dossier/wizard/document_validity.py
  - addons/clickerp_pi_dossier/models/document.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Markom (mengganti dokumen yang terpasang di materi) |
| **Dipakai saat** | Sertifikat contoh untuk satu jenis produk mendekati tanggal akhirnya |
| **Yang harus sudah ada** | Sertifikatnya di dokumen produk, dengan masa berlaku yang sudah diatur |
| **Hasil akhir** | Sertifikat baru terpasang, dan masa berlakunya diperbarui |

## 2. Skenario Lapangan

Sales melampirkan sertifikat kalibrasi contoh ke dokumen tender. Panitia membaca tanggalnya: sudah lewat dua minggu.

Penawarannya gugur di pemeriksaan administrasi, padahal harganya paling baik.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu produk di **Dossier Produk**, lalu klik tombol **Dokumen**.
2. Klik **Unggah File**, pilih satu PDF contoh, lalu buka dokumennya.
3. Pilih **Sertifikat Kalibrasi** di **Jenis Dokumen Produk** dan simpan. Muncul tombol **Atur Masa Berlaku**.
4. Isi tanggal tiga minggu dari sekarang, lalu klik **Simpan Masa Berlaku**. Di **Masa Berlaku & Revalidasi**, statusnya segera berakhir.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Masa Berlaku & Revalidasi**, lalu pakai saringan **Segera berakhir** atau **Tanggungan saya**.
2. Minta sertifikat baru ke pemasok atau laboratoriumnya. Sebutkan nomor sertifikat lamanya.
3. Setelah diterima, buka produknya, klik **Dokumen**, lalu unggah yang baru.
4. Periksa nama produk, nomor, dan tanggalnya di dalam dokumen, bukan hanya nama berkasnya.
5. Kembali ke **Masa Berlaku & Revalidasi**, buka catatannya, lalu klik **Perbarui**.
6. Isi tanggal akhir yang baru dan sumbernya, lalu klik **Simpan**.

> **Estafet ke Markom:** kabari bila sertifikat lamanya terpasang di brosur, situs, atau halaman produk, supaya ikut diganti.

## 5. Aturan & Guardrail di Balik Layar

- **Pengingatnya empat kali:** 30, 14, 7, dan 1 hari sebelum berakhir. Yang diingatkan adalah penanggung jawab di catatan itu.
- **Produk yang wajib punya dokumen ini menjadi tidak layak ditawarkan** setelah tanggalnya lewat.
- **Catatan lama tidak ditimpa.** **Perbarui** membuat catatan pengganti, dan yang lama tersimpan sebagai riwayat.
- **Berlaku sampai akhir hari** pada tanggal yang diisi.
- **Ini sertifikat contoh untuk jenis produk.** Sertifikat milik satu unit alat mengikuti nomor serinya, bukan daftar ini.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Atur Masa Berlaku** tidak ada | **Jenis Dokumen Produk** belum diisi, atau dokumennya tidak diunggah dari produk | Isi jenisnya dan simpan. Bila dokumennya terlepas, unggah lagi dari tombol **Dokumen** di produk |
| Tidak ada pengingat sama sekali | Masa berlakunya belum pernah diatur | Buka dokumennya, lalu klik **Atur Masa Berlaku** |
| Pengingat masuk ke orang yang sudah pindah | Penanggung jawabnya belum diganti | Ganti penanggung jawabnya di catatan masa berlakunya |
| Sertifikat baru belum datang | Pemasok atau laboratoriumnya lambat | Kabari Sales supaya tidak melampirkan yang lama |
| Sertifikatnya ternyata tidak sah | Salah produk, atau ditarik penerbitnya | Klik **Cabut** dan tulis alasannya |

## 7. Checklist Selesai dengan Benar

- [ ] Dokumen barunya terpasang di produk yang benar.
- [ ] Tanggal akhirnya sama dengan yang tertulis di sertifikat.
- [ ] Statusnya sudah tidak segera berakhir.
- [ ] Penanggung jawab perpanjangannya masih bekerja di bagian ini.
