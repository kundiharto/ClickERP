---
id: ITM-L2-10
title: "Lengkapi produk sampai layak tampil di website"
summary: "Lihat produk mana yang hampir siap, minta yang kurang ke orangnya, lalu tetapkan website tujuannya."
primary_role: it-markom
related_roles: [purchasing, teknisi-qc, sales-b2b]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_publish, clickerp_pi_dossier, clickerp_pi_content]
menu_paths:
  - "ClickPublish ▸ Kesiapan Produk"
  - "ClickPublish ▸ Website ▸ Produk × Website"
  - "ClickPublish ▸ Website ▸ Tetapkan Rencana Tampil"
deep_links:
  - label: "Buka Kesiapan Produk"
    url: "/odoo/action-clickerp_publish.action_readiness"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Produk × Website"
    url: "/odoo/action-clickerp_publish.action_matrix"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [kesiapan produk, foto, spesifikasi, website, rencana tampil, matriks]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "ClickPublish ▸ Kesiapan Produk. Saring Hampir siap untuk melihat produk yang tinggal kurang satu atau dua syarat."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_publish/models/readiness.py
  - addons/clickerp_publish/models/matrix.py
  - addons/clickerp_publish/wizard/plan.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Markom | Memilih produk, meminta yang kurang, dan menetapkan websitenya |
| Purchasing dan Verifikator Teknis | Mengisi dan memverifikasi angka teknis |
| Admin Produk | Mengisi deskripsi dan mengaktifkan produknya |

**Dipakai saat** produk baru akan ditampilkan, atau katalog website perlu ditambah. **Hasil akhirnya** produknya punya foto, angka yang terverifikasi, dan deskripsi sebelum halamannya ditulis.

## 2. Skenario Lapangan

Lima puluh produk harus tampil bulan ini. Setelah halamannya ditulis, dua puluh ternyata belum punya foto dan sepuluh memakai angka dari brosur lama.

Penulisnya menunggu tiga orang berbeda, dan tidak ada yang tahu siapa menunggu siapa.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kesiapan Produk** dan saring **Hampir siap**.
2. Buka satu produk, lalu baca **Yang harus dilengkapi** beserta siapa orangnya.
3. Buka **Produk × Website** dan bandingkan kolom rencana dengan publikasinya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Saring **Hampir siap**, lalu buka produk yang kurangnya paling sedikit.
2. Klik tombol di samping tiap syarat, misalnya **Minta Foto** atau **Minta Deskripsi**.
3. Setelah siap, centang produknya di daftar, lalu pilih **Tindakan ▸ Tetapkan Rencana Tampil**.
4. Pilih websitenya dan **Harus tampil**, lalu klik **Tetapkan**.
5. Pantau di **Produk × Website** sampai publikasinya **Terbit**.

> **Estafet ke Purchasing:** permintaan mengisi angka teknis masuk sebagai aktivitas. Pengingatnya selesai sendiri begitu angkanya terisi.

## 5. Aturan & Guardrail di Balik Layar

- **Kesiapan dihitung sistem,** beberapa menit setelah datanya berubah. Tidak ada yang bisa mengetiknya.
- **Bawaannya tiga syarat:** foto, angka teknis yang terverifikasi, dan deskripsi. Syaratnya bisa berbeda per kategori.
- **Belum siap tidak berarti ditahan.** Kesiapan adalah petunjuk. Yang menahan penerbitan adalah persetujuan konten dan larangan tampil.
- **Rencana tidak menayangkan apa pun.** Halamannya tetap ditayangkan orang di website.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Fotonya ada, tetapi masih dianggap kurang | Asetnya ditarik, habis hak gunanya, sedang diperbarui, atau produknya belum dipilih di aset itu | Buka tab **Foto** produknya; sebabnya tertulis di sana |
| Produknya tidak ada di daftar | Jasa, arsip, atau tidak dijual | Memang tidak dinilai |
| Tertulis belum dihitung | Produknya baru dibuat | Tunggu beberapa menit, atau klik **Hitung Ulang** |
| Datasheet tidak diminta | Bawaannya tidak wajib | Nyalakan di Pengaturan ClickPublish, per kategori bila perlu |

## 7. Checklist Selesai dengan Benar

- [ ] Produknya bertanda siap tampil.
- [ ] Rencana tampilnya terisi untuk tiap website.
- [ ] Alamat halamannya tercatat setelah tayang.
