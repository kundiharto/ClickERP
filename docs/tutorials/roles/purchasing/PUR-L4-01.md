---
id: PUR-L4-01
title: "Jangan membeli dari pemasok yang belum disetujui"
summary: "Tinjau legalitas, rekening, dan mutu pemasok baru, lalu minta persetujuan sebelum order pertama dikirim."
primary_role: purchasing
related_roles: [teknisi-qc, manajer-direksi]
department: "Pembelian & Gudang"
level: L4
category: control_strategy
modules: [clickerp_pi_sourcing, clickerp_insights]
menu_paths:
  - "Produk Intelijen ▸ Sourcing ▸ Profil Pemasok"
  - "Produk Intelijen ▸ Sourcing ▸ Pengaturan Sourcing"
deep_links:
  - label: "Buka Profil Pemasok"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_supplier"
    required_permissions: [clickerp_pi_core.group_pi_cost]
  - label: "Buka Pengaturan Sourcing"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_sourcing_settings"
    required_permissions: [clickerp_pi_core.group_pi_finance, clickerp_pi_core.group_pi_governance_admin]
tags: [pemasok baru, persetujuan pemasok, legalitas, rekening, risiko]
required_permissions: [clickerp_pi_core.group_pi_purchasing, purchase.group_purchase_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Profil pemasok berstatus Draf; pakai saringan Perlu tindakan."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-PUR-06]
key_buttons: ["Mulai Tinjauan", "Buka Verifikasi", "Ajukan Persetujuan", "Tangguhkan"]
evidence_files:
  - addons/clickerp_pi_sourcing/models/supplier.py
  - addons/clickerp_pi_sourcing/models/verification.py
  - addons/clickerp_pi_sourcing/models/settings.py
  - addons/clickerp_pi_sourcing/views/supplier_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Pembelian | Membuat profil dan mengisi daftar periksa |
| Teknisi | Menilai contoh barang atau riwayat mutunya |
| Manajer Pembelian & Gudang | Menyetujui pemasoknya |
| Akuntan | Menghidupkan pagar kutipan bila sudah siap |

**Dipakai saat** ada pemasok baru, atau pemasok lama yang bermasalah. **Hasil akhirnya** pemasok berstatus **Disetujui**, dan buktinya bisa dibuka lagi kapan saja.

## 2. Skenario Lapangan

Pemasok baru menawarkan alat ukur 20% lebih murah. Karena pelanggan sudah menunggu, ordernya langsung dikirim dan uang mukanya dibayar.

Rekeningnya ternyata atas nama pribadi, dan surat penunjukan mereknya tidak pernah ada. Barangnya datang tanpa garansi pabrik.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Sourcing ▸ Profil Pemasok**, lalu pasang saringan **Perlu tindakan**.
2. Pilih satu yang berstatus **Draf** dan ikuti langkah 2 sampai 5.
3. Masuk sebagai Manajer Pembelian & Gudang untuk menyetujuinya.

Lakukan di server latihan, karena status pemasoknya ikut berubah.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Pembelian**

1. Sebelum membuat order ke pemasok yang belum dikenal, cari namanya di **Profil Pemasok**. Bila belum ada, klik **Baru** dan pilih kontaknya.
2. Isi **Peran** dan **Merek yang Resmi Dilayani**. Baca peringatan **Kemungkinan duplikat kontak** bila muncul, lalu klik **Mulai Tinjauan**.
3. Klik **Buka Verifikasi**. Periksa legalitas, surat penunjukan merek, referensi, dan nama pemilik rekening. Isi hasil setiap butir dan lampirkan buktinya.

> **Estafet ke Teknisi:** bila mereknya baru, minta contoh barang atau sertifikatnya diperiksa sebelum lanjut.

4. Klik **Nyatakan Lulus**. Bila ada syarat, tulis di catatannya, lalu klik **Lulus Bersyarat**.
5. Kembali ke profilnya, lalu klik **Ajukan Persetujuan**.

> **Estafet ke Manajer Pembelian & Gudang:** pengajuannya masuk ke **Persetujuan untuk Ditinjau**.

**Manajer Pembelian & Gudang**

6. Buka profilnya. Cocokkan nama pemilik rekening dengan nama badan usahanya, baca **Tingkat Risiko**, lalu klik **Setujui**.

**Staf Pembelian**

7. Kirim ordernya setelah statusnya **Disetujui**.

**Siapa pun di Pembelian, bila pemasoknya bermasalah**

8. Tulis alasannya di profil, klik **Tangguhkan**, lalu kabari rekan yang biasa memesan ke sana. Batalkan atau tahan order yang masih terbuka.

## 5. Aturan & Guardrail di Balik Layar

- **Butir wajib tidak bisa dilewati.** **Nyatakan Lulus** ditolak selama masih ada yang belum diperiksa.
- **Yang mengajukan tidak bisa menyetujui sendiri.** Persetujuannya milik Manajer Pembelian & Gudang.
- **Pagarnya ada di kutipan.** Bila **Tolak kutipan dari pemasok yang belum disetujui** dihidupkan di **Pengaturan Sourcing**, kutipan dari pemasok lain tidak bisa diverifikasi. Bawaannya mati, dan hanya Keuangan atau Admin Tata Kelola yang bisa mengubahnya.
- **Profil Pemasok adalah rujukannya.** Buka profilnya sebelum mengirim order, juga untuk pemasok lama.
- **Kinerja di profil dihitung dari penerimaan 12 bulan terakhir,** bukan diisi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Masih ada … butir wajib yang belum diperiksa" | Hasil butirnya masih **Belum diperiksa** | Periksa dan isi, jangan diisi asal supaya lewat |
| "Verifikasi pemasok belum lulus" | Daftar periksanya belum diputuskan | Klik **Buka Verifikasi** dan selesaikan |
| Pelanggan mendesak, pemasok belum disetujui | Tinjauannya baru dimulai | Minta manajer memutuskan hari itu juga, atau beli dari pemasok yang sudah disetujui |
| Pemasok mengganti nomor rekening | Bisa perubahan sah, bisa penipuan | Telepon nomor yang sudah lama dikenal, jangan nomor di email itu |
| **Tepat Waktu** tertulis 0 | Belum ada penerimaan, atau memang selalu terlambat | Baca **Catatan Kinerja** di tab **Kinerja (dihitung)** |

## 7. Checklist Selesai dengan Benar

- [ ] Statusnya **Disetujui** sebelum order pertama dikirim.
- [ ] Bukti legalitas dan rekening terlampir di verifikasinya.
- [ ] Pemasok yang ditangguhkan punya alasan, dan ordernya yang terbuka sudah ditangani.
