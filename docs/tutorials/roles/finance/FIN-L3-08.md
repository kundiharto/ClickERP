---
id: FIN-L3-08
title: "Mutasi bank yang sama tercatat dua kali"
summary: "Temukan dan hapus salinannya sebelum saldo bank di pembukuan berbeda dari rekening."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_bank_import, clickerp_bank_reconcile]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Temukan Transaksi Duplikat"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Riwayat Impor Mutasi"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
deep_links:
  - label: "Buka Temukan Transaksi Duplikat"
    url: "/odoo/action-clickerp_bank_import.action_clickerp_bank_duplicate"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Riwayat Impor Mutasi"
    url: "/odoo/action-clickerp_bank_import.action_clickerp_bank_import_batch"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
tags: [mutasi dobel, transaksi ganda, impor dua kali, saldo bank beda, duplikat]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Rekening bank dengan mutasi bulan ini."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_bank_import/models/bank_import.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dipakai saat** | Saldo bank di aplikasi berbeda dari rekening koran |
| **Yang harus sudah ada** | Rekening koran untuk tanggal yang sama |
| **Hasil akhir** | Setiap mutasi tercatat tepat satu kali |

## 2. Skenario Lapangan

Mutasi minggu ini diimpor dari Excel. Minggu depannya diimpor lagi dari PDF, dengan tanggal yang bertumpuk.

Beberapa uang masuk tercatat dua kali. Satu pelanggan tampak melunasi dua faktur, padahal hanya satu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Temukan Transaksi Duplikat**, pilih rekening dan tanggal mulainya, lalu klik **Cari**.
2. Baca hasilnya. Yang nomor grupnya sama adalah satu dugaan pasangan.
3. Klik **Tutup** tanpa menghapus apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Cocokkan saldo akhir di aplikasi dengan rekening koran. Catat selisihnya.
2. Buka **Riwayat Impor Mutasi** dan lihat berkas mana saja yang tanggalnya bertumpuk.
3. Buka **Temukan Transaksi Duplikat**. Pilih rekeningnya, isi tanggal mulai sebelum selisihnya muncul, lalu klik **Cari**.
4. **Bandingkan tiap grup dengan rekening koran.** Dua transfer yang jumlah dan harinya sama bisa jadi memang dua transaksi.
5. Centang salinannya saja, satu untuk tiap grup, lalu klik **Hapus yang Dipilih**.
6. Cocokkan lagi saldonya. Bila salinannya terlanjur dicocokkan dengan faktur, batalkan dulu pencocokannya di **Rekonsiliasi**, lalu ulangi.

## 5. Aturan & Guardrail di Balik Layar

- **Dianggap sama bila jumlah, tanggal, dan nomor rekeningnya sama.** Itu dugaan, bukan kepastian.
- **Yang sudah direkonsiliasi tidak bisa dihapus.** Batalkan pencocokannya dulu.
- **Berkas yang sama persis sudah ditolak saat impor.** Yang lolos biasanya dari format berkas yang berbeda.
- **Hasil hapusnya tidak bisa dikembalikan.** Mutasinya harus diimpor lagi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak ada yang ditemukan, tetapi saldonya tetap beda | Salah satu tercatat dengan tanggal lain | Urutkan mutasi menurut jumlah, lalu cocokkan manual dengan rekening koran |
| Pelanggan memang mentransfer dua kali | Bukan duplikat | Biarkan, lalu ikuti [lebih bayar](/help/FIN-L3-05) |
| Selisihnya sebesar saldo awal | Mutasi lama belum diimpor | Impor bulan yang hilang, jangan menghapus apa pun |
| Terlanjur menghapus yang asli | Salah centang | Impor ulang berkas tanggal itu. Yang masih ada tidak akan digandakan |

## 7. Checklist Selesai dengan Benar

- [ ] Saldo di aplikasi sama dengan rekening koran.
- [ ] Tidak ada faktur yang lunas dari uang yang sama.
- [ ] Ke depannya hanya satu format berkas yang dipakai untuk satu rekening.
