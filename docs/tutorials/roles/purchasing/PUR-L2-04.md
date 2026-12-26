---
id: PUR-L2-04
title: "Verifikasi spesifikasi datasheet sebelum alat ditawarkan"
summary: "Cocokkan angka spesifikasi dengan datasheet resmi, catat sumbernya, lalu minta Verifikator Teknis mengesahkannya sebelum dipakai menawar."
primary_role: purchasing
related_roles: [it-markom]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [clickerp_pi_dossier, clickerp_pi_core]
menu_paths:
  - "Produk Intelijen ▸ Produk ▸ Spesifikasi Produk"
  - "Produk Intelijen ▸ Produk ▸ Dossier Produk"
  - "Produk Intelijen ▸ Produk ▸ Verifikasi Teknis"
deep_links:
  - label: "Buka Spesifikasi Produk"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_product_spec"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Dossier Produk"
    url: "/odoo/action-clickerp_pi_dossier.action_pi_dossier_products"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Verifikasi Teknis"
    url: "/odoo/action-clickerp_pi_core.action_pi_verification"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [spesifikasi, datasheet, akurasi, verifikasi teknis, rentang ukur, dossier]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Produk ▸ Spesifikasi Produk. Saringan Belum diverifikasi sudah menyala, jadi daftarnya langsung bisa dipakai berlatih membaca."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Verifikasi", "Batalkan Verifikasi", "Product 360°", "Nyatakan Lulus", "Lulus Bersyarat", "Nyatakan Gagal"]
evidence_files:
  - addons/clickerp_pi_dossier/models/spec.py
  - addons/clickerp_pi_dossier/models/product.py
  - addons/clickerp_pi_core/models/product.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Verifikator Teknis (mengesahkan) dan Markom (memakai angkanya di brosur) |
| **Dipakai saat** | Alat baru akan ditawarkan, atau datasheet-nya terbit versi baru |
| **Yang harus sudah ada** | Produknya, dan datasheet resmi dari pabrik |
| **Hasil akhir** | Spesifikasinya terverifikasi dan sumbernya tercatat |

## 2. Skenario Lapangan

Pemasok menulis akurasi 0,1% di chat. Angkanya disalin ke produk, lalu ke brosur, lalu ke penawaran.

Datasheet pabriknya menyebut 1%. Alatnya ditolak saat uji terima, dan pelanggan memegang brosur Anda sebagai buktinya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk ▸ Spesifikasi Produk**. Yang tampil adalah yang belum diverifikasi.
2. Baca kolom **Akurasi**, **Satuan**, dan **Sumber** pada beberapa baris.
3. Buka satu produk di **Dossier Produk**, lalu klik **Product 360°** untuk melihat apa yang masih kurang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Simpan datasheet resminya lewat tombol **Dokumen** di produk, supaya orang lain bisa memeriksanya.
2. Buka **Spesifikasi Produk** dan cari produknya.
3. Cocokkan setiap angka dengan datasheet: nilai, **Minimum**, **Maksimum**, **Satuan**, **Akurasi**, dan **Kondisi Operasi**.
4. Isi **Sumber** dan rujukannya, misalnya halaman datasheet.
5. Minta Verifikator Teknis memeriksanya, lalu mengklik **Verifikasi** di setiap barisnya.
6. Bila produknya juga butuh kelulusan teknis, Verifikator Teknis memutuskannya di **Verifikasi Teknis**: **Nyatakan Lulus**, **Lulus Bersyarat**, atau **Nyatakan Gagal**.

> **Estafet ke Verifikator Teknis:** sebutkan nama produk dan letak datasheet-nya. Ia membandingkan angkanya dengan dokumen, bukan dengan chat pemasok.

> **Estafet ke Markom:** kabari setelah semuanya terverifikasi. Brosur sebaiknya hanya memakai angka yang sudah terverifikasi.

## 5. Aturan & Guardrail di Balik Layar

- **Yang mengisi dan yang mengesahkan bisa orang berbeda.** Staf Pembelian mengisi, sedangkan tombol **Verifikasi** hanya untuk Verifikator Teknis.
- **Mengubah angka membatalkan verifikasinya.** Itu disengaja: angka baru harus diperiksa lagi.
- **Angka di luar batas wajar ditolak**, supaya salah ketik koma tidak lolos.
- **Verifikasi tidak menilai harga.** Kelayakan jualnya diperiksa terpisah.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Verifikasi** tidak ada | Akun Anda bukan Verifikator Teknis | Minta Verifikator Teknis memeriksanya |
| Verifikasinya hilang | Ada yang mengubah angkanya | Lihat riwayat produknya, lalu minta verifikasi ulang |
| Datasheet dan pemasok berbeda | Pemasok membaca versi lama atau tipe lain | Pakai datasheet pabrik, dan cocokkan nomor tipenya |
| Angkanya ditolak | Di luar batas wajar, atau satuannya salah | Periksa letak koma dan satuannya |
| Datasheet tidak menyebut akurasinya | Memang tidak dicantumkan | Kosongkan dan tanya pabriknya. Jangan menebak |
| Brosur sudah terlanjur dicetak | Angkanya baru diketahui salah | Kabari Markom dan Sales hari itu juga. Lihat [Spesifikasi produk berubah: brosur apa saja yang harus diperbaiki?](/help/ITM-L3-01) |

## 7. Checklist Selesai dengan Benar

- [ ] Datasheet resminya tersimpan di produk.
- [ ] Setiap angka punya sumber.
- [ ] Tidak ada baris produk itu di saringan **Belum diverifikasi**.
- [ ] Markom dan Sales tahu angkanya sudah boleh dipakai.
