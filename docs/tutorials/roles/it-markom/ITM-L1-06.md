---
id: ITM-L1-06
title: "Foto produk baru sampai menjadi brosur"
summary: "Unggah foto di halaman produk, tunggu disetujui, lalu buat brosurnya dengan satu klik."
primary_role: it-markom
related_roles: [sales-b2b, purchasing]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_pi_creative, clickerp_publish]
menu_paths:
  - "ClickPublish ▸ Kesiapan Produk"
  - "ClickPublish ▸ Materi ▸ Pustaka Aset"
  - "ClickPublish ▸ Kalender"
deep_links:
  - label: "Buka Kesiapan Produk"
    url: "/odoo/action-clickerp_publish.action_readiness"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Pustaka Aset"
    url: "/odoo/action-clickerp_pi_creative.action_pi_asset"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [foto produk, galeri, brosur, katalog, foto utama, kalender]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Buka satu produk yang sudah berfoto, lalu lihat tab Foto. Jangan mengunggah foto saat berlatih."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_pi_creative/models/photo.py
  - addons/clickerp_pi_creative/models/catalog_pdf.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Tim Kreatif | Mengunggah foto, mengurutkan galeri, dan membuat brosur |
| Manajer Kreatif | Menyetujui foto dan brosurnya |
| Sales | Mengirim brosur yang sudah disetujui bersama penawaran |

**Dipakai saat** foto produk selesai diambil, atau pelanggan meminta brosur. **Hasil akhirnya** produknya berfoto, dan brosurnya memakai foto serta angka yang sudah disetujui.

## 2. Skenario Lapangan

Fotografer mengirim lima puluh foto lewat grup obrolan. Sebagian dipasang ke produk, sebagian tertinggal di ponsel.

Saat pelanggan meminta brosur, desainer mencari fotonya satu per satu, lalu menyalin spesifikasi dari dokumen lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu produk yang sudah berfoto, lalu buka tab **Foto**.
2. Perhatikan mana yang **Foto utama** dan bagaimana urutannya.
3. Buka **Kalender** di ClickPublish dan matikan salah satu jenisnya di panel samping.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka produknya, lalu buka tab **Foto** dan klik **Tambah foto**. Pilih beberapa foto sekaligus.
2. Geser fotonya sampai urutannya benar, lalu klik **Ajukan Persetujuan**.
3. Setelah disetujui, foto produk yang masih kosong terisi sendiri. Pilih yang lain dengan **Jadikan utama** bila perlu.
4. Klik **Buat Brosur** di halaman produknya. PDF-nya tersimpan sebagai aset draf.
5. Periksa PDF-nya, lalu ajukan persetujuannya.

> **Estafet ke Sales:** brosur yang disetujui ikut terlampir di penawaran produk itu. Tidak perlu dikirim lewat obrolan.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya foto yang disetujui yang masuk brosur dan website.**
- **Foto yang dipasang orang tidak ditimpa.** Bila Anda menggantinya, sistem bertanya dulu dan menyimpan foto lamanya di pesan produk.
- **Hanya spesifikasi yang sudah diverifikasi yang tercetak.** Harga hanya dari versi penawaran yang masih berlaku.
- **Logo dan alamatnya mengikuti Format Penawaran,** jadi cukup diatur sekali.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Brosurnya tanpa foto, padahal produknya berfoto | Fotonya dipasang langsung dan belum pernah disetujui | Buka tab **Foto**, lalu klik **Ajukan foto ini** |
| Spesifikasinya kosong | Belum ada yang diverifikasi | Minta verifikasi lewat **Kesiapan Produk** |
| Fotonya ditolak saat diunggah | Bukan gambar, berkasnya rusak, atau terlalu besar | Simpan ulang sebagai JPG yang lebih kecil |
| Foto lama yang sudah disetujui belum muncul di produknya | Tidak diisi otomatis saat pembaruan | Manajer Kreatif mengklik **Isi Foto Utama** di Pengaturan ClickPublish |

## 7. Checklist Selesai dengan Benar

- [ ] Foto utama produknya sudah tepat.
- [ ] PDF brosurnya dibuka dan dibaca sebelum diajukan.
- [ ] Brosurnya disetujui sebelum dikirim ke pelanggan.
