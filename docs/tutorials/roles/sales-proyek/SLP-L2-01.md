---
id: SLP-L2-01
title: "Cari alat menurut rentang ukur saat merek tidak disebut"
summary: "Instansi hanya menulis rentang ukur, tanpa merek. Cari alat yang mencakup rentang itu walau satuannya berbeda dengan datasheet."
primary_role: sales-proyek
related_roles: [teknisi-qc, purchasing]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_pi_capability, clickerp_pi_inquiry]
menu_paths:
  - "Produk Intelijen ▸ Produk ▸ Cari Alat Menurut Kemampuan"
  - "Produk Intelijen ▸ Produk ▸ Kemampuan Produk"
  - "Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry"
deep_links:
  - label: "Buka Cari Alat Menurut Kemampuan"
    url: "/odoo/action-clickerp_pi_capability.action_capability_search"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Kemampuan Produk"
    url: "/odoo/action-clickerp_pi_capability.action_capability"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Ruang Kerja Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_workspace"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [rentang ukur, spesifikasi, tanpa merek, satuan, bar, psi, instansi, pengadaan]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Produk ▸ Cari Alat Menurut Kemampuan. Data sandbox belum berisi kemampuan produk, jadi isi dulu satu alat bersama Staf Pembelian sebelum mencari."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Cari", "Verifikasi"]
evidence_files:
  - addons/clickerp_pi_capability/models/service.py
  - addons/clickerp_pi_capability/wizard/search.py
  - addons/clickerp_pi_capability/models/product.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales Proyek & Instansi |
| **Dibantu oleh** | Staf Pembelian (mengisi kemampuan alat) dan Verifikator Teknis (mengesahkannya) |
| **Dipakai saat** | Permintaan hanya berisi spesifikasi, misalnya "manometer 0–10 bar", tanpa merek atau tipe |
| **Yang harus sudah ada** | Kemampuan alatnya sudah diisi di produk |
| **Hasil akhir** | Daftar pendek alat yang benar-benar mencakup rentang yang diminta |

## 2. Skenario Lapangan

Panitia pengadaan menulis "alat ukur tekanan 0 sampai 10 bar, akurasi 1%". Tidak ada merek, tidak ada tipe.

Datasheet alat yang cocok menulis 0–150 psi. Anda mencari "10 bar" di daftar produk dan tidak menemukan apa pun, padahal alatnya ada di gudang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk ▸ Kemampuan Produk**. Daftarnya masih kosong di data latihan, dan itu wajar.
2. Minta Staf Pembelian membuka satu produk, menambah baris **Tekanan** dengan rentang 0–150 psi, lalu menyimpannya.
3. Buka **Cari Alat Menurut Kemampuan**, pilih **Tekanan**, lalu cari 0 sampai 10 **bar**. Alat 150 psi tadi ikut muncul.

## 4. Langkah Penyelesaian & Titik Estafet

1. Baca spesifikasinya dan pisahkan yang diukur, rentang, dan satuannya. Simpan kalimat aslinya di Inquiry.
2. Buka **Cari Alat Menurut Kemampuan**, lalu isi **Yang Diukur**.
3. Isi **Dari**, **Sampai**, dan **Satuan** persis seperti yang diminta. Anda tidak perlu mengubahnya ke satuan datasheet.
4. Biarkan **Kecocokan** pada **Mencakup seluruh rentang**, lalu klik **Cari**.
5. Baca kolom **Rentang**, **Akurasi**, dan status verifikasinya. Klik ikon **Buka Produk** untuk melihat alatnya.
6. Untuk penawaran resmi, centang **Hanya yang Terverifikasi** dan cari sekali lagi.
7. Masukkan alat yang cocok ke Inquiry, lalu lanjutkan ke penawaran seperti biasa.

> **Estafet ke Staf Pembelian:** bila alatnya Anda tahu ada tetapi tidak muncul, sebutkan nama produknya. Ia membuka produk itu, mengklik **Siapkan Kemampuan**, lalu mengisi angkanya dari datasheet.

> **Estafet ke Verifikator Teknis:** baris yang masih **Draf** belum diperiksa siapa pun. Minta ia mengklik **Verifikasi** sebelum angkanya masuk ke berkas pengadaan.

## 5. Aturan & Guardrail di Balik Layar

- **Satuan disamakan oleh sistem.** 0–10 bar menemukan alat 0–150 psi, dan sebaliknya.
- **Mencakup berarti seluruhnya.** Alat 0–6 bar tidak muncul untuk permintaan 0–10 bar. Pilih **Beririsan dengan rentang** bila ingin melihat yang mendekati.
- **Akurasi tidak ikut disaring.** Sistem hanya menampilkannya; Anda yang membandingkannya dengan permintaan.
- **Tanda Perkiraan berarti dasarnya berbeda**, misalnya tekanan absolut dan tekanan relatif. Pastikan dulu ke Verifikator Teknis.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Belum ada produk yang kemampuannya diisi" | Besaran itu belum pernah diisi di produk mana pun | Minta Staf Pembelian mengisinya. Mengubah rentang tidak membantu |
| "Tidak ada yang cocok dari … produk" | Datanya ada, tetapi rentangnya tidak tersedia | Pilih **Beririsan dengan rentang**, atau kosongkan rentangnya |
| Semua alat muncul | Angka **Dari** dan **Sampai** keduanya 0 | Isi rentangnya |
| Hasil hilang saat **Hanya yang Terverifikasi** dicentang | Angkanya belum disahkan | Minta Verifikator Teknis memeriksanya |
| Pesan memilih **Yang Diukur** | Kolom itu masih kosong | Pilih dari daftar, misalnya Suhu atau Tekanan |
| Rentang cocok tetapi akurasinya kurang | Akurasi tidak ikut disaring | Bandingkan sendiri, lalu tulis penyimpangannya di penawaran |
| Memang tidak ada di daftar produk | Alat belum pernah dijual | Ikuti [Alat belum ada di daftar produk: Minta Discovery](/help/SLP-L3-01) |

## 7. Checklist Selesai dengan Benar

- [ ] Kalimat spesifikasi asli tersimpan di Inquiry.
- [ ] Rentang alatnya mencakup seluruh permintaan.
- [ ] Akurasi sudah dibandingkan dengan yang diminta.
- [ ] Angka yang masuk ke berkas pengadaan sudah terverifikasi.
